"""用模擬 V6 回覆驗證 EXP010，不建立網路連線。"""
import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
from unittest.mock import patch
import evaluate_exp010 as e

class FakeV6:
    def __init__(self, fault=''):
        self.fault = fault
        self.commands = []
        self.pose = [1600,1600]
        self.count = 0

    def __enter__(self):
        return self

    def __exit__(self,*args):
        pass

    def reset_input_buffer(self):
        pass

    def flush(self):
        pass

    def write(self,data):
        cmd = data.decode().strip()
        self.commands.append(cmd)
        self.reply = 'OK '+cmd.split()[0].upper()
        if cmd=='status':
            self.reply=f'STATUS upper=1600 lower=1600 enabled=0 stopped={int("reset" not in self.commands)}'
        elif cmd=='pose':
            self.reply='POSE %d %d'%tuple(self.pose)
        elif cmd=='distance':
            self.count+=1
            self.reply='DIST 80.000'
            if self.fault=='initial' or (self.count==4 and self.fault=='close'):
                self.reply='DIST 14.90'
            if self.count>=4 and self.fault=='invalid':
                self.reply='ERR DISTANCE'
            if self.count==4 and self.fault=='lost':
                raise ConnectionError('失去連線')
            if self.count==4 and self.fault=='interrupt':
                raise KeyboardInterrupt
        elif cmd=='off' and self.fault=='off':
            self.reply='OK UPPER'
        elif cmd=='reset' and self.fault=='reset':
            self.reply='ERR STOPPED'
        elif ' ' in cmd:
            axis,value=cmd.split()
            self.pose[['upper','lower'].index(axis)] = int(value)

    def readline(self):
        return (self.reply+'\n').encode()

class Evaluation(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out=Path(temp.name)
        for ctx in (patch.object(e,'OUT',self.out),patch('socket.create_connection',side_effect=AssertionError),
                    patch('time.sleep'),patch('builtins.input',return_value='YES'),
                    redirect_stdout(io.StringIO()),redirect_stderr(io.StringIO())):
            ctx.__enter__()
            self.addCleanup(ctx.__exit__,None,None,None)

    def simulate(self,fault='',trial=1):
        before=set(self.out.iterdir())
        t=e.trainer()
        fake=FakeV6(fault)
        with patch.object(e,'trainer',return_value=t),patch.object(t,'TcpSerial',return_value=fake) as tcp:
            rc=e.main(['--host','127.0.0.1','--tcp-port','8765','--trial',str(trial)])
        tcp.assert_called_once()
        self.assertEqual(rc,int(bool(fault)))
        folder,=set(self.out.iterdir())-before
        report=json.loads((folder/'summary.json').read_text(encoding='utf8'))
        self.assertEqual(fake.commands[-1],'off')
        self.assertEqual(report['off_confirmed'],fault!='off')
        self.assertTrue(report['unchanged'])
        self.assertEqual(report['completed'],not fault)
        self.assertTrue((folder/'measurement.csv').exists())
        if fault:
            self.assertTrue(report['events'])
        return folder,report,fake.commands

    def test_five(self):
        for i in range(1,6):
            folder,r,cmds=self.simulate(trial=i)
            self.assertEqual(cmds[:7],['status','reset','status','distance','home','pose','distance'])
            self.assertEqual(r['confirmed_moves'],100)
            self.assertEqual(r['periods'],{'2':96})
            self.assertEqual(r['nonpositive_cycle_windows'],96)
            self.assertEqual(r['sensor_net_cm'],0)
            self.assertEqual(r['reward'],-2)
            with (folder/'evaluation.csv').open() as f:
                rows=list(csv.DictReader(f))
            self.assertTrue(all(x['explore']=='0' and float(x['epsilon'])==0 for x in rows))
            self.assertEqual([int(x['action']) for x in rows],[3]+[4,5]*49+[4])
        self.simulate()
        self.assertEqual(len(list(self.out.iterdir())),6)

    def test_home_guard(self):
        for fault in ('initial','reset'):
            _,r,commands=self.simulate(fault)
            self.assertNotIn('home',commands)
            self.assertEqual(r['confirmed_moves'],0)

    def test_sensor_stop(self):
        for fault in ('invalid','close'):
            _,r,_=self.simulate(fault)
            self.assertEqual((r['confirmed_moves'],r['recorded_steps']),(2,2))
            self.assertEqual(r['valid_steps'],1)

    def test_interruption(self):
        for fault in ('interrupt','lost'):
            _,r,_=self.simulate(fault)
            self.assertEqual((r['confirmed_moves'],r['recorded_steps']),(2,1))
            self.assertTrue(r['unrecorded_attempt']['pose_confirmed'])

    def test_off(self):
        self.simulate('off')

    def test_bad_model(self):
        with patch.object(e,'SHA','bad'),self.assertRaises(ValueError):
            e.main(['--host','127.0.0.1','--trial','1'])
        self.assertFalse(list(self.out.iterdir()))

    def test_cancel(self):
        with patch('builtins.input',return_value='no'):
            self.assertEqual(e.main(['--host','127.0.0.1','--trial','1']),2)
        self.assertFalse(list(self.out.iterdir()))

if __name__=='__main__':
    unittest.main()
