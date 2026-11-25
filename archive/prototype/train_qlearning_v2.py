"""ESP32 two-servo crawler: safe motion diagnostic + tabular Q-learning.

pip install pyserial

First (after verifying both servo ranges manually):
  python train_qlearning_v2.py --port COM1 --mode diagnostic --safe-range-confirmed
Then:
  python train_qlearning_v2.py --port COM1 --mode train --episodes 2 --safe-range-confirmed

ESP32 firmware must implement: reset, home, act 0..3, distance, off.
Firmware `act` moves exactly 50 us per command. Python groups 2 firmware
commands into one 100 us Q-learning action, checking every reply.
"""
import argparse
import csv
import math
import random
import time
from pathlib import Path

import serial

HOME = (1600, 1600)
LOW, HIGH = 1400, 1800
FIRMWARE_STEP = 50
LEARNING_STEP = 100  # 2 ESP32 act commands per Q-learning action
ACTIONS = 4
MAX_STEPS = 16
ALPHA = 0.25
GAMMA = 0.90
EPSILON_START = 0.8
EPSILON_END = 0.1
DEADBAND_CM = 0.5  # must be calibrated under dynamic motion
MAX_ABS_DELTA_CM = 15.0
MOVE_DELAY_S = 0.25
SETTLE_S = 0.8

GRID = list(range(LOW, HIGH + 1, LEARNING_STEP))
N = len(GRID)


def state_index(p):
    u, l = p
    if not (LOW <= u <= HIGH and LOW <= l <= HIGH):
        raise ValueError(f'Out-of-range pose: {p}')
    if (u - LOW) % LEARNING_STEP or (l - LOW) % LEARNING_STEP:
        raise ValueError(f'Pose not on learning grid: {p}')
    return ((u - LOW) // LEARNING_STEP) * N + ((l - LOW) // LEARNING_STEP)


def valid_actions(p):
    u, l = p
    return [i for i, ok in enumerate((
        u + LEARNING_STEP <= HIGH,
        u - LEARNING_STEP >= LOW,
        l + LEARNING_STEP <= HIGH,
        l - LEARNING_STEP >= LOW,
    )) if ok]


def next_pose(p, a, step=LEARNING_STEP):
    u, l = p
    return ((u + step, l), (u - step, l),
            (u, l + step), (u, l - step))[a]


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
    raise TimeoutError(f'No response to {cmd!r}')


def command_ok(ser, cmd):
    reply = exchange(ser, cmd)
    if not reply.startswith('OK '):
        raise RuntimeError(f'Expected OK for {cmd}, got {reply!r}')
    return reply


def measure(ser):
    line = exchange(ser, 'distance')
    if not line.startswith('DIST '):
        raise RuntimeError(f'Expected DIST response, got {line!r}')
    try:
        value = float(line.split()[1])
    except (ValueError, IndexError) as e:
        raise RuntimeError(f'Bad distance response: {line!r}') from e
    if not math.isfinite(value) or value <= 0:
        raise RuntimeError(f'Invalid distance: {value}')
    return value


def move_one_firmware_step(ser, pose, action):
    target = next_pose(pose, action, FIRMWARE_STEP)
    if not all(LOW <= v <= HIGH for v in target):
        raise ValueError(f'Unsafe target {target}')
    reply = command_ok(ser, f'act {action}')
    # ESP32 replies: OK ACT <action> <upper> <lower>
    fields = reply.split()
    if len(fields) < 5 or fields[:2] != ['OK', 'ACT']:
        raise RuntimeError(f'Cannot verify servo position: {reply!r}')
    try:
        actual_action = int(fields[2])
        actual = (int(fields[3]), int(fields[4]))
    except ValueError as e:
        raise RuntimeError(f'Invalid ACT reply: {reply!r}') from e
    if actual_action != action or actual != target:
        raise RuntimeError(f'Firmware/Python pose mismatch: expected {target}, got {actual}. Stop and check firmware STEP.')
    time.sleep(MOVE_DELAY_S)
    return target


def move_macro(ser, pose, action):
    if action not in valid_actions(pose):
        raise ValueError(f'Action {action} invalid at {pose}')
    for _ in range(LEARNING_STEP // FIRMWARE_STEP):
        pose = move_one_firmware_step(ser, pose, action)
    return pose


def go_to(ser, pose, target):
    # Move one axis at a time in 50us increments, checking each reply.
    for axis in range(2):
        while pose[axis] != target[axis]:
            diff = target[axis] - pose[axis]
            if diff % FIRMWARE_STEP:
                raise ValueError(f'Unreachable target: {target}')
            action = (0 if diff > 0 else 1) if axis == 0 else (2 if diff > 0 else 3)
            pose = move_one_firmware_step(ser, pose, action)
    return pose


def diagnostic(ser):
    print('DIAGNOSTIC: Observe whether the foot actually lifts. STOP if any servo stalls.')
    pose = HOME
    # Deliberately visit individual-axis endpoints, then paired poses.
    targets = [(1600, 1600), (1400, 1600), (1800, 1600),
               (1600, 1600), (1600, 1400), (1600, 1800),
               (1600, 1600), (1400, 1800), (1800, 1400), (1600, 1600)]
    for target in targets:
        print(f'POSE TARGET: {target}')
        pose = go_to(ser, pose, target)
        time.sleep(1.0)
    print('Diagnostic finished. Observe physical movement; OK ACT confirms command/target only.')


def train(ser, episodes, csv_path):
    q = [[0.0] * ACTIONS for _ in range(N * N)]
    print(f'Learning grid: {GRID}; Q-table: {len(q)}x{ACTIONS}; '
          f'firmware step: {FIRMWARE_STEP}; learning step: {LEARNING_STEP}')
    with Path(csv_path).open('w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['episode', 'step', 'state', 'action', 'next_state',
                         'before_cm', 'after_cm', 'delta_cm', 'reward', 'q_after_update'])
        for ep in range(episodes):
            command_ok(ser, 'home')
            time.sleep(SETTLE_S)
            before = measure(ser)
            pose = HOME
            transitions = []
            epsilon = EPSILON_END + (EPSILON_START - EPSILON_END) * (
                1 - ep / max(1, episodes - 1))
            for t in range(MAX_STEPS):
                s = state_index(pose)
                allowed = valid_actions(pose)
                if random.random() < epsilon:
                    action = random.choice(allowed)
                else:
                    best = max(q[s][i] for i in allowed)
                    action = random.choice([i for i in allowed if q[s][i] == best])
                pose2 = move_macro(ser, pose, action)
                transitions.append((s, action, state_index(pose2), pose2))
                pose = pose2
            command_ok(ser, 'home')
            time.sleep(SETTLE_S)
            after = measure(ser)
            delta = before - after
            if abs(delta) > MAX_ABS_DELTA_CM:
                print(f'EP {ep+1}: REJECTED outlier {delta:+.2f} cm')
                continue
            reward = 1 if delta > DEADBAND_CM else (-1 if delta < -DEADBAND_CM else 0)
            for j in range(len(transitions)-1, -1, -1):
                s, a, ns, np = transitions[j]
                terminal = j == len(transitions)-1
                r = reward if terminal else 0
                future = 0 if terminal else max(q[ns][i] for i in valid_actions(np))
                q[s][a] += ALPHA * (r + GAMMA * future - q[s][a])
                writer.writerow([ep+1, j+1, s, a, ns, round(before, 3),
                                 round(after, 3), round(delta, 3), r, round(q[s][a], 6)])
            f.flush()
            print(f'EP {ep+1}/{episodes}: before={before:.2f} after={after:.2f} '
                  f'delta={delta:+.2f}cm reward={reward:+d} epsilon={epsilon:.2f}')
    print('Saved CSV:', Path(csv_path).resolve())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', required=True)
    ap.add_argument('--mode', choices=('diagnostic', 'train'), default='diagnostic')
    ap.add_argument('--episodes', type=int, default=2)
    ap.add_argument('--csv', default='crawler_qlearning_log.csv')
    ap.add_argument('--safe-range-confirmed', action='store_true',
                    help='BOTH servos have been manually tested across 1400..1800')
    args = ap.parse_args()
    if not args.safe_range_confirmed:
        ap.error('First manually verify BOTH servos across 1400..1800; then use --safe-range-confirmed')
    if not 1 <= args.episodes <= 1000:
        ap.error('episodes must be 1..1000')
    if LEARNING_STEP % FIRMWARE_STEP:
        ap.error('Learning step must be divisible by firmware step')
    if any((v - LOW) % LEARNING_STEP for v in HOME):
        ap.error('HOME is not on learning grid')
    print('CAUTION: Have a physical servo-power cutoff ready. Ctrl+C is not an e-stop.')
    with serial.Serial(args.port, 115200, timeout=0.3, write_timeout=2) as ser:
        time.sleep(2.0)
        try:
            command_ok(ser, 'reset')
            command_ok(ser, 'home')
            if args.mode == 'diagnostic':
                diagnostic(ser)
            else:
                train(ser, args.episodes, args.csv)
        except KeyboardInterrupt:
            print('Interrupted by user.')
        finally:
            try:
                command_ok(ser, 'off')
            except Exception as e:
                print('Could not confirm OFF:', e, '-- disconnect servo power manually.')


if __name__ == '__main__':
    main()
