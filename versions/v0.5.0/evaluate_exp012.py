"""EXP012 地面泛化測試。每次只執行一輪，沿用 EXP011 的安全與存檔檢查。"""
import argparse
import ipaddress
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "v0.4.0"))
import evaluate_exp011 as policy

OUT = policy.ROOT / "runs/v0.5.0/EXP012"
SURFACES = {"mat": "原本的墊子", "tile": "磁磚"}
ORDER = ("mat", "tile", "tile", "mat", "tile", "mat", "mat", "tile")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--host", type=ipaddress.IPv4Address, required=True)
    parser.add_argument("--tcp-port", type=int, default=8765)
    parser.add_argument("--surface", choices=SURFACES, required=True)
    parser.add_argument("--trial", type=int, choices=range(1, 5), required=True,
                        help="這種地面的第幾輪")
    a = parser.parse_args(argv)
    positions = [i for i, s in enumerate(ORDER, 1) if s == a.surface]
    position = positions[a.trial - 1]
    print(f"EXP012 順序 {position}/{len(ORDER)}，{SURFACES[a.surface]}，固定第 9,884 步策略。")
    print("請核對地面和試次，量尺放在輪子與手臂路徑外。確認 OK OFF 後再量終點。")
    return policy.run_trial(
        ["--host", str(a.host), "--tcp-port", str(a.tcp_port), "--trial", str(a.trial)],
        f"EXP012 {a.surface}", model=policy.MODEL, output=OUT / a.surface,
        file_sha=policy.SHA, q_sha=policy.Q_SHA, trained_steps=9884,
    )


if __name__ == "__main__":
    raise SystemExit(main())
