"""建立獨立的 EXP019 Arduino 草稿副本。無燒錄或序列埠操作。"""
import csv
import hashlib
import io
import tempfile
from pathlib import Path

import export_policy as ex
from validate_exp018 import MODES

ROOT = ex.ROOT
FIRMWARE = ROOT / "firmware/exp019_verify"
TRACE = ROOT / "experiments/v0.7.0/EXP018_policy_validation/replay.csv"
TRACE_HASH = "1a4f9b4a53ad4bc36dcb1f62d6f787363f3dba094da0b4e482bbae0f0aba3df3"


def vectors(raw):
    if hashlib.sha256(raw).hexdigest() != TRACE_HASH:
        raise ValueError("EXP018 逐筆紀錄已變更，停止產生韌體")
    lines = ["#pragma once", "constexpr Expected poses[] = {"]
    data = ex.v4.load_checkpoint(ex.SOURCE)
    for i, pose in enumerate(ex.v4.STATES):
        legal = ex.v4.legal(pose)
        row = data["q"][i]
        best = max(legal, key=row.__getitem__)
        target = list(pose)
        axis, delta = ex.v4.ACTIONS[best]
        target[axis] += delta
        lines.append("    {%d,%d,%d,%d,%d,%d}," % (*pose, ex.mask(legal), best, *target))
    lines += ["};", "constexpr Event events[] = {"]
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        lines.append("    {'%s',%s,%s,%s,%d,%s,%s,%s,%s}," % (
            r["事件"], r["時間_ms"], r["距離_cm"] or "0", r["資料年齡_ms"],
            MODES.index(r["判斷"]), r["複測次數"], r["Python動作"], r["上軸_us"], r["下軸_us"]))
    return "\n".join(lines + ["};", ""])


def prepare():
    ex.export(check=True)
    fixtures = vectors(TRACE.read_bytes())
    policy = Path(__file__).with_name("offline_policy.h").read_text(encoding="utf8")
    old = '../../experiments/v0.7.0/EXP017_policy_export/generated/policy.h'
    if policy.count(old) != 1:
        raise ValueError("無法定位策略標頭")
    base = ROOT / "runs/v0.7.0/EXP019"
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="build_", dir=base)) / "exp019_verify"
    folder.mkdir()
    for name in ("exp019_verify.ino", "self_test.h"):
        (folder / name).write_bytes((FIRMWARE / name).read_bytes())
    (folder / "policy.h").write_bytes(ex.render()["policy.h"])
    (folder / "offline_policy.h").write_text(policy.replace(old, "policy.h"), encoding="utf8")
    (folder / "vectors.h").write_text(fixtures, encoding="ascii")
    return folder


if __name__ == "__main__":
    print(prepare())
