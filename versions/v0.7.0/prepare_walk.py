"""產生 EXP019-B 獨立草稿，保留驗證版。"""
from prepare_exp019 import ROOT, prepare


def build(adafruit=False, steps=8, mode="indoor"):
    if mode != "indoor":
        raise ValueError("戶外模式尚未驗證獨立防撞與急停，禁止產生韌體")
    if steps not in (0, 8, 100):
        raise ValueError("只支援 0、8 或 100 步")
    base = prepare()
    out = base.parent / "exp019_walk"
    out.mkdir()
    for name in ("self_test.h", "offline_policy.h", "policy.h", "vectors.h"):
        (out/name).write_bytes((base/name).read_bytes())
    name = "exp019_walk.ino"
    source = (ROOT/"firmware"/"exp019_walk"/name).read_bytes()
    prefix = b"#define EXP019_ADAFRUIT 1\n" if adafruit else b""
    prefix += f"#define EXP019_STEPS {steps}\n".encode("ascii")
    (out/name).write_bytes(prefix + source)
    return out


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--adafruit", action="store_true", help="使用 Adafruit 對照版本")
    parser.add_argument("--steps", type=int, choices=(0, 8, 100), default=8, help="0 不限步數，保留 208 秒總逾時")
    parser.add_argument("--mode", choices=("indoor", "outdoor"), default="indoor",
                        help="預設室內，戶外暫時鎖定")
    args = parser.parse_args()
    try:
        print(build(**vars(args)))
    except ValueError as exc:
        parser.error(str(exc))
