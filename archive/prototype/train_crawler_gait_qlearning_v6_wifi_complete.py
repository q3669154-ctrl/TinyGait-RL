"""Swapped-servo gait exploration for ESP32 two-servo crawler.

Wi-Fi transport: Python standard library only (no pyserial required)
Firmware commands: reset, home, act 0..3, distance, off
ACT replies: OK ACT <action> <upper> <lower>; firmware ACT step = 50 us.

This is a one-state, episodic tabular Q-learning baseline (gamma=0):
each action is one complete gait with a candidate amplitude/timing.
Direction signs must be established manually, never guessed.
"""
import argparse
import csv
import math
import random
import re
import time
from pathlib import Path

import socket
import statistics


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
LOW, HIGH = 1350, 1850  # Requires physical verification of BOTH joints at both endpoints.
FIRMWARE_STEP = 50
ALPHA = 0.25
EPSILON_START = 0.8
EPSILON_END = 0.1
DEADBAND_CM = 0.5  # Must be calibrated using repeated full-gait stationary controls.
MAX_ABS_DELTA_CM = 15.0
MOVE_DELAY_S = 0.18
SETTLE_S = 1.2
# (lower swing amplitude, upper lift/plant amplitude, pause per phase)
GAITS = [(150, 150, 0.30), (200, 200, 0.35),
         (250, 150, 0.40), (150, 250, 0.40), (250, 250, 0.45)]
ACT_REPLY = re.compile(r'^OK ACT ([0-3]) (-?\d+) (-?\d+)$')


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


def distance(ser, attempts=5, valid_target=3, retry_delay=0.25):
    """Take median of up to three valid firmware-filtered readings.

    Invalid readings never produce a negative reward.
    """
    readings = []
    for attempt in range(1, attempts + 1):
        try:
            line = exchange(ser, 'distance')
            parts = line.split()
            if len(parts) != 2 or parts[0] != 'DIST':
                raise ValueError(f'Unexpected distance response: {line!r}')
            d = float(parts[1])
            if not math.isfinite(d) or not 5 <= d <= 250:
                raise ValueError(f'Invalid distance: {d}')
            readings.append(d)
            if len(readings) >= valid_target:
                return statistics.median(readings)
        except (RuntimeError, TimeoutError, ValueError) as exc:
            print(f'Distance attempt {attempt}/{attempts} failed: {exc}')
        if attempt < attempts:
            time.sleep(retry_delay)
    print(f'Only {len(readings)}/{valid_target} valid distance samples')
    return None


def checked_step(ser, pose, action):
    u, l = pose
    changes = ((FIRMWARE_STEP, 0), (-FIRMWARE_STEP, 0),
               (0, FIRMWARE_STEP), (0, -FIRMWARE_STEP))
    du, dl = changes[action]
    expected = (u + du, l + dl)
    if not all(LOW <= x <= HIGH for x in expected):
        raise ValueError(f'Unsafe target {expected}; stopping')
    reply = ok(ser, f'act {action}')
    match = ACT_REPLY.fullmatch(reply)
    if not match:
        raise RuntimeError(f'Cannot verify ACT reply: {reply!r}')
    got_action, got_u, got_l = map(int, match.groups())
    if (got_action, got_u, got_l) != (action, *expected):
        raise RuntimeError(f'Firmware mismatch: expected {expected}, got {(got_u, got_l)}')
    time.sleep(MOVE_DELAY_S)
    return expected


def go_to(ser, pose, target):
    if not all(LOW <= x <= HIGH for x in target):
        raise ValueError(f'Target outside calibrated range: {target}')
    for axis in (0, 1):
        if (target[axis] - pose[axis]) % FIRMWARE_STEP:
            raise ValueError(f'Target not on 50us firmware grid: {target}')
        while pose[axis] != target[axis]:
            increasing = target[axis] > pose[axis]
            action = (0 if increasing else 1) if axis == 0 else (2 if increasing else 3)
            pose = checked_step(ser, pose, action)
    return pose


def gait(ser, lower_forward_sign, upper_lift_sign, lower_amp, upper_amp, dwell):
    """Lift (Upper) -> swing forward (Lower) -> plant (Upper) ->
    push backward (Lower) -> lift (Upper) -> recover (Lower).

    Upper=HOME+upper_lift_sign*upper_amp is lifted;
    Upper=HOME-upper_lift_sign*upper_amp is planted.
    Lower=HOME+lower_forward_sign*lower_amp is forward;
    Lower=HOME-lower_forward_sign*lower_amp is backward.
    Direction signs must be checked by eye with the robot raised.
    """
    lift = HOME[0] + upper_lift_sign * upper_amp
    plant = HOME[0] - upper_lift_sign * upper_amp
    forward = HOME[1] + lower_forward_sign * lower_amp
    backward = HOME[1] - lower_forward_sign * lower_amp
    stages = [
        ('LIFT', (lift, HOME[1])),
        ('SWING_FORWARD', (lift, forward)),
        ('PLANT', (plant, forward)),
        ('PUSH_BACK', (plant, backward)),
        ('LIFT_AGAIN', (lift, backward)),
        ('RECOVER', (lift, HOME[1])),
        ('HOME', HOME),
    ]
    pose = HOME
    for name, target in stages:
        print(f'  {name}: {target}')
        pose = go_to(ser, pose, target)
        time.sleep(dwell)
    return pose


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', required=True, help='ESP32 IP printed by Arduino Serial Monitor')
    parser.add_argument('--tcp-port', type=int, default=8765)
    parser.add_argument('--mode', choices=('connect', 'diagnostic', 'train'), default='connect')
    parser.add_argument('--episodes', type=int, default=2)
    parser.add_argument('--cycles', type=int, default=1, help='gait cycles per episode (1..3)')
    parser.add_argument('--lower-forward-sign', type=int, choices=(-1, 1), default=1,
                        help='+1 if lower increase moves foot forward, else -1')
    parser.add_argument('--upper-lift-sign', type=int, choices=(-1, 1), default=1,
                        help='+1 if upper increase lifts foot, else -1')
    parser.add_argument('--safe-range-confirmed', action='store_true')
    parser.add_argument('--diagnostic-amplitude', type=int, choices=(150, 200, 250), default=150,
                        help='Test 150, then 200, then 250; only after verifying the entire motion is safe')
    parser.add_argument('--csv', default='crawler_gait_qlearning_log.csv')
    args = parser.parse_args()
    if args.mode != 'connect' and not args.safe_range_confirmed:
        parser.error('Manually verify both servo joints across 1350..1850 first; then pass --safe-range-confirmed')
    if not 1 <= args.episodes <= 1000 or not 1 <= args.cycles <= 3:
        parser.error('episodes must be 1..1000 and cycles 1..3')
    if args.mode == 'train':
        print('WARNING: training candidates include 250us offsets; test diagnostic 250 on BOTH axes first.')
    random.seed()
    q = [0.0] * len(GAITS)
    print('CAUTION: Keep robot supervised. Disconnect servo power if it stalls.')
    print('A 250us offset from HOME reaches 1350 or 1850; physical safety must be verified.')
    print('A serial OK reply confirms a commanded target, NOT physical movement.')
    print('Direction signs:', args.lower_forward_sign, args.upper_lift_sign)
    print('GAITS:', GAITS)
    print('If the foot swings backward in SWING_FORWARD, reverse --lower-forward-sign.')
    print('If the foot pushes on the floor during RECOVER, verify Upper lift direction.')
    with TcpSerial(args.host, args.tcp_port, timeout=0.3) as ser:
        time.sleep(0.2)
        try:
            if args.mode == 'connect':
                print('Connected to ESP32. Checking STATUS without moving servos...')
                line = exchange(ser, 'status')
                if not line.startswith('STATUS '):
                    raise RuntimeError(f'Unexpected STATUS response: {line!r}')
                print('Wi-Fi connection test OK. No motor movement requested.')
                return
            ok(ser, 'reset')
            ok(ser, 'home')
            time.sleep(SETTLE_S)
            if args.mode == 'diagnostic':
                print(f'Diagnostic: {args.diagnostic_amplitude}us offset per side; verify lift, plant and push.')
                amp = args.diagnostic_amplitude
                gait(ser, args.lower_forward_sign, args.upper_lift_sign, amp, amp, 0.35)
                print('Diagnostic complete. Do not train unless phases move as intended.')
                return
            with Path(args.csv).open('w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['episode', 'gait_id', 'lower_amp_us', 'upper_amp_us',
                                 'dwell_s', 'cycles', 'before_cm', 'after_cm',
                                 'delta_cm', 'reward', 'epsilon', 'q_after', 'status'])
                for ep in range(args.episodes):
                    eps = EPSILON_END + (EPSILON_START - EPSILON_END) * (1 - ep / max(1, args.episodes-1))
                    if random.random() < eps:
                        action = random.randrange(len(GAITS))
                    else:
                        best = max(q)
                        action = random.choice([i for i, v in enumerate(q) if v == best])
                    params = GAITS[action]
                    ok(ser, 'home')
                    time.sleep(SETTLE_S)
                    before = distance(ser)
                    if before is None:
                        print('Skipping episode: no valid starting distance.')
                        writer.writerow([ep+1, action, *params, args.cycles, '', '', '', '', round(eps, 3), round(q[action], 6), 'invalid_before_distance'])
                        f.flush()
                        continue
                    print(f'EP {ep+1}/{args.episodes}: gait={action}, params={params}, epsilon={eps:.2f}')
                    for _ in range(args.cycles):
                        gait(ser, args.lower_forward_sign, args.upper_lift_sign, *params)
                    time.sleep(SETTLE_S)
                    after = distance(ser)
                    if after is None:
                        print('Skipping reward/Q update: no valid ending distance.')
                        writer.writerow([ep+1, action, *params, args.cycles, round(before, 3), '', '', '', round(eps, 3), round(q[action], 6), 'invalid_after_distance'])
                        f.flush()
                        continue
                    delta = before - after
                    status = 'accepted'
                    reward = 0
                    if abs(delta) > MAX_ABS_DELTA_CM:
                        status = 'rejected_outlier'
                    else:
                        reward = 1 if delta > DEADBAND_CM else (-1 if delta < -DEADBAND_CM else 0)
                        # One-state episodic tabular Q-learning: terminal next state => gamma*0.
                        q[action] += ALPHA * (reward - q[action])
                    writer.writerow([ep+1, action, params[0], params[1], params[2],
                                     args.cycles, round(before, 3), round(after, 3),
                                     round(delta, 3), reward, round(eps, 3),
                                     round(q[action], 6), status])
                    f.flush()
                    print(f'  delta={delta:+.3f}cm reward={reward:+d} status={status}; Q={q}')
                print('Saved:', Path(args.csv).resolve())
        except KeyboardInterrupt:
            print('Interrupted. Stopping motion.')
        finally:
            try:
                if args.mode != 'connect':
                    exchange(ser, 'off', timeout=2.0)
            except Exception as exc:
                print('Could not confirm OFF:', exc, 'Disconnect servo power manually.')


if __name__ == '__main__':
    main()
