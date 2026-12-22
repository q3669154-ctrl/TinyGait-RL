"""EXP015：比較固定策略的速度組合，一次只跑一輪。"""
import argparse
import json
from unittest.mock import patch
from evaluate_exp014 import engine, policy, instrument, save

OUT = engine.ROOT / "runs/v0.6.0/EXP015"
# 分段等待、動作後等待、電腦端等待，單位均為毫秒。
PROFILES = {"stage1": (25, 350, 100), "stage2": (15, 250, 50)}


def main(argv=None):
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--profile", choices=PROFILES, default="stage2")
    options, rest = parser.parse_known_args(argv)
    profile = options.profile
    segment, settle, wait = PROFILES[profile]
    if "--help" in rest or "-h" in rest:
        print("速度選項 --profile {stage1,stage2}，stage1 為 25 ms，stage2 為 15 ms（預設）")
    original = engine.trainer
    rows = []
    modules = []

    def factory():
        t = original()
        if t.MOVE_DELAY_S != 0.2:
            raise ValueError("原速設定與 EXP014 不符，停止測試")
        t.MOVE_DELAY_S = wait / 1000
        exchange = t.exchange

        def select_speed(ser, cmd, timeout=8.0):
            # EXP010 已在同一連線檢查 STATUS。設定回覆不符就不送 RESET 或 HOME。
            if cmd == "reset":
                reply = exchange(ser, "speed2" if profile == "stage2" else "speed1", timeout)
                if reply != f"OK EXP015 25 {segment} {settle}":
                    raise RuntimeError("韌體速度設定不符，停止測試")
            return exchange(ser, cmd, timeout)

        t.exchange = select_speed
        modules.append(instrument(t, rows))
        return t

    with patch.object(engine, "trainer", factory):
        rc = engine.run_trial(rest, f"EXP015 {profile} 無砂紙瑜珈墊，分段／穩定／電腦等待 {segment}/{settle}/{wait} ms",
                              model=policy.MODEL, output=OUT, file_sha=policy.SHA,
                              q_sha=policy.Q_SHA, trained_steps=9884)
    if modules:
        folder = modules[0].RUN_DIR
        save(folder, rows)
        with (folder / "settings.json").open("x", encoding="utf8") as f:
            json.dump(dict(experiment="EXP015", baseline="EXP014",
                           timing_revision=1, profile=profile, wait_ms=wait, baseline_wait_ms=200,
                           segment_ms=segment, settle_ms=settle, step_us=25), f, indent=2)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
