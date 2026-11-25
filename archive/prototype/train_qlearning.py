"""Experimental tabular Q-learning for an ESP32 two-servo crawler.

Install: pip install pyserial
Run:     python train_qlearning.py --port COM1 --episodes 2

IMPORTANT:
- Manually verify each servo's safe range before allowing exploration.
- ESP32 `act 0..3` must use the same STEP as this Python script.
- Keep an accessible servo power cutoff; Ctrl+C is not a hardware e-stop.
- Ultrasonic displacement is a noisy proxy, not proof of real locomotion.
"""
import argparse
import csv
import random
import time
from pathlib import Path

import serial

ACTIONS = 4
HOME = (1600, 1600)
LOW, HIGH, STEP = 1400, 1800, 100
MAX_STEPS = 16
ALPHA = 0.25
GAMMA = 0.90
EPSILON_START = 0.8
EPSILON_END = 0.1
DEADBAND_CM = 0.5
MAX_ABS_DELTA_CM = 15.0


def positions():
    return list(range(LOW, HIGH + 1, STEP))


def state_index(p):
    n = len(positions())
    u, l = p
    if not (LOW <= u <= HIGH and LOW <= l <= HIGH):
        raise ValueError(f"Pose outside configured bounds: {p}")
    if (u - LOW) % STEP or (l - LOW) % STEP:
        raise ValueError(f"Pose not aligned to STEP={STEP}: {p}")
    return ((u - LOW) // STEP) * n + ((l - LOW) // STEP)


def valid_actions(p):
    u, l = p
    return [a for a, ok in enumerate((
        u + STEP <= HIGH, u - STEP >= LOW,
        l + STEP <= HIGH, l - STEP >= LOW
    )) if ok]


def next_pose(p, a):
    u, l = p
    return ((u + STEP, l), (u - STEP, l),
            (u, l + STEP), (u, l - STEP))[a]


def exchange(ser, cmd, timeout=8.0):
    ser.reset_input_buffer()
    ser.write((cmd + '\n').encode('ascii'))
    ser.flush()
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        line = ser.readline().decode('ascii', 'replace').strip()
        if not line:
            continue
        print('ESP>', line)
        if line.startswith('ERR '):
            raise RuntimeError(f'{cmd}: {line}')
        if line.startswith(('OK ', 'DIST ', 'POSE ', 'STATUS ')):
            return line
    raise TimeoutError(f'No reply to {cmd!r}')


def measure(ser):
    line = exchange(ser, 'distance')
    if not line.startswith('DIST '):
        raise RuntimeError(f'Unexpected distance response: {line}')
    try:
        return float(line.split()[1])
    except (IndexError, ValueError) as e:
        raise RuntimeError(f'Invalid distance response: {line}') from e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', required=True, help='e.g. COM1')
    ap.add_argument('--episodes', type=int, default=2)
    ap.add_argument('--csv', default='crawler_qlearning_log.csv')
    ap.add_argument('--firmware-step', type=int, default=None,
                    help='ESP32 act command step in microseconds (required)')
    ap.add_argument('--safe-range-confirmed', action='store_true',
                    help='Confirm BOTH servos were manually tested across configured range')
    args = ap.parse_args()

    if not 1 <= args.episodes <= 1000:
        ap.error('--episodes must be 1..1000')
    if STEP <= 0 or LOW >= HIGH or (HIGH - LOW) % STEP:
        ap.error('LOW/HIGH/STEP must define an exact positive grid')
    if any(not (LOW <= x <= HIGH) or (x - LOW) % STEP for x in HOME):
        ap.error('HOME must be aligned with the configured grid')
    if not args.safe_range_confirmed:
        ap.error('Manually test BOTH servos over the full range first, then add --safe-range-confirmed')
    if args.firmware_step is None:
        ap.error('Specify the actual ESP32 act step using --firmware-step (e.g. 50 or 100)')
    if args.firmware_step != STEP:
        ap.error(f'ESP32 act STEP={args.firmware_step} differs from Python STEP={STEP}; fix firmware or Python before training')

    grid = positions()
    num_states = len(grid) ** 2
    q = [[0.0] * ACTIONS for _ in range(num_states)]
    print(f'Positions: {grid}; states: {num_states}; Q-table: {len(q)}x{ACTIONS}')
    print('WARNING: Keep physical power cutoff accessible; STOP/OFF commands are not an emergency cutoff.')

    log = Path(args.csv)
    with serial.Serial(args.port, 115200, timeout=0.3, write_timeout=2) as ser, \
            log.open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['episode', 'step', 'state', 'action', 'next_state',
                         'before_cm', 'after_cm', 'delta_cm', 'reward', 'q_after_update'])
        time.sleep(2.0)
        try:
            exchange(ser, 'reset')
            exchange(ser, 'home')
            for ep in range(args.episodes):
                exchange(ser, 'home')
                time.sleep(0.5)
                before = measure(ser)
                p = HOME
                transitions = []
                eps = EPSILON_END + (EPSILON_START - EPSILON_END) * (
                    1 - ep / max(1, args.episodes - 1))
                for t in range(MAX_STEPS):
                    s = state_index(p)
                    allowed = valid_actions(p)
                    if not allowed:
                        raise RuntimeError(f'No valid actions at {p}')
                    if random.random() < eps:
                        a = random.choice(allowed)
                    else:
                        best = max(q[s][i] for i in allowed)
                        a = random.choice([i for i in allowed if q[s][i] == best])
                    response = exchange(ser, f'act {a}')
                    if not response.startswith('OK '):
                        raise RuntimeError(f'Unexpected action response: {response}')
                    p2 = next_pose(p, a)
                    transitions.append((s, a, state_index(p2), p2))
                    p = p2
                exchange(ser, 'home')
                time.sleep(0.5)
                after = measure(ser)
                delta = before - after
                if abs(delta) > MAX_ABS_DELTA_CM:
                    print(f'Rejected: displacement outlier {delta:+.2f} cm')
                    continue
                reward = 1 if delta > DEADBAND_CM else (-1 if delta < -DEADBAND_CM else 0)
                for j in range(len(transitions) - 1, -1, -1):
                    s, a, ns, np = transitions[j]
                    terminal = j == len(transitions) - 1
                    r = reward if terminal else 0
                    future = 0 if terminal else max(q[ns][i] for i in valid_actions(np))
                    q[s][a] += ALPHA * (r + GAMMA * future - q[s][a])
                    writer.writerow([ep + 1, j + 1, s, a, ns,
                                     round(before, 3), round(after, 3),
                                     round(delta, 3), r, round(q[s][a], 6)])
                f.flush()
                print(f'EP {ep+1}/{args.episodes}: before={before:.2f} '
                      f'after={after:.2f} delta={delta:+.2f}cm '
                      f'reward={reward:+d} epsilon={eps:.2f}')
        except KeyboardInterrupt:
            print('Interrupted by user.')
        finally:
            try:
                exchange(ser, 'off', timeout=2.0)
            except Exception as e:
                print('Could not confirm OFF:', e, '-- cut servo power manually.')
    print('Saved CSV:', log.resolve())


if __name__ == '__main__':
    main()
