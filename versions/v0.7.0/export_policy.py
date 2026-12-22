"""EXP017：唯讀轉換第 9,884 步策略，不連線、不訓練。"""
import argparse
import csv
import hashlib
import importlib.util
import io
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "experiments/v0.4.0/EXP011_recovered_policy/checkpoint_9884.json"
DEST = ROOT / "experiments/v0.7.0/EXP017_policy_export/generated"
SHA = "39ce62572b02cd3b4617fcce25f4344da8b05410ed4830c8336a84c407f4afb4"
spec = importlib.util.spec_from_file_location("tinygait_v4", ROOT / "versions/v0.4.0/train.py")
v4 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v4)


def verify(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("來源 SHA-256 不符，停止轉換")


def winners(row, legal):
    best = max(row[i] for i in legal)
    return tuple(i for i in legal if row[i] == best)


def mask(ids):
    return sum(1 << i for i in ids)


def render(path=SOURCE):
    verify(path)
    data = v4.load_checkpoint(path)
    if data["completed"] != 9884 or len(data["states"]) != 25 or len(data["actions"]) != 8:
        raise ValueError("策略版本或尺寸錯誤")
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["姿態編號", "上軸_us", "下軸_us", "合法動作", "最高分動作", "最高分"])
    header = [
        "// TinyGait v0.7.0 EXP017 | EXP011 checkpoint_9884.json | SHA-256 " + SHA,
        "#pragma once", "#include <stdint.h>", "namespace tinygait {",
        "constexpr int kSteps = 9884;",
        "struct Action { uint8_t axis; int16_t delta; };",
        "constexpr Action kActions[8] = {",
        *("    {%d, %d}," % tuple(a) for a in data["actions"]), "};",
        "constexpr double kQ[25][8] = {",
        *("    {" + ", ".join(map(repr, row)) + "}," for row in data["q"]), "};",
        "struct Policy { uint8_t legal; uint8_t greedy; };",
        "constexpr Policy kPolicy[25] = {",
    ]
    for i, row in enumerate(data["q"]):
        pose = v4.decode_state(i)
        legal = v4.legal(pose)
        best = winners(row, legal)
        writer.writerow([i, *pose, " ".join(map(str, legal)), " ".join(map(str, best)), row[best[0]]])
        header.append(f"    {{0x{mask(legal):02x}, 0x{mask(best):02x}}},")
    header.extend(["};", """constexpr bool validAxis(int us) {
    return us >= 1400 && us <= 1800 && us % 100 == 0;
}
constexpr const Policy* lookup(int upper, int lower) {
    return validAxis(upper) && validAxis(lower)
        ? &kPolicy[((upper - 1400) / 100) * 5 + (lower - 1400) / 100]
        : nullptr;
}
} // namespace tinygait
"""])
    verify(path)
    return {"policy.h": "\n".join(header).encode(), "policy.csv": table.getvalue().encode("utf-8-sig")}


def export(check=False, dest=DEST):
    files = render()
    if not check and not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            staging = Path(tmp) / "generated"
            staging.mkdir()
            for name, content in files.items():
                (staging / name).write_bytes(content)
            verify(SOURCE)
            staging.rename(dest)
    for name, content in files.items():
        if not (dest / name).is_file() or (dest / name).read_bytes() != content:
            raise ValueError(f"{name} 缺失或內容不符，未覆寫")
    verify(SOURCE)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="只核對現有產物")
    export(parser.parse_args().check)
    print("EXP017 核對通過，來源及兩份產物一致。")
