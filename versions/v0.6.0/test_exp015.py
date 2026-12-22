"""以模擬 ESP32 對照兩版指令和等待，不連實機。"""
import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch
import evaluate_exp014 as base
import evaluate_exp015 as exp
from test_exp010 import FakeV6


class SpeedV6(FakeV6):
    def write(self, data):
        cmd = data.decode().strip()
        if cmd in ("speed2", "speed1"):
            self.commands.append(cmd)
            self.reply = {"speed2": "OK EXP015 25 15 250", "speed1": "OK EXP015 25 25 350"}[cmd]
            if self.fault == "old":
                self.reply = "ERR UNKNOWN"
            if self.fault == "wrong":
                self.reply = "OK EXP015 V2 25 15 250"
            return
        super().write(data)


class SpeedTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def simulate(self, module, fault="", answer="YES", profile=None):
        t = module.engine.trainer()
        fake = SpeedV6(fault)
        out = self.root / module.OUT.name
        previous = set(out.glob("*"))
        with (patch.object(module, "OUT", out), patch.object(module.engine, "trainer", return_value=t),
              patch.object(t, "TcpSerial", return_value=fake) as tcp, patch("builtins.input", return_value=answer),
              patch("socket.create_connection", side_effect=AssertionError), patch("time.sleep") as sleep,
              redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            args = ["--host", "127.0.0.1", "--trial", "1"]
            if profile is not None:
                args.extend(["--profile", profile])
            rc = module.main(args)
        if answer != "YES":
            tcp.assert_not_called()
            self.assertEqual(rc, 2)
            self.assertFalse(out.exists())
            return
        folder, = set(out.glob("*")) - previous
        report = json.loads((folder/"summary.json").read_text(encoding="utf8"))
        self.assertTrue(report["unchanged"])
        self.assertEqual(report["off_confirmed"], fault != "off")
        self.assertEqual(fake.commands[-1], "off")
        self.assertEqual(rc, int(bool(fault)))
        self.assertEqual(report["completed"], not fault)
        if module is exp:
            cfg = json.loads((folder/"settings.json").read_text())
            profile = profile or "stage2"
            self.assertEqual(cfg["timing_revision"], 1)
            self.assertEqual(cfg["profile"], profile)
            self.assertEqual(cfg["wait_ms"], exp.PROFILES[profile][2])
        if not fault:
            self.assertTrue(report["greedy"])
            with (folder/"timing.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual(len(rows), 100)
            self.assertTrue(all(r["wait_ms"] for r in rows))
        return fake.commands, [c.args[0] for c in sleep.call_args_list]

    def test_default_and_switch(self):
        default, _ = self.simulate(exp)
        first, _ = self.simulate(exp, profile="stage1")
        second, _ = self.simulate(exp, profile="stage2")
        self.assertEqual(default, second)
        self.assertEqual(first[1], "speed1")
        self.assertEqual(second[1], "speed2")
        self.assertEqual(exp.engine.trainer().MOVE_DELAY_S, .2)

    def test_retired_profiles(self):
        for name in ("stage3", "pilot"):
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                exp.main(["--profile", name])

    def test_profiles(self):
        original, _ = self.simulate(base)
        for profile, cmd, delay in [("stage1","speed1",.1), ("stage2","speed2",.05)]:
            moves, waits = self.simulate(exp, profile=profile)
            self.assertEqual(moves, ["status", cmd] + original[1:])
            self.assertEqual(waits.count(delay), 100)

    def test_wrong_firmware(self):
        for fault in ("old", "wrong"):
            moves, _ = self.simulate(exp, fault, profile="stage2")
            self.assertEqual(moves, ["status", "speed2", "off"])

    def test_retry_separate(self):
        self.simulate(exp)
        self.simulate(exp)
        self.assertEqual(len(list(self.root.glob("EXP015/*/timing.json"))), 2)

    def test_cancel(self):
        self.simulate(exp, answer="NO")

    def test_stop(self):
        for fault in ("initial","close","reset","invalid","lost","interrupt","off"):
            with self.subTest(fault=fault):
                self.simulate(exp, fault, profile="stage2")


if __name__ == "__main__":
    unittest.main()
