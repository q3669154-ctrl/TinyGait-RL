"""Offline EXP006 checks. The simulated controller never opens a socket."""
import csv
import io
import json
import sys
import tempfile
import unittest
from collections import deque
from contextlib import ExitStack, nullcontext, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import train


class Controller:
    def __init__(self, fail_at=None, failure=None, wrong_home=False, wrong_move=False, off='OK OFF'):
        self.pose = list(train.HOME)
        self.commands = []
        self.moves = []
        self.fail_at = fail_at
        self.failure = failure
        self.wrong_home = wrong_home
        self.wrong_move = wrong_move
        self.off = off
        self.reply = ''

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def flush(self):
        pass

    def reset_input_buffer(self):
        pass

    def write(self, payload):
        command = payload.decode('ascii').strip()
        self.commands.append(command)
        if command.startswith(('upper ', 'lower ')):
            if len(self.moves) == self.fail_at and self.failure is not None:
                raise self.failure
            joint, target = command.split()
            self.pose[joint == 'lower'] = int(target)
            self.moves.append(tuple(self.pose))
            self.reply = f'OK {joint.upper()}'
        elif command == 'home':
            self.pose = list(train.HOME)
            self.reply = 'OK HOME'
        elif command == 'pose':
            if (self.wrong_home and not self.moves) or (self.wrong_move and self.moves):
                self.reply = 'POSE 1550 1600'
            else:
                self.reply = f'POSE {self.pose[0]} {self.pose[1]}'
        else:
            self.reply = {'status': 'STATUS IDLE', 'reset': 'OK RESET', 'distance': 'DIST 100', 'off': self.off}[command]

    def readline(self):
        return (self.reply + '\n').encode('ascii')


class StateTests(unittest.TestCase):
    def test_all_states_and_actions(self):
        self.assertEqual(train.HOME, train.decode_state(train.encode_state(train.HOME)))
        self.assertEqual(train.ACTIONS, ((0, 100), (0, -100), (1, 100), (1, -100),
                                         (0, 200), (0, -200), (1, 200), (1, -200)))
        self.assertEqual((train.STATE_COUNT, train.ACTION_COUNT), (25, 8))
        reached = {train.HOME}
        pending = deque(reached)
        pairs = 0
        while pending:
            pose = pending.popleft()
            self.assertEqual(train.decode_state(train.encode_state(pose)), pose)
            expected = []
            for index, (axis, delta) in enumerate(train.ACTIONS):
                target = list(pose)
                target[axis] += delta
                if 1400 <= target[axis] <= 1800:
                    expected.append(index)
                    new_pose = tuple(target)
                    self.assertTrue(all(1350 <= p <= 1850 for p in new_pose))
                    if new_pose not in reached:
                        reached.add(new_pose)
                        pending.append(new_pose)
            self.assertEqual(train.legal(pose), tuple(expected))
            pairs += len(expected)
        self.assertEqual(reached, set(train.STATES))
        self.assertEqual(pairs, 140)

    def test_invalid_state_and_action_are_rejected_before_motor_commands(self):
        controller = Controller()
        for pose, action in (((1350, 1600), 0), ((1550, 1600), 0), ((1800, 1600), 0),
                             ((1400, 1600), 5), (train.HOME, -1), (train.HOME, 8)):
            with self.assertRaises(ValueError):
                train.checked_step(controller, pose, action)
        for index in (-1, 25):
            with self.assertRaises(ValueError):
                train.decode_state(index)
        self.assertEqual(controller.commands, [])


class RunTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.run_dir = Path(temporary.name)
        self.checkpoint = self.run_dir / 'checkpoint.json'
        self.training = self.run_dir / 'training.csv'
        self.output = io.StringIO()
        stack = ExitStack()
        self.addCleanup(stack.close)
        for context in (patch.object(train, 'RUN_DIR', self.run_dir),
                        patch.object(train.time, 'sleep'), patch.object(train.socket, 'create_connection'),
                        patch.object(train.random, 'choice', side_effect=lambda choices: choices[0]),
                        redirect_stdout(self.output), redirect_stderr(self.output)):
            stack.enter_context(context)
        train.socket.create_connection.side_effect = AssertionError('Real sockets are forbidden in offline tests')

    def invoke(self, controller, *args):
        argv = ['train.py', '--host', 'offline', '--safe-range-confirmed', *args]
        with patch.object(sys, 'argv', argv), patch.object(train, 'TcpSerial', return_value=controller):
            train.main()

    def read_csv(self, path):
        with path.open(newline='', encoding='utf-8') as stream:
            return list(csv.DictReader(stream))

    def test_connect_only_requests_status(self):
        controller = Controller()
        self.invoke(controller, '--mode', 'connect')
        self.assertEqual(controller.commands, ['status'])
        self.assertFalse(self.checkpoint.exists())

    def test_interrupted_training_resumes_exact_steps_and_test_leaves_checkpoint_alone(self):
        options = ('--mode', 'train', '--episodes', '2', '--steps', '3', '--save-every', '1')
        controller = Controller(fail_at=2, failure=KeyboardInterrupt())
        with self.assertRaises(KeyboardInterrupt):
            self.invoke(controller, *options, '--fresh')
        self.assertEqual(controller.commands[-1], 'off')
        self.assertEqual(train.load_checkpoint(self.checkpoint)['completed'], 2)
        resume = Controller()
        self.invoke(resume, *options, '--resume')
        self.assertEqual(resume.commands[-1], 'off')
        rows = self.read_csv(self.training)
        self.assertEqual([int(row['global_step']) for row in rows], list(range(1, 7)))
        self.assertEqual([(int(r['episode']), int(r['step'])) for r in rows],
                         [(ep, step) for ep in (1, 2) for step in (1, 2, 3)])
        self.assertTrue(all(abs(float(r['epsilon']) - (1.0 - 0.9 * i / 8000)) < 1e-12 for i, r in enumerate(rows)))
        data = train.load_checkpoint(self.checkpoint)
        self.assertEqual(data['completed'], 6)
        self.assertEqual(sum(map(sum, data['visits'])), 6)
        self.assertEqual(sum(map(sum, data['updates'])), 6)
        self.assertFalse(list(self.run_dir.glob('*.tmp')))
        before = self.checkpoint.read_bytes()
        self.invoke(Controller(), '--mode', 'test', '--episodes', '1', '--steps', '100')
        self.assertEqual(self.checkpoint.read_bytes(), before)
        evaluation = self.read_csv(self.run_dir / 'evaluation.csv')
        self.assertEqual(len(evaluation), 100)
        self.assertTrue(all(float(r['epsilon']) == 0 and r['explore'] == '0' for r in evaluation))
        self.assertTrue(any(r['cycle_period'] for r in evaluation))
        for r in evaluation:
            pose = (int(r['upper']), int(r['lower']))
            action = int(r['action'])
            scores = data['q'][train.encode_state(pose)]
            self.assertEqual(scores[action], max(scores[i] for i in train.legal(pose)))

    def test_transport_failure_saves_and_attempts_off(self):
        controller = Controller(fail_at=1, failure=ConnectionError('simulated disconnect'), off='OK LOWER')
        with self.assertRaisesRegex(ConnectionError, 'simulated disconnect'):
            self.invoke(controller, '--mode', 'train', '--fresh')
        self.assertEqual(controller.commands[-1], 'off')
        self.assertIn('OFF not confirmed', self.output.getvalue())
        self.assertEqual(train.load_checkpoint(self.checkpoint)['completed'], 1)

    def test_full_target_and_epsilon_floor(self):
        controller = Controller()
        csv_output = io.StringIO(newline='')
        data = {}
        with patch.object(Path, 'open', return_value=nullcontext(csv_output)), patch.object(
            train, 'save_checkpoint', side_effect=lambda _, checkpoint: data.update(checkpoint)
        ) as saves:
            self.invoke(controller, '--mode', 'train', '--episodes', '100', '--steps', '100',
                        '--decay-steps', '8000', '--tcp-port', '8765', '--fresh')
        csv_output.seek(0)
        rows = list(csv.DictReader(csv_output))
        self.assertEqual(data['completed'], 10000)
        self.assertGreaterEqual(saves.call_count, 1000)
        self.assertEqual(len(rows), 10000)
        self.assertEqual(float(rows[0]['epsilon']), 1.0)
        self.assertGreater(float(rows[7999]['epsilon']), 0.1)
        self.assertTrue(all(float(row['epsilon']) == 0.1 for row in rows[8000:]))
        self.assertEqual((rows[-1]['episode'], rows[-1]['step']), ('100', '100'))
        self.assertEqual(controller.commands[-1], 'off')

    def test_out_of_space_feedback_stops_and_sends_off(self):
        for controller, move_count in ((Controller(wrong_home=True), 0), (Controller(wrong_move=True), 1)):
            with self.subTest(move_count=move_count):
                with self.assertRaisesRegex(ValueError, 'outside the EXP006 state space'):
                    self.invoke(controller, '--mode', 'diagnostic')
                self.assertEqual(controller.commands[-1], 'off')
                self.assertEqual(len(controller.moves), move_count)

    def test_off_must_be_acknowledged_even_on_normal_exit(self):
        with self.assertRaises(SystemExit) as context:
            self.invoke(Controller(off='OK LOWER'), '--mode', 'diagnostic')
        self.assertEqual(context.exception.code, 2)

    def test_rejects_incompatible_checkpoint_and_protected_paths(self):
        self.checkpoint.write_text(json.dumps({'version': '7.6'}), encoding='utf-8')
        controller = Controller()
        with self.assertRaisesRegex(ValueError, 'v0.3.0 checkpoint'):
            self.invoke(controller, '--mode', 'test')
        protected = train.PROJECT_ROOT / 'experiments' / 'training.csv'
        with self.assertRaises(SystemExit):
            self.invoke(controller, '--mode', 'test', '--csv', str(protected))
        self.assertEqual(controller.commands, [])

    def test_resume_refuses_mismatched_csv(self):
        self.invoke(Controller(), '--mode', 'train', '--episodes', '1', '--steps', '1', '--fresh')
        self.training.write_text(','.join(train.CSV_FIELDS) + '\n', encoding='utf-8')
        controller = Controller()
        with self.assertRaisesRegex(ValueError, 'checkpoint has 1'):
            self.invoke(controller, '--mode', 'train', '--episodes', '2', '--steps', '1', '--resume')
        self.assertEqual(controller.commands, [])

    def test_exp007_output_is_test_only_and_preserves_archive(self):
        archive = train.PROJECT_ROOT / 'experiments/v0.3.0/EXP006_action_space_optimization/checkpoint.json'
        before = archive.read_bytes()
        evaluation = self.run_dir / 'EXP007' / 'evaluation.csv'
        with patch.object(train, 'RUN_DIR', self.run_dir / 'EXP006'), patch.object(
            train, 'GREEDY_RUN_DIR', evaluation.parent
        ):
            self.invoke(Controller(), '--mode', 'test', '--episodes', '1', '--steps', '100',
                        '--qtable', str(archive), '--csv', str(evaluation))
            rows = self.read_csv(evaluation)
            self.assertEqual(len(rows), 100)
            self.assertTrue(all(float(row['epsilon']) == 0 for row in rows))
            original_csv = evaluation.read_bytes()
            controller = Controller()
            with self.assertRaises(FileExistsError):
                self.invoke(controller, '--mode', 'test', '--qtable', str(archive), '--csv', str(evaluation))
            with self.assertRaises(SystemExit):
                self.invoke(controller, '--mode', 'train', '--fresh', '--csv', str(evaluation))
            self.assertEqual(controller.commands, [])
            self.assertEqual(evaluation.read_bytes(), original_csv)
        self.assertEqual(archive.read_bytes(), before)

    def test_failed_atomic_replace_preserves_previous_checkpoint(self):
        self.checkpoint.write_bytes(b'previous contents')
        with patch.object(train.os, 'replace', side_effect=OSError('simulated replace failure')):
            with self.assertRaisesRegex(OSError, 'replace failure'):
                train.save_checkpoint(self.checkpoint, {'completed': 1})
        self.assertEqual(self.checkpoint.read_bytes(), b'previous contents')
        self.assertFalse(list(self.run_dir.glob('*.tmp')))


if __name__ == '__main__':
    unittest.main()
