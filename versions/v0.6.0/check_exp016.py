"""EXP016 靜止檢查。僅查詢狀態及距離，禁止啟動馬達。"""
import argparse
import csv
import ipaddress
import math
import time
import uuid
from evaluate_exp014 import engine

OUT = engine.ROOT / "runs/v0.6.0/EXP016"


def check(t, ser, reference, log):
    start = time.monotonic()
    def send(cmd):
        if cmd not in ("status", "reset", "distance", "off"):
            raise ValueError("不允許動作指令")
        try:
            reply = t.exchange(ser, cmd)
        except Exception as exc:
            log(cmd, str(exc), time.monotonic()-start)
            if cmd == "distance" and str(exc) == "distance: ERR DISTANCE":
                return None
            raise
        log(cmd, reply, time.monotonic()-start)
        return reply

    def status(stopped):
        if not send("status").endswith(f" enabled=0 stopped={stopped}"):
            raise RuntimeError("無法確認 PWM 停用或停止狀態不符")

    values = []
    jumps = outside = 0
    previous = None
    try:
        status(1)
        if send("reset") != "OK RESET":
            raise RuntimeError("RESET 失敗")
        status(0)
        for _ in range(50):
            line = send("distance")
            if line is None:
                previous = None
                continue
            key, raw = line.split()
            d = float(raw)
            if key != "DIST" or not math.isfinite(d):
                raise ValueError("測距回覆異常")
            jumps += int(previous is not None and abs(d-previous) > 4)
            outside += int(abs(d-reference) > 3)
            values.append(d)
            previous = d
        status(0)
    finally:
        try:
            if send("off") != "OK OFF":
                raise RuntimeError("OFF 未確認")
            status(1)
        except BaseException:
            print("警告：無法確認停機，請保持馬達斷電。")
            raise
    span = max(values)-min(values) if values else math.inf
    print(f"收到數值 {len(values)}/50，超出參考範圍 {outside} 筆，相鄰跳動 {jumps} 次，極差 {span:.3f} 公分")
    return len(values) == 50 and not outside and not jumps and span <= 1


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", required=True, type=ipaddress.IPv4Address)
    p.add_argument("--reference-cm", required=True, type=float)
    a = p.parse_args()
    if not 75 <= a.reference_cm <= 150:
        p.error("請先把平整目標放在 75～150 公分處")
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"static_{uuid.uuid4().hex}.csv"
    t = engine.trainer()
    print("靜止檢查紀錄", path)
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["command", "response", "elapsed_s", "reference_cm"])
        def log(cmd, reply, sec):
            w.writerow([cmd, reply, round(sec, 4), a.reference_cm])
            f.flush()
        with t.TcpSerial(str(a.host), 8765) as ser:
            passed = check(t, ser, a.reference_cm, log)
    print("本組通過" if passed else "本組未通過，暫停動作測試")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
