"""使用模擬控制器和暫存目錄，禁止真實 TCP 連線。"""
import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch

import evaluate_exp013 as exp
import evaluate_exp010 as engine
from test_exp010 import FakeV6


class BareFootTest(unittest.TestCase):
    def setUp(self):
        self.assertEqual(exp.OUT, exp.policy.ROOT / "runs/v0.5.0/EXP013")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        for ctx in (patch.object(exp, "OUT", self.out),
                    patch("socket.create_connection", side_effect=AssertionError),
                    patch("time.sleep"), redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            ctx.__enter__()
            self.addCleanup(ctx.__exit__, None, None, None)

    def simulate(self, surface="mat", trial=1, fault="", answer="YES"):
        t = engine.trainer()
        fake = FakeV6(fault)
        before = set(self.out.rglob("summary.json"))
        with patch.object(engine, "trainer", return_value=t), patch.object(t, "TcpSerial", return_value=fake) as tcp, patch("builtins.input", return_value=answer):
            rc = exp.main(["--host", "127.0.0.1", "--tcp-port", "8765",
                           "--surface", surface, "--trial", str(trial)])
        if answer != "YES":
            tcp.assert_not_called()
            self.assertEqual(rc, 2)
            return
        tcp.assert_called_once()
        self.assertEqual(rc, int(bool(fault)))
        path, = set(self.out.rglob("summary.json")) - before
        self.assertEqual(path.parent.parent, self.out / surface)
        r = json.loads(path.read_text(encoding="utf8"))
        self.assertEqual((r["trial"], r["trained_steps"]), (trial, 9884))
        self.assertTrue(r["unchanged"])
        self.assertEqual(r["completed"], not fault)
        self.assertEqual(fake.commands[-1], "off")
        self.assertEqual(r["off_confirmed"], fault != "off")
        if not fault:
            self.assertEqual(fake.commands[:7], ["status","reset","status","distance","home","pose","distance"])
            self.assertTrue(r["greedy"])
            self.assertEqual(r["confirmed_moves"], 100)
            with (path.parent / "evaluation.csv").open() as f:
                self.assertEqual([int(row["action"]) for row in csv.DictReader(f)],
                                 [3] + [4,6,5,7]*24 + [4,6,5])
        return fake.commands

    def test_surfaces_and_retry(self):
        for surface in ("mat", "tile"):
            for trial in range(1, 5):
                self.simulate(surface, trial)
        self.simulate()
        self.assertEqual(len(list(self.out.rglob("summary.json"))), 9)

    def test_cancel(self):
        self.simulate(answer="NO")
        self.assertFalse(list(self.out.iterdir()))

    def test_faults(self):
        for fault in ("initial","reset","invalid","close","lost","interrupt","off"):
            with self.subTest(fault=fault):
                commands = self.simulate("tile", fault=fault)
                if fault in ("initial","reset"):
                    self.assertNotIn("home", commands)

    def test_bad_hash(self):
        with patch.object(exp.policy, "SHA", "invalid"), self.assertRaises(ValueError):
            self.simulate()
        self.assertFalse(list(self.out.iterdir()))

    def test_bad_arguments(self):
        for host, surface, n in [("bad","mat","1"), ("127.0.0.1","wood","1"), ("127.0.0.1","tile","5")]:
            with self.assertRaises(SystemExit):
                exp.main(["--host", host, "--surface", surface, "--trial", n])


if __name__ == "__main__":
    unittest.main()
