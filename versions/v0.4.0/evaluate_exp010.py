"""EXP010：單次執行既有 test 模式。無連續批次，不寫回策略。"""
import argparse
import csv
import hashlib
import importlib.util
import ipaddress
import json
import re
import sys
import uuid
from collections import Counter
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT/'experiments/v0.4.0/EXP009_reward_optimization/MG996R/checkpoint.json'
OUT = ROOT/'runs/v0.4.0/EXP010'
SHA = '58d8cb7616d58d9dba590cc67656087d39c6944b4e1a644e20d5a322ae17d677'
Q_SHA = '1b7c8f04f43757c5a30fac516d12a3dc23596e2a9518e854a1e1e51368f415c5'

def trainer():
    spec = importlib.util.spec_from_file_location('exp010_train', Path(__file__).with_name('train.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def qhash(q):
    return hashlib.sha256(json.dumps(q, separators=(',', ':'), allow_nan=False).encode()).hexdigest()

def hashes(path):
    raw = path.read_bytes()
    return {'checkpoint': hashlib.sha256(raw).hexdigest(), 'q': qhash(json.loads(raw)['q'])}

def now():
    return datetime.now().astimezone().isoformat(timespec='milliseconds')

class Log:
    def __init__(self, stream):
        self.console, self.stream = sys.stdout, stream

    def write(self, text):
        self.console.write(text)
        self.stream.write(text)
        self.stream.flush()
        return len(text)

    def flush(self):
        self.console.flush()
        self.stream.flush()

def summarize(path):
    with path.open(encoding='utf8', newline='') as f:
        rows = list(csv.DictReader(f))
    valid = [r for r in rows if r['status']=='ok']
    cycles = [r for r in rows if r['cycle_period']]
    measured = [r for r in cycles if r['cycle_valid']=='1']
    return dict(recorded_steps=len(rows), valid_steps=len(valid),
                reward=round(sum(float(r['reward']) for r in valid),6) if valid else None,
                sensor_net_cm=round(sum(float(r['before_cm'])-float(r['after_cm']) for r in valid),6) if valid else None,
                actions=Counter(r['action'] for r in rows),
                status_counts=Counter(r['status'] for r in rows),
                periods=Counter(r['cycle_period'] for r in cycles),
                invalid_cycle_windows=len(cycles)-len(measured),
                nonpositive_cycle_windows=sum(float(r['cycle_net_cm'])<=0 for r in measured),
                greedy=all(float(r['epsilon'])==0 and r['explore']=='0' for r in rows))

def evaluate(args, t, *, model, output, file_sha, q_sha, trained_steps):
    original = hashes(model)
    if original != dict(checkpoint=file_sha, q=q_sha):
        raise ValueError('封存檔或 Q 值指紋不符，禁止連線')
    data = t.load_checkpoint(model)
    if data['completed']!=trained_steps or qhash(data['q'])!=q_sha:
        raise ValueError('策略來源不符')
    folder = output/f'trial_{args.trial:02d}_{uuid.uuid4().hex}'
    folder.mkdir(parents=True, exist_ok=False)
    path = folder/'evaluation.csv'
    print('本次輸出', folder)
    report = dict(trained_steps=trained_steps, trial=args.trial, started=now(), before=original, off_confirmed=False,
                  confirmed_moves=0, events=[], completed=False, recorded_steps=0)
    pending = None
    original_exchange = t.exchange
    original_step = t.checked_step
    original_distance = t.distance

    def event(message):
        report['events'].append(dict(time=now(), confirmed_moves=report['confirmed_moves'], detail=message))

    def distance(*args, **kwargs):
        value, status = original_distance(*args, **kwargs)
        if status != 'ok':
            event(f'測距 {status}，讀值 {value}')
        return value, status

    def exchange(ser, cmd, timeout=8.0):
        if cmd=='reset':
            line = original_exchange(ser,'status')
            m = re.fullmatch(r'STATUS upper=(\d+) lower=(\d+) enabled=0 stopped=1',line)
            if not m or not all(t.LOW<=int(x)<=t.HIGH for x in m.groups()):
                raise RuntimeError('起始姿態或 PWM 狀態異常')
        if cmd=='home':
            value, status = distance(ser)
            if status!='ok' or value is None or value<15:
                raise RuntimeError('HOME 前測距不穩定或距離不足')
        line = original_exchange(ser,cmd,timeout)
        if cmd=='off':
            report['off_confirmed'] = line=='OK OFF'
        if cmd in ('reset','home') and line!='OK '+cmd.upper():
            raise RuntimeError('初始化回覆異常 '+line)
        if cmd=='reset':
            status = original_exchange(ser,'status')
            if status!=f'STATUS upper={m[1]} lower={m[2]} enabled=0 stopped=0':
                raise RuntimeError('RESET 後狀態不符')
        return line

    def checked_step(ser, pose, action):
        nonlocal pending
        pending = dict(start=pose,action=action,pose_confirmed=False)
        dest = original_step(ser,pose,action)
        report['confirmed_moves']+=1
        pending.update(end=dest,pose_confirmed=True)
        return dest

    def read_model(path):
        if path.resolve()!=model.resolve() or hashes(path)!=original:
            raise ValueError('啟動前模型已變動')
        return data

    def no_save(*args, **kwargs):
        raise RuntimeError('純策略禁止寫入 checkpoint')

    t.RUN_DIR, t.exchange, t.checked_step = folder, exchange, checked_step
    t.distance = distance
    t.load_checkpoint, t.save_checkpoint = read_model, no_save
    cli = ['train.py','--mode','test','--host',str(args.host),'--tcp-port',str(args.tcp_port),
           '--episodes','1','--steps','100','--safe-range-confirmed','--qtable',str(model),'--csv',str(path)]
    with (folder/'measurement.csv').open('x',encoding='utf-8-sig',newline='') as f:
        csv.writer(f).writerows([['試次','起點_cm','終點_cm','人工有號位移_cm','是否人工移動','停止原因與備註'],
                                 [args.trial,'','','','','']])
    error = None
    try:
        with (folder/'protocol.log').open('x',encoding='utf8') as log, redirect_stdout(Log(log)), patch.object(sys,'argv',cli):
            t.main()
    except (Exception, SystemExit, KeyboardInterrupt) as exc:
        error = type(exc).__name__+' '+str(exc)
        event(error)
    finally:
        report['ended']=now()
        report['memory_q_after']=qhash(data['q'])
        try:
            report['after']=hashes(model)
        except (ValueError,OSError,KeyError) as exc:
            event(str(exc))
        report['unchanged']=report.get('after')==original and report['memory_q_after']==q_sha
        if path.exists():
            report.update(summarize(path))
        if pending and (not pending['pose_confirmed'] or report['confirmed_moves']!=report['recorded_steps']):
            report['unrecorded_attempt']=pending
        if not report['off_confirmed']:
            event('OFF 未確認')
            print('OFF 未確認，請在現場確認馬達電源已切斷。',file=sys.stderr)
        report['completed'] = (error is None and report['unchanged'] and report['off_confirmed']
                               and report['recorded_steps']==report['confirmed_moves']==100
                               and report['greedy'] and report['valid_steps']>0)
        with (folder/'summary.json').open('x',encoding='utf8') as f:
            json.dump(report,f,ensure_ascii=False,indent=2)
        print('已確認動作',report['confirmed_moves'],'策略雜湊一致',report['unchanged'],'完成',report['completed'])
        if error:
            print('試次中止',error,file=sys.stderr)
    return 0 if report['completed'] else 1

def run_trial(argv, name, **config):
    p = argparse.ArgumentParser(description=f'{name} 每次只執行一輪 100 步純策略測試')
    p.add_argument('--host',type=ipaddress.IPv4Address,required=True)
    p.add_argument('--tcp-port',type=int,default=8765)
    p.add_argument('--trial',required=True,type=int,choices=range(1,6))
    a = p.parse_args(argv)
    if not 1<=a.tcp_port<=65535:
        p.error('連接埠無效')
    print(f'{name} 試次 {a.trial}，目標 {a.host}:{a.tcp_port}。HOME 1600 1600，動作可到 1800 μs。')
    print('請確認在場、雙軸 25 個姿態及移動路徑安全、供電穩定、起點已標記，場地足夠且可立即斷電。')
    print('接近場地邊緣立即按 Ctrl+C。不要在執行中移動車體。')
    if input('全部確認後輸入 YES，其他輸入取消：').strip()!='YES':
        return 2
    return evaluate(a,trainer(), **config)

def main(argv=None):
    return run_trial(argv, "EXP010", model=MODEL, output=OUT, file_sha=SHA, q_sha=Q_SHA, trained_steps=10000)

if __name__=='__main__':
    raise SystemExit(main())
