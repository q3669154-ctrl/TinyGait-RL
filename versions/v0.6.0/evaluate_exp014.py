"""EXP014：在原版純策略流程外計時，馬達關閉後才輸出計時資料。"""
import csv
import json
import statistics
import sys
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v0.4.0"))
import evaluate_exp010 as engine
import evaluate_exp011 as policy

OUT = engine.ROOT / "runs/v0.6.0/EXP014"
METRICS = ("move_ms", "pose_ms", "wait_ms", "distance_ms", "step_ms")


def instrument(t, rows):
    step, distance, exchange = t.checked_step, t.distance, t.exchange
    active = None
    clock = time.perf_counter

    def timed_exchange(ser, cmd, timeout=8.0):
        if active is None or cmd.split()[0] not in ("upper", "lower", "pose"):
            return exchange(ser, cmd, timeout)
        key = "pose_ms" if cmd == "pose" else "move_ms"
        start = clock()
        try:
            return exchange(ser, cmd, timeout)
        finally:
            active[key] = (clock() - start) * 1000

    def timed_step(ser, pose, action):
        nonlocal active
        active = dict(step=len(rows)+1, action=action, status="interrupted")
        rows.append(active)
        start = clock()
        result = step(ser, pose, action)
        active["step_ms"] = (clock() - start) * 1000
        return result

    class Timer:
        def sleep(self, seconds):
            start = clock()
            time.sleep(seconds)
            if active is not None and seconds == t.MOVE_DELAY_S:
                active["wait_ms"] = (clock() - start) * 1000

        def __getattr__(self, name):
            return getattr(time, name)

    def timed_distance(*args, **kwargs):
        nonlocal active
        if active is None:
            return distance(*args, **kwargs)
        start = clock()
        try:
            result = distance(*args, **kwargs)
            active["status"] = result[1]
            return result
        finally:
            active["distance_ms"] = (clock() - start) * 1000
            active["step_ms"] += active["distance_ms"]
            active = None

    t.time = Timer()
    t.checked_step, t.distance, t.exchange = timed_step, timed_distance, timed_exchange
    return t


def save(folder, rows):
    report = json.loads((folder / "summary.json").read_text(encoding="utf8"))
    with (folder / "timing.csv").open("x", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=("step", "action", "status", *METRICS))
        writer.writeheader()
        writer.writerows(rows)
    valid = [r for r in rows if r["status"] in ("ok", "recovered")]
    stats = {"completed": report["completed"], "timed_steps": len(valid)}
    if valid:
        for name in METRICS:
            values = sorted(r[name] for r in valid)
            stats[name] = dict(mean=statistics.mean(values), median=statistics.median(values),
                               p95=values[(95*len(values)-1)//100], maximum=max(values))
    with (folder / "timing.json").open("x", encoding="utf8") as f:
        json.dump(stats, f, indent=2)


def main(argv=None):
    rows = []
    original = engine.trainer
    modules = []

    def factory():
        t = instrument(original(), rows)
        modules.append(t)
        return t

    with patch.object(engine, "trainer", factory):
        rc = engine.run_trial(argv, "EXP014 瑜珈墊、無砂紙、原速計時",
                              model=policy.MODEL, output=OUT, file_sha=policy.SHA,
                              q_sha=policy.Q_SHA, trained_steps=9884)
    if modules:
        save(modules[0].RUN_DIR, rows)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
