"""EXP017 離線驗證。"""
import csv
import io
import json
from pathlib import Path
import tempfile
import unittest

import export_policy as ex


class ExportTests(unittest.TestCase):
    def test_rebuild(self):
        ex.export(check=True)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "generated"
            ex.export(dest=dest)
            for name in ("policy.csv", "policy.h"):
                self.assertEqual((dest/name).read_bytes(), (ex.DEST/name).read_bytes())

    def test_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "generated"
            ex.export(dest=dest)
            (dest/"policy.h").write_bytes(b"modified")
            with self.assertRaises(ValueError):
                ex.export(dest=dest)
            self.assertEqual((dest/"policy.h").read_bytes(), b"modified")

    def test_corrupt_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.json"
            path.write_bytes(ex.SOURCE.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                ex.render(path)

    def test_all_poses(self):
        data = json.loads(ex.SOURCE.read_bytes())
        rows = list(csv.reader(io.StringIO(ex.render()["policy.csv"].decode("utf-8-sig"))))[1:]
        self.assertEqual(len(rows), 25)
        count = 0
        for i, record in enumerate(rows):
            pose = data["states"][i]
            self.assertEqual(list(map(int, record[:3])), [i, *pose])
            valid = [j for j,(axis,d) in enumerate(data["actions"]) if 1400 <= pose[axis]+d <= 1800]
            count += len(valid)
            q = data["q"][i]
            best = max(q[j] for j in valid)
            self.assertEqual(list(map(int, record[3].split())), valid)
            self.assertEqual(list(map(int, record[4].split())), [j for j in valid if q[j] == best])
            self.assertEqual(float(record[5]), best)
        self.assertEqual(count, 140)

    def test_tie_excludes_illegal(self):
        self.assertEqual(ex.winners([99, -1, -2, -1], (1,2,3)), (1,3))
        self.assertEqual(ex.mask((1,3)), 10)

    def test_invalid_pose(self):
        for pose in [(1350,1600),(1600,1850),(1550,1500)]:
            with self.assertRaises(ValueError):
                ex.v4.legal(pose)
