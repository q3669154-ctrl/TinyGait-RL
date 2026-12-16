"""MG996R manual calibration using the ESP32 V6 TCP protocol."""
import argparse
import ipaddress
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'v0.3.0'))
from train import TcpSerial, exchange

MIN_PULSE = 1400
MAX_PULSE = 1700
INITIAL_PULSE = 1500
STATUS = re.compile(r'STATUS upper=(\d+) lower=(\d+) enabled=([01]) stopped=([01])')
POSE = re.compile(r'POSE (\d+) (\d+)')


def expect_reply(controller, command, expected, timeout=8.0):
    reply = exchange(controller, command, timeout=timeout)
    if reply != expected:
        raise RuntimeError(f'{command} 回覆不符，預期 {expected!r}，實際 {reply!r}')


def disabled_status(controller):
    reply = exchange(controller, 'status')
    match = STATUS.fullmatch(reply)
    if not match or match[3] != '0':
        raise RuntimeError(f'無法確認 PWM 已關閉：{reply!r}')
    return (int(match[1]), int(match[2])), match[4] == '1'


def read_pose(controller):
    reply = exchange(controller, 'pose')
    match = POSE.fullmatch(reply)
    if not match:
        raise RuntimeError(f'無法確認指令姿態：{reply!r}')
    return int(match[1]), int(match[2])


def move(controller, axis, pose, pulse):
    index = 0 if axis == 'upper' else 1
    if not MIN_PULSE <= pulse <= MAX_PULSE:
        raise ValueError(f'脈寬須介於 {MIN_PULSE}–{MAX_PULSE} μs')
    expected = list(pose)
    expected[index] = pulse
    expect_reply(controller, f'{axis} {pulse}', f'OK {axis.upper()}')
    actual = read_pose(controller)
    if actual != tuple(expected):
        raise RuntimeError(f'指令姿態不符，預期 {tuple(expected)}，實際 {actual}')
    print(f'指令姿態 Upper={actual[0]} μs，Lower={actual[1]} μs')
    return actual


def confirm_pair(controller, pose):
    if not all(MIN_PULSE <= value <= MAX_PULSE for value in pose):
        raise RuntimeError(f'起始指令 {pose} 超出雙軸校正範圍')
    def check_stopped():
        expect_reply(controller, 'status',
                     f'STATUS upper={pose[0]} lower={pose[1]} enabled=0 stopped=1',
                     timeout=3.0)

    print('PWM 已關閉，保持 STOPPED。等待時每 5 秒檢查狀態。上次指令不代表實際角度。')
    print(f'確認兩軸可安全移至 {pose[0]} {pose[1]} 後，輸入這兩個數字啟用。')
    entry = timed_entry('Upper Lower（其他輸入取消）：', float('inf'), check_stopped)
    if entry.split() != list(map(str, pose)):
        return False
    check_stopped()
    return True


def timed_entry(prompt, deadline, check_stopped=None):
    # Only poll STATUS before RESET. Active sessions retain their idle deadline.
    print(prompt, end='', flush=True)
    next_check = time.monotonic() + 5
    if sys.platform == 'win32':
        import msvcrt
        line = ''
        while time.monotonic() < deadline:
            if check_stopped and time.monotonic() >= next_check:
                print()
                check_stopped()
                print(prompt + line, end='', flush=True)
                next_check = time.monotonic() + 5
            if not msvcrt.kbhit():
                time.sleep(0.03)
                continue
            char = msvcrt.getwch()
            if char in ('\x00', '\xe0'):
                msvcrt.getwch()
            elif char == '\x03':
                raise KeyboardInterrupt
            elif char in ('\r', '\n'):
                print()
                if time.monotonic() < deadline:
                    return line.strip()
                break
            elif char == '\b' and line:
                line = line[:-1]
                print('\b \b', end='', flush=True)
            elif char.isprintable():
                line += char
                print(char, end='', flush=True)
    else:
        import select
        while time.monotonic() < deadline:
            timeout = 5 if check_stopped else max(0, deadline - time.monotonic())
            if select.select([sys.stdin], [], [], timeout)[0]:
                line = input()
                if time.monotonic() < deadline:
                    return line.strip()
                break
            if check_stopped:
                print()
                check_stopped()
                print(prompt, end='', flush=True)
    print('\n輸入逾時，停止校正。')
    return 'OFF'


def dual_session(controller, pose, confirmed):
    if pose != confirmed or not all(MIN_PULSE <= value <= MAX_PULSE for value in pose):
        raise RuntimeError('起始姿態與確認值不符，未啟用雙軸，請重新確認。')
    # V6 writes both channels even when the requested position is unchanged.
    pose = move(controller, 'upper', pose, pose[0])
    expect_reply(controller, 'status',
                 f'STATUS upper={pose[0]} lower={pose[1]} enabled=1 stopped=0')
    deadline = time.monotonic() + 8
    while True:
        entry = timed_entry('Upper Lower（每軸最多變更 10 μs，8 秒內送出）或 OFF：', deadline)
        if entry.casefold() == 'off':
            return
        if not re.fullmatch(r'[0-9]{4}\s+[0-9]{4}', entry):
            print('請輸入兩個四位整數，以空格分隔。')
            continue
        target = tuple(map(int, entry.split()))
        if not all(MIN_PULSE <= value <= MAX_PULSE for value in target):
            print(f'兩軸均須在 {MIN_PULSE}–{MAX_PULSE} μs 內。')
            continue
        if any(abs(a - b) > 10 for a, b in zip(target, pose)):
            print('單次每軸最多變更 10 μs。')
            continue
        for i, joint in enumerate(('upper', 'lower')):
            if target[i] != pose[i]:
                pose = move(controller, joint, pose, target[i])
        expect_reply(controller, 'status',
                     f'STATUS upper={pose[0]} lower={pose[1]} enabled=1 stopped=0')
        deadline = time.monotonic() + 8


def calibrate(controller, axis):
    try:
        confirmed, initially_stopped = disabled_status(controller)
        if axis == 'both':
            if not initially_stopped:
                raise RuntimeError('未確認 STOPPED，取消雙軸校正。')
            if not confirm_pair(controller, confirmed):
                print('已取消校正。')
                return
        expect_reply(controller, 'reset', 'OK RESET')
        status_pose, stopped = disabled_status(controller)
        if stopped:
            raise RuntimeError('RESET 後仍處於 STOPPED')
        pose = read_pose(controller)
        if pose != status_pose:
            raise RuntimeError(f'姿態回覆不一致：STATUS {status_pose}，POSE {pose}')
        if axis == 'both':
            return dual_session(controller, pose, confirmed)
        index = 0 if axis == 'upper' else 1
        if not MIN_PULSE <= pose[index] <= MAX_PULSE:
            raise RuntimeError(f'{axis.upper()} 起始指令 {pose[index]} μs 超出校正範圍')
        pose = move(controller, axis, pose, INITIAL_PULSE)
        deadline = time.monotonic() + 8
        while True:
            entry = timed_entry(f'輸入 {MIN_PULSE}–{MAX_PULSE} μs，或 OFF 結束（8 秒內送出）：', deadline)
            if entry.casefold() == 'off':
                return
            if not re.fullmatch(r'[0-9]{4}', entry) or not MIN_PULSE <= int(entry) <= MAX_PULSE:
                print(f'請輸入 {MIN_PULSE}–{MAX_PULSE} 的整數或 OFF。')
                continue
            pose = move(controller, axis, pose, int(entry))
            deadline = time.monotonic() + 8
    finally:
        pending_error = sys.exc_info()[0] is not None
        try:
            expect_reply(controller, 'off', 'OK OFF', timeout=3.0)
        except (OSError, RuntimeError, KeyboardInterrupt) as exc:
            print('警告：OFF 未確認，請在現場安全切斷馬達供電。', file=sys.stderr)
            if not pending_error:
                raise RuntimeError('OFF 未確認') from exc
        else:
            print('ESP32 已確認 OFF。')


def main(argv=None):
    parser = argparse.ArgumentParser(description='TinyGait MG996R 單軸或雙軸校正')
    parser.add_argument('--host', required=True, type=ipaddress.IPv4Address)
    parser.add_argument('--tcp-port', type=int, default=8765)
    parser.add_argument('--axis', required=True, type=str.lower, choices=('upper', 'lower', 'both'))
    args = parser.parse_args(argv)
    if not 1 <= args.tcp_port <= 65535:
        parser.error('--tcp-port 須介於 1 至 65535')
    print(f'目標 {args.host}:{args.tcp_port}，校正 {args.axis.upper()}。')
    if args.axis == 'both':
        print('請確認供電可支援雙軸、機構無干涉、手已離開且能立即切斷供電。')
        print('啟用時兩軸可能一起移動。後續先調 Upper 再調 Lower。')
    else:
        other_axis = 'LOWER' if args.axis == 'upper' else 'UPPER'
        print(f'初始指令為 1500 μs。V6 會寫入兩路 PWM。請先在斷電時拔除 {other_axis} 伺服接頭，'
              '再確認測試軸活動範圍與供電安全。')
    try:
        if input('安全條件確認後輸入 YES，其餘輸入會取消：').strip() != 'YES':
            print('已取消校正。')
            return 0
        if not sys.stdin.isatty():
            raise RuntimeError('請使用互動式終端機執行校正。')
        with TcpSerial(str(args.host), args.tcp_port) as controller:
            calibrate(controller, args.axis)
    except KeyboardInterrupt:
        print('\n已停止校正。')
        return 130
    except (EOFError, OSError, RuntimeError, ValueError) as exc:
        print(f'校正已停止：{exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
