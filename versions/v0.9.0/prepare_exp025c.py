"""沿用 EXP019 的策略核對與自測向量，建立 208 秒上限的測試草稿。"""
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "versions/v0.7.0"))
from prepare_exp019 import prepare

if __name__ == "__main__":
    base = prepare()
    folder = root / "runs/v0.9.0/EXP025C"
    folder.mkdir(exist_ok=True, parents=True)
    sketch = Path(tempfile.mkdtemp(dir=folder)) / "exp025c_pet"
    sketch.mkdir()
    for path in [*base.glob("*.h"), root / "firmware/exp021_sleep/sleep_control.h",
                 root / "firmware/exp022_pet/reset_taps.h", root / "versions/v0.9.0/pet_behavior.h",
                 root / "firmware/exp025c_pet/exp025c_pet.ino"]:
        (sketch / path.name).write_bytes(path.read_bytes())
    print(sketch)
