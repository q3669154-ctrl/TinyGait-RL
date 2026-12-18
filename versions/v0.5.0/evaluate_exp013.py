"""EXP013｜拆下腳掌砂紙後的單輪測試，最多 100 步。"""
import argparse
import ipaddress

from evaluate_exp012 import SURFACES, policy

OUT = policy.ROOT / "runs/v0.5.0/EXP013"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--host", type=ipaddress.IPv4Address, required=True)
    parser.add_argument("--tcp-port", type=int, default=8765)
    parser.add_argument("--surface", choices=SURFACES, required=True)
    parser.add_argument("--trial", type=int, choices=range(1, 5), required=True)
    args = parser.parse_args(argv)
    label = ("A" if args.surface == "mat" else "B") + str(args.trial)
    print(f"EXP013 {label}｜{SURFACES[args.surface]}｜無砂紙｜第 9,884 步策略")
    print("請確認圓形腳掌已取下砂紙、無殘膠、無其他墊片，接地與回程無干涉。")
    print("固定點對準 0 cm，量尺避開輪子。確認 OK OFF 後再量終點。")
    return policy.run_trial(
        ["--host", str(args.host), "--tcp-port", str(args.tcp_port),
         "--trial", str(args.trial)],
        f"EXP013 {label} 無砂紙", model=policy.MODEL, output=OUT / args.surface,
        file_sha=policy.SHA, q_sha=policy.Q_SHA, trained_steps=9884,
    )


if __name__ == "__main__":
    raise SystemExit(main())
