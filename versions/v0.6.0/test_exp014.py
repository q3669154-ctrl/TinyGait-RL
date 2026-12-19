"""模擬 ESP32，不使用實機。"""
import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch
import evaluate_exp014 as exp
from test_exp010 import FakeV6


class TimingTest(unittest.TestCase):
    def run_fake(self, fault="", answer="YES"):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        out = Path(tmp.name)
        t = exp.engine.trainer()
        fake = FakeV6(fault)
        with (patch.object(exp, "OUT", out), patch.object(exp.engine, "trainer", return_value=t),
              patch.object(t, "TcpSerial", return_value=fake), patch("builtins.input", return_value=answer),
              patch("socket.create_connection", side_effect=AssertionError), patch("time.sleep") as sleep,
              redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO())):
            rc = exp.main(["--host", "127.0.0.1", "--trial", "1"])
        if answer != "YES":
            self.assertEqual((rc, fake.commands, list(out.iterdir())), (2, [], []))
            return
        self.assertEqual(rc, int(bool(fault)))
        self.assertEqual(fake.commands[-1], "off")
        folder, = out.iterdir()
        report = json.loads((folder/"summary.json").read_text(encoding="utf8"))
        self.assertTrue(report["unchanged"])
        self.assertEqual(report["off_confirmed"], fault != "off")
        stats = json.loads((folder/"timing.json").read_text())
        self.assertEqual(stats["completed"], not fault)
        if not fault:
            self.assertEqual(sum(c.args == (0.2,) for c in sleep.call_args_list), 100)
            self.assertEqual(stats["timed_steps"], 100)
            with (folder/"timing.csv").open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual([int(r["action"]) for r in rows], [3]+[4,6,5,7]*24+[4,6,5])
            for r in rows:
                self.assertGreaterEqual(float(r["step_ms"]), sum(float(r[k]) for k in exp.METRICS[:-1]))

    def test_known_delays(self):
        clock = [0.0]

        def advance(seconds):
            clock[0] += seconds

        t = exp.engine.trainer()
        fake = FakeV6()
        write = fake.write

        def delayed(data):
            advance({"pose": .06, "distance": .45}.get(data.decode().strip(), .12))
            write(data)

        rows = []
        with (patch.object(fake, "write", delayed), patch("time.sleep", advance),
              patch("time.perf_counter", lambda: clock[0]), redirect_stdout(io.StringIO())):
            exp.instrument(t, rows)
            t.checked_step(fake, (1600,1600), 3)
            t.distance(fake, 80)
        self.assertEqual([round(rows[0][k]) for k in exp.METRICS], [120,60,200,450,830])

    def test_baseline(self):
        self.run_fake()

    def test_cancel(self):
        self.run_fake(answer="NO")

    def test_stop(self):
        for fault in ("initial","invalid","interrupt","off","lost","close"):
            with self.subTest(fault=fault):
                self.run_fake(fault)


if __name__ == "__main__":
    unittest.main()
