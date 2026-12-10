"""TinyGait v0.4.0 EXP009 reward threshold optimization; V6 TCP firmware."""
import argparse
import csv
import json
import os
import math
import random
import time
from pathlib import Path

import socket
import sys
import tempfile
from collections import deque


class TcpSerial:
    """Minimal line-oriented TCP transport compatible with the existing V5 exchange()."""
    def __init__(self, host, port, timeout=0.3):
        try:
            self.sock = socket.create_connection((host, port), timeout=8)
        except OSError as exc:
            raise ConnectionError(
                f"無法連線 ESP32 {host}:{port}：{exc}\n"
                "請確認 ESP32 序列監控顯示的實際 IP、Wi-Fi 已連線，"
                "並在 PowerShell 執行 Test-NetConnection <IP> -Port 8765。"
            ) from exc
        self.sock.settimeout(timeout)
        self.buf=bytearray()
    def __enter__(self): return self
    def __exit__(self,*exc): self.sock.close()
    def reset_input_buffer(self):
        # Do NOT discard partial TCP data: unlike serial, TCP is a stream.
        pass
    def write(self,data): self.sock.sendall(data)
    def flush(self): pass
    def readline(self):
        while b'\n' not in self.buf:
            try:
                chunk=self.sock.recv(512)
            except socket.timeout:
                return b''
            if not chunk: raise ConnectionError('ESP32 TCP connection closed')
            self.buf.extend(chunk)
            if len(self.buf)>4096: raise RuntimeError('TCP reply too long')
        end=self.buf.index(10)+1
        line=bytes(self.buf[:end]);del self.buf[:end]
        return line

HOME = (1600, 1600)
LOW, HIGH = 1350, 1850  # Physical safety envelope.
POSITIONS = (1400, 1500, 1600, 1700, 1800)
STATES = tuple((upper, lower) for upper in POSITIONS for lower in POSITIONS)
STATE_INDEX = {pose: index for index, pose in enumerate(STATES)}
ACTIONS = ((0, 100), (0, -100), (1, 100), (1, -100),
           (0, 200), (0, -200), (1, 200), (1, -200))
LEGAL_ACTIONS = tuple(
    tuple(i for i, (axis, delta) in enumerate(ACTIONS) if pose[axis] + delta in POSITIONS)
    for pose in STATES
)
STATE_COUNT, ACTION_COUNT = len(STATES), len(ACTIONS)
CHECKPOINT_VERSION = '0.4.0'
ALPHA = 0.1
GAMMA = 0.95
EPSILON_START = 1.0
EPSILON_END = 0.1
DEADBAND_CM = 0.1
STEP_PENALTY = -0.02
MAX_ABS_DELTA_CM = 15.0
MOVE_DELAY_S = 0.2
CSV_FIELDS = [
    'episode', 'step', 'upper', 'lower', 'action', 'next_upper', 'next_lower',
    'before_cm', 'after_cm', 'reward', 'epsilon', 'status', 'global_step',
    'explore', 'cycle_period', 'cycle_net_cm', 'cycle_valid',
]


def encode_state(pose):
    try:
        return STATE_INDEX[pose]
    except KeyError:
        raise ValueError(f'Pose {pose} is outside the EXP009 state space; stopping') from None


def decode_state(index):
    if not 0 <= index < STATE_COUNT:
        raise ValueError(f'Invalid EXP009 state index: {index}')
    return STATES[index]


def legal(pose):
    return LEGAL_ACTIONS[encode_state(pose)]


def exchange(ser, cmd, timeout=8.0):
    ser.reset_input_buffer()
    ser.write((cmd + '\n').encode('ascii'))
    ser.flush()
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        line = ser.readline().decode('ascii', 'replace').strip()
        if not line:
            continue
        print('ESP>', line)
        if line.startswith('ERR '):
            raise RuntimeError(f'{cmd}: {line}')
        if line.startswith(('OK ', 'DIST ', 'POSE ', 'STATUS ')):
            return line
    raise TimeoutError(f'No response for {cmd!r}')


def ok(ser, cmd):
    line = exchange(ser, cmd)
    if not line.startswith('OK '):
        raise RuntimeError(f'Expected OK for {cmd!r}, got {line!r}')
    return line


def distance(ser, before=None, attempts=3):
    """Retry only sensor failures; never retry transport/protocol faults.
    A recovered reading is a new baseline, not a learning reward.
    """
    last = None
    for attempt in range(1, attempts + 1):
        try:
            line = exchange(ser, 'distance')
        except RuntimeError as exc:
            if str(exc) != 'distance: ERR DISTANCE':
                raise
            line = 'DIST nan'
        parts = line.split()
        if len(parts) != 2 or parts[0] != 'DIST':
            raise RuntimeError(f'Unexpected distance response: {line!r}')
        d = float(parts[1])
        if math.isfinite(d) and 0 < d < 15:
            return d, 'too_close'
        if math.isfinite(d) and 15 <= d <= 250:
            if before is None or abs(before-d) <= MAX_ABS_DELTA_CM:
                return d, 'ok' if attempt == 1 else 'recovered'
            if last is not None and abs(last-d) <= 2.0:
                return d, 'recovered'
            last = d
        else:
            last = None
        print(f'Distance anomaly {attempt}/{attempts}: {d}; no movement during retry')
        if attempt < attempts:
            time.sleep(0.25)
    return None, 'invalid'


def verify_pose(ser, expected):
    reply = exchange(ser, 'pose')
    fields = reply.split()
    if len(fields) != 3 or fields[0] != 'POSE':
        raise RuntimeError(f'Unexpected pose reply: {reply!r}')
    try:
        actual = (int(fields[1]), int(fields[2]))
    except ValueError:
        raise RuntimeError(f'Invalid pose reply: {reply!r}') from None
    encode_state(actual)
    if actual != expected:
        raise RuntimeError(f'Commanded pose {expected} does not match feedback {actual}; stopping')


def checked_step(ser, pose, action):
    if action not in legal(pose):
        raise ValueError(f'Illegal action {action} from pose {pose}; stopping')
    axis, delta = ACTIONS[action]
    target = list(pose)
    target[axis] += delta
    expected = tuple(target)
    if not all(LOW <= x <= HIGH for x in expected):
        raise ValueError(f'Unsafe target {expected}; stopping')
    joint = ('upper', 'lower')[axis]
    reply = ok(ser, f'{joint} {expected[axis]}')
    if reply != f'OK {joint.upper()}':
        raise RuntimeError(f'Unexpected movement reply: {reply!r}')
    verify_pose(ser, expected)
    time.sleep(MOVE_DELAY_S)
    return expected



PROJECT_ROOT = Path(__file__).resolve().parents[2]
RUN_DIR = PROJECT_ROOT / 'runs' / 'v0.4.0' / 'EXP009'


def load_checkpoint(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('version') != CHECKPOINT_VERSION:
        raise ValueError('EXP009 requires a v0.4.0 checkpoint')
    if (data.get('states') != [list(pose) for pose in STATES]
            or data.get('actions') != [list(action) for action in ACTIONS]
            or data.get('range') != [LOW, HIGH]):
        raise ValueError('Checkpoint state or action configuration mismatch')
    for key, minimum in (('completed', 0), ('steps_per_episode', 1), ('decay_steps', 1)):
        if type(data.get(key)) is not int or data[key] < minimum:
            raise ValueError(f'Invalid checkpoint field: {key}')
    for key in ('q', 'visits', 'updates'):
        table = data.get(key)
        if (not isinstance(table, list) or len(table) != STATE_COUNT
                or any(not isinstance(row, list) or len(row) != ACTION_COUNT for row in table)):
            raise ValueError(f'Invalid checkpoint dimensions: {key}')
        for row in table:
            for value in row:
                if key == 'q':
                    if type(value) not in (int, float) or not math.isfinite(value):
                        raise ValueError('Invalid Q value')
                elif type(value) is not int or value < 0:
                    raise ValueError(f'Invalid checkpoint count: {key}')
    return data


def save_checkpoint(path, data):
    with tempfile.NamedTemporaryFile(
        mode='w', encoding='utf-8', dir=path.parent, prefix=path.name + '.',
        suffix='.tmp', delete=False,
    ) as stream:
        tmp = Path(stream.name)
        try:
            json.dump(data, stream, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.replace(tmp, path)
        finally:
            stream.close()
            tmp.unlink(missing_ok=True)


def verify_resume_csv(path, completed):
    if not path.exists() and completed == 0:
        return
    with path.open(encoding='utf-8', newline='') as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != CSV_FIELDS:
            raise ValueError('Training CSV format does not match EXP009')
        last_step = 0
        for row in reader:
            recorded_step = int(row['global_step'])
            if row['status'] in ('ok', 'recovered'):
                last_step += 1
            if recorded_step != last_step:
                raise ValueError('Training CSV step sequence does not match EXP009')
    if last_step != completed:
        raise ValueError(f'Training CSV has {last_step} completed steps; checkpoint has {completed}')


def distance_reward(delta):
    # Preserve the decimal threshold when subtracting two firmware readings as floats.
    outside_deadband = abs(delta) >= DEADBAND_CM or math.isclose(
        abs(delta), DEADBAND_CM, rel_tol=0.0, abs_tol=1e-12
    )
    return (delta if outside_deadband else 0) + STEP_PENALTY


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',required=True)
    parser.add_argument('--tcp-port',type=int,default=8765)
    parser.add_argument('--mode',choices=['connect','train','test','diagnostic'],default='connect')
    parser.add_argument('--episodes', type=int, default=100)
    parser.add_argument('--steps',type=int,default=100)
    parser.add_argument('--safe-range-confirmed',action='store_true')
    parser.add_argument('--qtable',type=Path, default=RUN_DIR / 'checkpoint.json')
    parser.add_argument('--csv',type=Path)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--fresh',action='store_true',help='Start new run; requires unused checkpoint and CSV paths')
    parser.add_argument('--save-every',type=int,default=10)
    parser.add_argument('--decay-steps',type=int,default=8000)
    a=parser.parse_args()
    if a.csv is None:
        a.csv = RUN_DIR / ('evaluation.csv' if a.mode == 'test' else 'training.csv')
    path = a.qtable.resolve()
    a.csv = a.csv.resolve()
    if a.mode in ('train', 'test'):
        outputs = (a.csv, path) if a.mode == 'train' else (a.csv,)
        if any(not p.is_relative_to(RUN_DIR.resolve()) for p in outputs):
            parser.error('Training and test outputs must be inside runs/v0.4.0/EXP009/')
        if path == a.csv:
            parser.error('Checkpoint and CSV must have distinct paths')
    if a.mode == 'train' and a.resume == a.fresh:
        parser.error('Training requires exactly one of --resume or --fresh')
    if a.decay_steps<1: parser.error("decay-steps must be positive")
    if a.save_every<1: parser.error('save-every must be positive')
    if a.mode!='connect' and not a.safe_range_confirmed: parser.error('Verify all joint combinations safely first')
    if not 1<=a.episodes<=1000 or not 1<=a.steps<=1000: parser.error('Invalid episode/step count')
    q = [[0.0] * ACTION_COUNT for _ in STATES]
    visits = [[0] * ACTION_COUNT for _ in STATES]
    updates = [[0] * ACTION_COUNT for _ in STATES]
    completed = 0
    target = a.episodes * a.steps
    if a.fresh and (path.exists() or a.csv.exists()):
        parser.error('--fresh requires unused paths')
    if a.resume or a.mode == 'test':
        data = load_checkpoint(path)
        q, visits, updates = data['q'], data['visits'], data['updates']
        completed = data['completed']
        if a.mode == 'train':
            if data['decay_steps'] != a.decay_steps or data['steps_per_episode'] != a.steps:
                raise ValueError('Keep --steps and --decay-steps unchanged when resuming')
            verify_resume_csv(a.csv, completed)
    if a.mode == 'train' and completed >= target:
        print(f'Target already reached: {completed}/{target}')
        return
    print(f'Progress: {completed}/{target}' if a.mode == 'train' else f'Policy checkpoint: {completed} completed training steps')
    training_csv_opened = False

    def save():
        if a.mode == 'train' and training_csv_opened:
            save_checkpoint(path, dict(
                version=CHECKPOINT_VERSION, q=q, completed=completed, states=STATES,
                actions=ACTIONS, range=[LOW, HIGH], steps_per_episode=a.steps,
                decay_steps=a.decay_steps, visits=visits, updates=updates,
            ))

    if a.mode=='test' and a.csv.exists(): raise FileExistsError(a.csv)
    if a.mode in ('train', 'test'):
        for output in outputs:
            output.parent.mkdir(parents=True, exist_ok=True)
    with TcpSerial(a.host,a.tcp_port) as ser:
        if a.mode=='connect':
            print(exchange(ser,'status')); return
        try:
            ok(ser,'reset'); ok(ser,'home'); time.sleep(0.5)
            verify_pose(ser, HOME)
            pose = HOME
            if a.mode=='diagnostic':
                for action in (0,1,2,3,4,5,6,7):
                    print(f'Diagnostic action {action}: {ACTIONS[action]}')
                    pose=checked_step(ser,pose,action)
                    time.sleep(0.7)
                return
            with a.csv.open('a' if a.resume and a.mode == 'train' else 'x', newline='', encoding='utf-8') as f:
                training_csv_opened = a.mode == 'train'
                w=csv.writer(f)
                if f.tell() == 0:
                    w.writerow(CSV_FIELDS)
                    f.flush()
                before, initial_status=distance(ser)
                if before is None or before<15: raise RuntimeError("Invalid initial distance or target too close")
                history = deque(maxlen=24)
                start_episode, start_step = divmod(completed, a.steps) if a.mode == 'train' else (0, 0)
                for ep in range(start_episode, a.episodes):
                    total=0; valid=0; eps=0.0
                    for step in range(start_step if ep == start_episode else 0, a.steps):
                        if before is None or before<15: raise RuntimeError('Invalid distance or target too close; stopping')
                        choices=legal(pose); row=q[encode_state(pose)]
                        eps = 0.0 if a.mode == 'test' else max(
                            EPSILON_END, EPSILON_START - (EPSILON_START - EPSILON_END) * completed / a.decay_steps
                        )
                        explore=random.random()<eps
                        act=random.choice(choices) if explore else random.choice([i for i in choices if row[i]==max(row[j] for j in choices)])
                        nxt=checked_step(ser,pose,act)
                        after, status=distance(ser,before)
                        reward=None
                        if a.mode=='train': visits[encode_state(pose)][act]+=1
                        if status=='ok':
                            delta = before - after
                            reward = distance_reward(delta)
                            if a.mode=='train':
                                row[act] += ALPHA * (reward + GAMMA * max(q[encode_state(nxt)][j] for j in legal(nxt)) - row[act])
                                updates[encode_state(pose)][act]+=1
                            total+=reward; valid+=1; status='ok'
                        if a.mode=='train' and status in ('ok','recovered'):
                            completed+=1
                        history.append((pose,act,nxt,before,after,status))
                        h=list(history); period=net=cycle_valid=''
                        for k in range(2,min(12,len(h)//2)+1):
                            if [x[:3] for x in h[-k:]]==[x[:3] for x in h[-2*k:-k]] and h[-k][0]==nxt:
                                period=k; cycle_valid=int(all(x[5]=='ok' for x in h[-2*k:])); net=h[-k][3]-after if cycle_valid else ''; break
                        w.writerow([ep+1,step+1,*pose,act,*nxt,before,after,reward,eps,status,completed if a.mode=='train' else ep*a.steps+step+1,int(explore),period,net,cycle_valid]); f.flush()
                        if a.mode=='train' and completed%a.save_every==0: save()
                        print(f"Step {ep*a.steps+step+1}: action={act} pose={nxt} reward={reward}")
                        pose=nxt
                        before=after
                        if status=='too_close': raise RuntimeError(f'Target too close: {after} cm; stopping')
                        if status=='invalid' or after is None: raise RuntimeError('Distance not reliable after 3 attempts; stopping')
                    save(); print(f'Episode {ep+1}: reward={total:.3f}, valid={valid}/{a.steps}, epsilon={eps:.3f}')
        finally:
            original_error = sys.exc_info()[1]
            save_error = None
            shutdown_error = None
            try:
                save()
                if training_csv_opened: print(f'Checkpoint saved: {completed}/{target} -> {path}')
            except Exception as exc:
                save_error = exc
                print(f'[ERROR] Checkpoint save failed: {exc}', file=sys.stderr)
            finally:
                # Never accept a delayed movement acknowledgement as OFF.
                try:
                    reply = exchange(ser, 'off', timeout=3.0)
                    if reply != 'OK OFF':
                        raise RuntimeError(f'Unexpected OFF reply: {reply!r}')
                    print('[SAFETY] OFF acknowledged by ESP32.')
                except Exception as exc:
                    shutdown_error = exc
                    print(f'[WARNING] OFF not confirmed: {exc}', file=sys.stderr)
                    print('[SAFETY] Stop training and manually disconnect motor power if needed.', file=sys.stderr)
            # Preserve the original training exception, if any.
            if original_error is None:
                if save_error is not None:
                    raise save_error
                if shutdown_error is not None:
                    raise SystemExit(2)

if __name__=='__main__': main()
