"""Offline tests with simulated replies and no network access."""
import csv
import io
import json
import tempfile
import unittest
from collections import deque
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import sensor_diagnostic as diagnostic


class Controller:
    def __init__(self, readings=(), off='OK OFF'):
        self.readings = deque(readings)
        self.off = off
        self.commands = []
        self.stopped = True
        self.enabled = False
        self.pose = list(diagnostic.HOME)
        self.response = ''

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def reset_input_buffer(self):
        pass

    def flush(self):
        pass

    def write(self, payload):
        command = payload.decode().strip()
        self.commands.append(command)
        if self.stopped and command not in ('status', 'reset', 'off'):
            self.response = diagnostic.STOPPED_REPLY
            return
        if command.startswith(('upper ', 'lower ')):
            axis, target = command.split()
            self.pose[axis == 'lower'] = int(target)
            self.enabled = True
            self.response = f'OK {axis.upper()}'
        elif command == 'distance':
            self.response = self.readings.popleft() if self.readings else 'DIST 100'
            if isinstance(self.response, Exception):
                raise self.response
        elif command == 'pose':
            self.response = f'POSE {self.pose[0]} {self.pose[1]}'
        else:
            self.response = {
                'status': f'STATUS upper={self.pose[0]} lower={self.pose[1]} enabled={int(self.enabled)} stopped={int(self.stopped)}',
                'reset': 'OK RESET', 'home': 'OK HOME', 'off': self.off,
            }[command]
            if command == 'reset':
                self.stopped = False
            if command == 'home':
                self.pose = list(diagnostic.HOME)
                self.enabled = True

    def readline(self):
        return (self.response + '\r\n').encode()


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.csv = self.root / 'trial.v1.csv'
        self.log = io.StringIO()

    def run_offline(self, controller, *flags):
        with patch.object(diagnostic, 'RUN_DIR', self.root), patch.object(
            diagnostic, 'TcpSerial', side_effect=AssertionError('Network access forbidden')
            if controller is None else None, return_value=controller
        ), patch.object(diagnostic.time, 'sleep'), redirect_stdout(self.log), redirect_stderr(self.log):
            diagnostic.main(list(flags))

    def read_rows(self, path=None):
        with (path or self.csv).open(encoding='utf-8', newline='') as stream:
            return list(csv.DictReader(stream))

    def test_connect_only_requests_status(self):
        controller = Controller()
        self.run_offline(controller, 'connect', '--host', '192.0.2.1', '--tcp-port', '8765')
        self.assertEqual(controller.commands, ['status'])
        self.assertIn('192.0.2.1:8765', self.log.getvalue())

    def test_invalid_host_never_opens_connection_or_csv(self):
        for host in ('', ' ', '<IP>', '192.0..1', '256.1.2.3', '192.0.02.1',
                     '192.0.2.1:8765', 'https://192.0.2.1', '１９２.168.1.1'):
            with self.subTest(host=host), self.assertRaises(SystemExit):
                self.run_offline(None, 'static', '--host', host, '--csv', str(self.csv))
        self.assertFalse(self.csv.exists())

    def test_stopped_distance_is_distinct_and_does_not_retry_reset(self):
        controller = Controller([diagnostic.STOPPED_REPLY])
        with self.assertRaisesRegex(RuntimeError, '測距停止：stopped'):
            self.run_offline(controller, 'static', '--host', '192.0.2.1',
                             '--samples', '1', '--csv', str(self.csv))
        self.assertEqual(controller.commands, ['status', 'reset', 'status', 'pose', 'distance'])
        row, = self.read_rows()
        self.assertEqual((row['status'], row['raw_reply']), ('stopped', diagnostic.STOPPED_REPLY))

    def test_reset_requires_exact_acknowledgement(self):
        controller = Controller()
        write = controller.write

        def unexpected_ack(payload):
            write(payload)
            if payload == b'reset\n':
                controller.response = 'OK HOME'

        controller.write = unexpected_ack
        with self.assertRaisesRegex(RuntimeError, '非預期 RESET 回覆'):
            self.run_offline(controller, 'static', '--host', '192.0.2.1', '--csv', str(self.csv))
        self.assertEqual(controller.commands, ['status', 'reset'])
        self.assertEqual(self.read_rows()[0]['phase'], 'preflight')

    def test_static_stops_if_reset_enables_pwm(self):
        controller = Controller()
        write = controller.write

        def enable_on_reset(payload):
            write(payload)
            if payload == b'reset\n':
                controller.enabled = True

        controller.write = enable_on_reset
        with self.assertRaisesRegex(RuntimeError, '無法確認 PWM 停用'):
            self.run_offline(controller, 'static', '--host', '192.0.2.1', '--csv', str(self.csv))
        self.assertEqual(controller.commands, ['status', 'reset', 'status'])

    def test_zero_samples_keeps_raw_csv_and_marks_analysis_unsuccessful(self):
        controller = Controller(['DIST nan', 'ERR DISTANCE'])
        with self.assertRaisesRegex(RuntimeError, '有效測距為 0'):
            self.run_offline(controller, 'static', '--host', '192.0.2.1',
                             '--samples', '2', '--csv', str(self.csv))
        original = self.csv.read_bytes()
        with self.assertRaises(FileExistsError):
            self.run_offline(None, 'static', '--host', '192.0.2.1', '--csv', str(self.csv))
        with self.assertRaisesRegex(RuntimeError, '有效測距為 0'):
            self.run_offline(None, 'analyze', '--input', str(self.csv))
        summary = json.loads(next(self.root.glob('*_analysis_*.json')).read_text(encoding='utf-8'))
        self.assertEqual(summary['data_status'], 'no_valid_samples')
        self.assertEqual(summary['valid_count'], 0)
        self.assertEqual(self.csv.read_bytes(), original)

    def test_static_default_200_and_retains_invalid_readings(self):
        controller = Controller(['DIST 99', 'DIST nan', 'ERR DISTANCE', 'DIST 260', 'DIST 101'])
        self.run_offline(controller, 'static', '--host', '192.0.2.1', '--interval', '0',
                         '--conditions', '固定桌面', '--reference-cm', '100', '--trial', 'S1', '--csv', str(self.csv))
        rows = self.read_rows()
        self.assertEqual(controller.commands, ['status', 'reset', 'status', 'pose'] + ['distance'] * 200 + ['status'])
        self.assertFalse(controller.enabled)
        self.assertEqual(len(rows), 200)
        self.assertEqual([r['raw_reply'] for r in rows[:5]],
                         ['DIST 99', 'DIST nan', 'ERR DISTANCE', 'DIST 260', 'DIST 101'])
        self.assertEqual(rows[3]['distance_cm'], '260.0')
        self.assertEqual(rows[0]['trial'], 'S1')
        self.assertEqual(rows[0]['conditions'], '固定桌面')
        summary, _, _ = diagnostic.analyze(rows)
        self.assertEqual(summary['valid_count'], 197)
        self.assertEqual(summary['adjacent_valid_pairs'], 195)

    def test_manual_pose_uses_only_legal_movement_and_samples_target(self):
        controller = Controller()
        self.run_offline(controller, 'pose', '--host', '192.0.2.1', '--upper', '1500', '--lower', '1800',
                         '--safe-range-confirmed', '--samples', '2', '--csv', str(self.csv))
        self.assertEqual(controller.commands[:4], ['reset', 'pose', 'distance', 'home'])
        self.assertIn('upper 1500', controller.commands)
        self.assertIn('lower 1800', controller.commands)
        self.assertEqual(controller.commands[-1], 'off')
        samples = [r for r in self.read_rows() if r['phase'] == 'sample']
        self.assertEqual([(r['upper'], r['lower']) for r in samples], [('1500', '1800')] * 2)

    def test_cycle_offline_reward_report_and_raw_input_unchanged(self):
        controller = Controller(['DIST 100', 'DIST 100', 'DIST 100', 'DIST 99.75', 'DIST 100'])
        self.run_offline(controller, 'cycle', '--host', '192.0.2.1', '--safe-range-confirmed',
                         '--actions', '2', '3', '--cycles', '1', '--interval', '0', '--csv', str(self.csv))
        self.assertEqual(controller.commands[:4], ['reset', 'pose', 'distance', 'home'])
        original = self.csv.read_bytes()
        self.run_offline(None, 'analyze', '--input', str(self.csv))
        self.assertEqual(self.csv.read_bytes(), original)
        summary = json.loads(next(self.root.glob('*_analysis_*.json')).read_text(encoding='utf-8'))
        self.assertEqual(summary['scored_actions'], 2)
        comparison = next(self.root.glob('*_analysis_*.csv'))
        rows = [r for r in self.read_rows(comparison) if r['phase'] == 'after_action']
        self.assertEqual(float(rows[0]['raw_delta_cm']), 0.25)
        self.assertEqual(float(rows[0]['reward_original']), -0.02)
        self.assertAlmostEqual(float(rows[0]['reward_db_0.2']), 0.23)
        self.assertEqual(float(rows[0]['reward_db_0.3']), -0.02)
        self.assertEqual(controller.commands[-1], 'off')

    def test_invalid_cycle_rejected_before_connection(self):
        for actions in (('2',), ('6', '2', '3', '7')):
            with self.assertRaises(SystemExit):
                self.run_offline(None, 'cycle', '--host', '192.0.2.1', '--safe-range-confirmed', '--actions', *actions)
        self.assertFalse(list(self.root.iterdir()))

    def test_moving_invalid_reading_stops_and_warns_if_off_unconfirmed(self):
        controller = Controller(['DIST 100', 'DIST 100', 'DIST 100', 'DIST nan'], off='OK LOWER')
        with self.assertRaisesRegex(RuntimeError, 'invalid_distance'):
            self.run_offline(controller, 'cycle', '--host', '192.0.2.1', '--safe-range-confirmed',
                             '--csv', str(self.csv))
        self.assertEqual(controller.commands[-1], 'off')
        self.assertNotIn('lower 1600', controller.commands)
        self.assertEqual([row['status'] for row in self.read_rows()][-2:],
                         ['invalid_distance', 'off_unconfirmed'])
        self.assertIn('OFF 未確認', self.log.getvalue())

    def test_connection_failure_is_separate_from_invalid_distance(self):
        controller = Controller([ConnectionError('offline test')])
        with self.assertRaises(ConnectionError):
            self.run_offline(controller, 'static', '--host', '192.0.2.1', '--csv', str(self.csv))
        self.assertEqual(self.read_rows()[0]['status'], 'communication_error')
        self.assertNotIn('home', controller.commands)

    def test_statistics_and_gap_handling(self):
        rows = [dict(distance_cm=x, status=status, trial='1', phase='sample', reference_cm='100')
                for x, status in [('98', 'ok'), ('100', 'ok'), ('', 'communication_error'),
                                  ('101', 'ok'), ('105', 'ok')]]
        summary, enriched, _ = diagnostic.analyze(rows)
        self.assertEqual(len(enriched), 5)
        self.assertEqual(summary['mean_cm'], 101)
        self.assertEqual(summary['median_cm'], 100.5)
        self.assertEqual(summary['mad_cm'], 1.5)
        self.assertAlmostEqual(summary['stddev_sample_cm'], 2.9439202888)
        self.assertEqual(summary['adjacent_valid_pairs'], 2)
        self.assertAlmostEqual(summary['adjacent_abs_delta_p95_cm'], 3.9)
        self.assertAlmostEqual(summary['adjacent_abs_delta_p99_cm'], 3.98)


if __name__ == '__main__':
    unittest.main()
