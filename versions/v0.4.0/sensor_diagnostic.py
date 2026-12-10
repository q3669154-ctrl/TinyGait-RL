"""EXP008 sensor measurements and offline reward comparison."""
import argparse
import csv
import ipaddress
import json
import math
import statistics
import sys
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

# Reuse the sealed controller protocol and geometry without calling its training entry point.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'v0.3.0'))
from train import (ACTIONS, DEADBAND_CM, HOME, MAX_ABS_DELTA_CM, POSITIONS,
                   PROJECT_ROOT, STEP_PENALTY, TcpSerial, checked_step,
                   encode_state, exchange, legal, ok, verify_pose)

RUN_DIR = PROJECT_ROOT / 'runs' / 'v0.4.0' / 'EXP008'
CANDIDATES = (0.0, 0.1, 0.2, 0.3, 0.5)
STOPPED_REPLY = 'ERR STOPPED (send reset)'
FIELDS = ('timestamp', 'trial', 'mode', 'conditions', 'reference_cm', 'phase',
          'cycle', 'action', 'upper', 'lower', 'distance_cm', 'status', 'raw_reply', 'error')


def ipv4(value):
    if not value or any(c not in '0123456789.' for c in value):
        raise argparse.ArgumentTypeError('--host 必須是 IPv4 位址')
    try:
        return str(ipaddress.IPv4Address(value))
    except ipaddress.AddressValueError as exc:
        raise argparse.ArgumentTypeError('--host 必須是有效的 IPv4 位址') from exc


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds')


def distance_sample(controller):
    """Keep exactly one response per request, including malformed sensor replies."""
    controller.reset_input_buffer()
    controller.write(b'distance\n')
    controller.flush()
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        payload = controller.readline()
        if payload:
            raw = payload.decode('ascii', 'replace').rstrip('\r\n')
            break
    else:
        raise TimeoutError('distance response timed out')
    fields = raw.split()
    if raw.strip() == 'ERR DISTANCE':
        return None, 'invalid_distance', raw
    if raw.strip() == STOPPED_REPLY:
        return None, 'stopped', raw
    if not fields or fields[0] != 'DIST':
        return None, 'protocol_error', raw
    if len(fields) != 2:
        return None, 'invalid_distance', raw
    try:
        value = float(fields[1])
    except ValueError:
        return None, 'invalid_distance', raw
    if not math.isfinite(value):
        return None, 'invalid_distance', raw
    if 0 < value < 15:
        return value, 'too_close', raw
    return value, 'ok' if 15 <= value <= 250 else 'invalid_distance', raw


def action_path(start, actions):
    pose = start
    encode_state(pose)
    for action in actions:
        if action not in legal(pose):
            raise ValueError(f'Illegal action {action} from pose {pose}')
        axis, delta = ACTIONS[action]
        target = list(pose)
        target[axis] += delta
        pose = tuple(target)
    return pose


def setup_actions(target):
    moves = []
    for axis, (current, desired) in enumerate(zip(HOME, target)):
        delta = desired - current
        if delta:
            moves.append(ACTIONS.index((axis, delta)))
    action_path(HOME, moves)
    return moves


def actual_pose(controller):
    reply = exchange(controller, 'pose')
    fields = reply.split()
    if len(fields) != 3 or fields[0] != 'POSE':
        raise ValueError(f'Unexpected pose reply: {reply!r}')
    pose = tuple(int(field) for field in fields[1:])
    encode_state(pose)
    return pose


def verify_pwm_disabled(controller, *, after_reset=False):
    reply = exchange(controller, 'status')
    prefix, *fields = reply.split()
    enabled = [field for field in fields if field.startswith('enabled=')]
    stopped = [field for field in fields if field.startswith('stopped=')]
    if (prefix != 'STATUS' or enabled != ['enabled=0']
            or stopped not in (['stopped=0'], ['stopped=1'])):
        raise RuntimeError(f'無法確認 PWM 停用：{reply!r}')
    if after_reset and stopped != ['stopped=0']:
        raise RuntimeError(f'RESET 後仍處於 STOPPED：{reply!r}')


def acquire(args, output, target, actions):
    valid_samples = 0
    with output.open('x', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        stream.flush()
        pose = None
        phase, cycle, action = 'preflight', '', ''
        detailed_error = False

        def record(status, value=None, raw='', error=''):
            upper, lower = pose or ('', '')
            writer.writerow(dict(
                timestamp=utc_now(), trial=args.trial or output.stem, mode=args.mode,
                conditions=args.conditions, reference_cm=args.reference_cm, phase=phase,
                cycle=cycle, action=action, upper=upper, lower=lower, distance_cm=value,
                status=status, raw_reply=raw, error=error,
            ))
            stream.flush()

        previous = None

        def measure(require_valid):
            nonlocal previous, detailed_error, valid_samples
            value, status, raw = distance_sample(controller)
            if (require_valid and status == 'ok' and previous is not None
                    and abs(previous - value) > MAX_ABS_DELTA_CM):
                status = 'distance_jump'
            record(status, value, raw)
            if status == 'ok' and phase in ('sample', 'after_action'):
                valid_samples += 1
            if status in ('too_close', 'protocol_error', 'stopped') or (require_valid and status != 'ok'):
                detailed_error = True
                raise RuntimeError(f'測距停止：{status}，請檢查現場狀況')
            previous = value if status == 'ok' else None

        motion = args.mode in ('pose', 'cycle')
        try:
            with TcpSerial(args.host, args.tcp_port) as controller:
                try:
                    if not motion:
                        verify_pwm_disabled(controller)
                    reply = exchange(controller, 'reset')
                    if reply != 'OK RESET':
                        raise RuntimeError(f'非預期 RESET 回覆：{reply!r}')
                    if not motion:
                        verify_pwm_disabled(controller, after_reset=True)
                    pose = actual_pose(controller)
                    if motion:
                        measure(require_valid=True)
                        pose = None
                        ok(controller, 'home')
                        time.sleep(0.5)
                        verify_pose(controller, HOME)
                        pose = HOME
                        phase = 'setup'
                        measure(require_valid=True)
                        for setup_action in setup_actions(target):
                            action = setup_action
                            current, pose = pose, None
                            pose = checked_step(controller, current, action)
                            measure(require_valid=True)
                    action = ''
                    if args.mode == 'cycle':
                        phase = 'cycle_baseline'
                        measure(require_valid=True)
                        phase = 'after_action'
                        for cycle in range(1, args.cycles + 1):
                            for action in actions:
                                current, pose = pose, None
                                pose = checked_step(controller, current, action)
                                time.sleep(args.interval)
                                measure(require_valid=True)
                    else:
                        phase = 'sample'
                        for index in range(args.samples):
                            if index:
                                time.sleep(args.interval)
                            measure(require_valid=motion)
                            sampled = index + 1
                            if sampled == 1 or sampled % 20 == 0 or sampled == args.samples:
                                print(f'取樣 {sampled}/{args.samples}，有效測距 {valid_samples} 筆', flush=True)
                    if not motion:
                        phase = 'postflight'
                        verify_pwm_disabled(controller)
                except BaseException:
                    # OFF handling must preserve the original acquisition error.
                    if motion:
                        shutdown(controller, record, suppress=True)
                    raise
                else:
                    if motion:
                        shutdown(controller, record, suppress=False)
        except OSError as exc:
            record('communication_error', error=str(exc))
            raise
        except KeyboardInterrupt:
            record('interrupted')
            raise
        except (RuntimeError, ValueError) as exc:
            if not detailed_error and not isinstance(exc, ShutdownError):
                if str(exc).partition(': ')[2] == STOPPED_REPLY:
                    record('stopped', raw=STOPPED_REPLY, error=str(exc))
                else:
                    record('protocol_error', error=str(exc))
            raise
    if not valid_samples:
        raise RuntimeError('有效測距為 0，試次未完成，原始 CSV 已保留')


class ShutdownError(RuntimeError):
    pass


def shutdown(controller, record, suppress):
    try:
        reply = exchange(controller, 'off', timeout=3.0)
        if reply != 'OK OFF':
            raise RuntimeError(f'非預期 OFF 回覆：{reply!r}')
    except Exception as exc:
        record('off_unconfirmed', error=str(exc))
        print('警告：OFF 未確認，請在現場安全切斷馬達電源。', file=sys.stderr)
        if not suppress:
            raise ShutdownError('OFF 未確認') from exc


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    index = (len(ordered) - 1) * fraction
    lower, upper = math.floor(index), math.ceil(index)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)


def reward(delta, deadband):
    return (delta if abs(delta) >= deadband else 0.0) + STEP_PENALTY


def analyze(rows):
    # For static and manual-pose trials, summarize the actual sampling phase.
    # Setup readings remain in the report CSV and in the overall status counts.
    phase_filter = {'static': 'sample', 'pose': 'sample', 'cycle': 'after_action'}
    statistics_phase = phase_filter.get(rows[0].get('mode')) if rows else None
    if statistics_phase is None and any(row['phase'] == 'sample' for row in rows):
        statistics_phase = 'sample'
    values, changes, scored = [], [], []
    previous = None
    reward_fields = ('reward_original', *(f'reward_db_{d:.1f}' for d in CANDIDATES))
    archival_rows = []
    for row in rows:
        enriched = row.copy()
        raw = row['distance_cm']
        value = float(raw) if raw else None
        valid = row['status'] == 'ok' and value is not None and math.isfinite(value)
        include = not statistics_phase or row['phase'] == statistics_phase
        if valid and include:
            values.append(value)
        if previous is not None and row['trial'] == previous[0]:
            old_value, old_valid, old_phase = previous[1:]
            if valid and old_valid and include and (not statistics_phase or old_phase == statistics_phase):
                changes.append(abs(old_value - value))
            if row['phase'] == 'after_action' and old_phase in ('cycle_baseline', 'after_action'):
                if value is not None and old_value is not None and math.isfinite(value) and math.isfinite(old_value):
                    delta = old_value - value
                    enriched['raw_delta_cm'] = delta
                    if valid and old_valid:
                        scores = [reward(delta, d) for d in (DEADBAND_CM, *CANDIDATES)]
                        enriched.update(zip(reward_fields, scores))
                        scored.append(scores)
        archival_rows.append(enriched)
        previous = (row['trial'], value, valid, row['phase'])

    median = statistics.median(values) if values else None
    totals = {key: math.fsum(score[i] for score in scored) if scored else None
              for i, key in enumerate(reward_fields)}
    summary = dict(
        rows=len(rows), status_counts=dict(Counter(row['status'] for row in rows)),
        statistics_phase=statistics_phase or 'all',
        data_status='has_valid_samples' if values else 'no_valid_samples',
        valid_count=len(values), mean_cm=statistics.mean(values) if values else None,
        median_cm=median, stddev_sample_cm=statistics.stdev(values) if len(values) >= 2 else None,
        mad_cm=statistics.median(abs(v - median) for v in values) if values else None,
        min_cm=min(values, default=None), max_cm=max(values, default=None),
        adjacent_valid_pairs=len(changes), adjacent_abs_delta_p95_cm=percentile(changes, 0.95),
        adjacent_abs_delta_p99_cm=percentile(changes, 0.99), scored_actions=len(scored),
        reward_totals=totals,
    )
    reference = {float(row['reference_cm']) for row in rows if row['reference_cm']}
    if len(reference) == 1:
        summary['reference_cm'] = next(iter(reference))
        summary['median_error_cm'] = None if median is None else median - summary['reference_cm']
    return summary, archival_rows, ('raw_delta_cm', *reward_fields)


def offline(input_path, output_dir):
    with input_path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError('CSV 欄位與 EXP008 原始格式不符')
        rows = list(reader)
    summary, enriched, added_fields = analyze(rows)
    output_dir.mkdir(parents=True, exist_ok=True)
    prefix = output_dir / f'{input_path.stem}_analysis_{uuid4().hex}'
    with (output_dir / f'{prefix.name}.csv').open('x', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=(*FIELDS, *added_fields))
        writer.writeheader()
        writer.writerows(enriched)
    with (output_dir / f'{prefix.name}.json').open('x', encoding='utf-8') as stream:
        json.dump(summary, stream, indent=2, ensure_ascii=False, allow_nan=False)
    print(f'分析 CSV 與 JSON：{prefix}')
    if not summary['valid_count']:
        raise RuntimeError('有效測距為 0，試次未完成，已保留原始資料與分析報表')


def build_parser():
    parser = argparse.ArgumentParser(description='EXP008 感測器基準測試與離線分析')
    modes = parser.add_subparsers(dest='mode', required=True)
    for name in ('connect', 'static', 'pose', 'cycle'):
        mode = modes.add_parser(name)
        mode.add_argument('--host', required=True, type=ipv4)
        mode.add_argument('--tcp-port', type=int, default=8765)
        if name == 'connect':
            continue
        mode.add_argument('--interval', type=float, default=0.25)
        mode.add_argument('--reference-cm', type=float)
        mode.add_argument('--conditions', default='')
        mode.add_argument('--trial')
        mode.add_argument('--csv', type=Path)
        if name in ('static', 'pose'):
            mode.add_argument('--samples', type=int, default=200)
        if name in ('pose', 'cycle'):
            mode.add_argument('--safe-range-confirmed', action='store_true', required=True)
            mode.add_argument('--upper', type=int, choices=POSITIONS, default=HOME[0])
            mode.add_argument('--lower', type=int, choices=POSITIONS, default=HOME[1])
        if name == 'cycle':
            mode.add_argument('--actions', nargs='+', type=int, choices=range(len(ACTIONS)), default=[2, 3])
            mode.add_argument('--cycles', type=int, default=10)
    modes.add_parser('analyze').add_argument('--input', required=True, type=Path)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.mode == 'analyze':
        offline(args.input, RUN_DIR)
        return
    if not 1 <= args.tcp_port <= 65535:
        parser.error('--tcp-port 須介於 1 至 65535')
    print(f'TCP 目標：{args.host}:{args.tcp_port}', flush=True)
    if args.mode == 'connect':
        with TcpSerial(args.host, args.tcp_port) as controller:
            print(exchange(controller, 'status'))
        return
    if not math.isfinite(args.interval) or args.interval < 0:
        parser.error('--interval 須為有限非負數')
    if args.reference_cm is not None and (not math.isfinite(args.reference_cm) or args.reference_cm <= 0):
        parser.error('--reference-cm 須為有限正數')
    if not 1 <= getattr(args, 'samples', 1) <= 10000 or not 1 <= getattr(args, 'cycles', 1) <= 1000:
        parser.error('取樣次數須為 1–10000，循環次數須為 1–1000')
    target = (args.upper, args.lower) if args.mode in ('pose', 'cycle') else None
    actions = getattr(args, 'actions', ())
    if actions:
        try:
            if action_path(target, actions) != target:
                raise ValueError('固定動作序列須回到起始姿態')
        except ValueError as exc:
            parser.error(str(exc))
    output = (args.csv or (RUN_DIR / f'{args.mode}_{uuid4().hex}.csv')).resolve()
    if not output.is_relative_to(RUN_DIR.resolve()) or output.suffix.lower() != '.csv':
        parser.error('CSV 輸出須位於 runs/v0.4.0/EXP008/')
    output.parent.mkdir(parents=True, exist_ok=True)
    print(f'原始 CSV：{output}')
    acquire(args, output, target, actions)


if __name__ == '__main__':
    try:
        main()
    except (OSError, RuntimeError, ValueError) as error:
        print(f'EXP008 已停止：{error}', file=sys.stderr)
        raise SystemExit(1)
