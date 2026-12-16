"""EXP011：固定使用第 9,884 步重建的策略，沿用 EXP010 的測試流程。"""
from evaluate_exp010 import ROOT, run_trial

MODEL = ROOT/'experiments/v0.4.0/EXP011_recovered_policy/checkpoint_9884.json'
OUT = ROOT/'runs/v0.4.0/EXP011'
SHA = '39ce62572b02cd3b4617fcce25f4344da8b05410ed4830c8336a84c407f4afb4'
Q_SHA = '80a51bbc9a95a693a268f7196dc39c2985e700ac0939e60b542109699e33e4dc'


def main(argv=None):
    return run_trial(argv, 'EXP011', model=MODEL, output=OUT, file_sha=SHA,
                     q_sha=Q_SHA, trained_steps=9884)


if __name__ == '__main__':
    raise SystemExit(main())
