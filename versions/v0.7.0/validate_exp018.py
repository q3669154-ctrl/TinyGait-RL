"""EXP018：執行編譯好的離線重播器，逐筆核對輸出。"""
import argparse
import csv
import io
import subprocess
from pathlib import Path

import export_policy as ex

OUT = ex.ROOT / "experiments/v0.7.0/EXP018_policy_validation"
MODES = ["未啟用", "待命", "動作中", "複測", "鎖定", "停止未確認"]


def check(ok, context):
    if not ok:
        raise ValueError(f"比對失敗 {context}")


def execute(binary, inputs):
    result = subprocess.run([str(binary.resolve())], input="".join(inputs), text=True,
                            capture_output=True, check=True, timeout=15)
    lines = result.stdout.splitlines()
    check(len(lines) == len(inputs), "回覆筆數")
    return [tuple(map(int, line.split())) for line in lines]


def target(pose, action):
    result = list(pose)
    if action >= 0:
        axis, delta = ex.v4.ACTIONS[action]
        result[axis] += delta
    return tuple(result)


def compare(binary, q):
    commands, expected = [], []
    for i, pose in enumerate(ex.v4.STATES):
        legal = ex.v4.legal(pose)
        highest = max(q[i][j] for j in legal)
        ids = [j for j in legal if q[i][j] == highest]
        for k, action in enumerate(ids + [-1]):
            commands.append(f"P {pose[0]} {pose[1]} {k}\n")
            expected.append((ex.mask(legal), ex.mask(ids), action, *target(pose, action)))
    for u, l in [(1350,1600), (1600,1850), (1550,1500), (0,0)]:
        commands.append(f"P {u} {l} 0\n")
        expected.append((0,0,-1,u,l))
    for command, got, want in zip(commands, execute(binary, commands), expected):
        check(got == want, (command, got, want))


def scenarios():
    # B 重啟、A 人工啟動、D 新距離、T 僅推進時鐘、X 停止、F 停止未確認。
    return [
        ("連走百步", [100,101]*50, "2"*100),
        ("遠處跳動", [90,130,130,130], "2332"),
        ("線外", [45.1], "2"), ("線上", [45], "4"), ("線內", [44.9], "4"),
        ("EXP016", [86.951,16.001,85.253,"A",90], "24444"),
        ("夾近回波", [("E",i*65,x,0) for i,x in enumerate([90,90,10,90,90])] + [90], "114444"),
        ("極近", [2], "4"), ("上界", [250], "2"),
        ("超量程", [251]*4, "3334"), ("無回波", [0]*4, "3334"),
        ("無效後恢復", [0,90,90,90], "3332"),
        ("複測遇近", [90,130,15], "234"),
        ("反覆跳動", [90,130,90,130,90], "23334"),
        ("緩慢漂移", [90,130,133,136,139], "23334"),
        ("複測逾時", [0,("T",499),("T",500),("D",600,100,0)], "3344"),
        ("資料過期", [("D",0,100,200)]*4, "3334"),
        ("動作逾時", [90,("T",2000),("D",2100,100,0)], "244"),
        ("動作急停", [90,"X",90], "244"),
        ("複測急停", [90,130,"X",90], "2344"),
        ("停止未確認", [90,"F","A",100], "2555"),
        ("重新開機", [90,"B",90,"A",90], "20012"),
    ]


def replay(binary, q):
    commands, cases = [], []
    for name, seq, modes in scenarios():
        check(len(seq) == len(modes), name)
        for i, (event, mode) in enumerate(zip(["B","A"] + seq, "01"+modes)):
            op, ms, cm, age = "D", max(i-2,0)*100, 0, 0
            if isinstance(event, tuple):
                op, ms, cm, age = (event + (0,0))[:4]
            elif isinstance(event, str):
                op = event
            else:
                cm = event
            commands.append(f"{op} {ms} {cm} {age}\n")
            cases.append((name, op, ms, cm, age, int(mode)))
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow("案例 事件 時間_ms 距離_cm 資料年齡_ms 判斷 複測次數 模擬PWM Python動作 C++動作 上軸_us 下軸_us".split())
    pose = (1600,1600)
    for case, result in zip(cases, execute(binary, commands)):
        name, op, ms, cm, age, mode = case
        state, retries, pwm, sent, u, l = result
        if op == "B":
            pose = (1600,1600)
        action = -1
        if mode == 2 and op == "D":
            row = q[ex.v4.encode_state(pose)]
            action = max(ex.v4.legal(pose), key=lambda j: row[j])
            pose = target(pose, action)
        check((state,pwm,sent,u,l) == (mode,int(mode==2),action,*pose), (case,result))
        check(0 <= retries <= 3, case)
        writer.writerow([name,op,ms,cm if op in ("D","E") else "",age,MODES[state],retries,pwm,action,sent,u,l])
    return stream.getvalue().encode("utf-8-sig")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    ex.export(check=True)
    data = ex.v4.load_checkpoint(ex.SOURCE)
    compare(args.binary, data["q"])
    content = replay(args.binary, data["q"])
    ex.export(check=True)
    path = OUT / "replay.csv"
    if path.exists():
        check(path.read_bytes() == content, "重播結果不同，保留原檔")
    else:
        with path.open("xb") as f:
            f.write(content)
    print(f"通過 25 個姿態、4 個非法姿態、{len(scenarios())} 組情境（含 100 步）。")


if __name__ == "__main__":
    main()
