"""模擬靜止測距與異常回覆，不連線。"""
import unittest
from types import SimpleNamespace
from check_exp016 import check


class StaticTest(unittest.TestCase):
    def simulate(self, fault=""):
        self.calls = []
        def exchange(ser, cmd):
            self.calls.append(cmd)
            if cmd == "status":
                stopped = int("reset" not in self.calls or "off" in self.calls)
                enabled = int(fault == "enabled" and not stopped)
                return f"STATUS upper=1600 lower=1600 enabled={enabled} stopped={stopped}"
            if cmd == "distance":
                if self.calls.count(cmd) == 3:
                    if fault == "missing":
                        raise RuntimeError("distance: ERR DISTANCE")
                    if fault == "timeout":
                        raise TimeoutError()
                    if fault == "jump":
                        return "DIST 53.0"
                return "DIST 80.0"
            if cmd == "off" and fault == "off":
                return "ERR"
            return "OK " + cmd.upper()
        return check(SimpleNamespace(exchange=exchange), None, 80, lambda *args: None)

    def test_static(self):
        self.assertTrue(self.simulate())
        self.assertEqual(self.calls, ["status", "reset", "status"] + ["distance"]*50 + ["status", "off", "status"])

    def test_unstable(self):
        for fault in ("missing", "jump"):
            self.assertFalse(self.simulate(fault))
            self.assertEqual(self.calls[-2:], ["off", "status"])

    def test_stop(self):
        for fault in ("enabled", "timeout", "off"):
            with self.assertRaises((RuntimeError, TimeoutError)):
                self.simulate(fault)
            self.assertIn("off", self.calls)
