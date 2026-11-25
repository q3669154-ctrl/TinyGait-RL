"""V7.6 extended exploration and visit diagnostics; V6 TCP firmware."""
import argparse
import csv
import math
import random
import re
import time
from pathlib import Path

import socket
import statistics
import sys


class TcpSerial:
    """Minimal line-oriented TCP transport compatible with the existing V5 exchange()."""
    def __init__(self, host, port, timeout=0.3):
        try:
            self.sock = socket.create_connection((host, port), timeout=8)
        except OSError as exc:
            raise ConnectionError(
                f"無法連線 ESP32 {host}:{port}：{exc}\n"
                "請確認 ESP32 序列監控顯示的實際 IP、Wi-Fi 已連線，"
                "並在 PowerShell 執行 Test-NetConnection <IP> -Port 8765。"
            ) from exc
        self.sock.settimeout(timeout)
        self.buf=bytearray()
    def __enter__(self): return self
    def __exit__(self,*exc): self.sock.close()
    def reset_input_buffer(self):
        # Do NOT discard partial TCP data: unlike serial, TCP is a stream.
        pass
    def write(self,data): self.sock.sendall(data)
    def flush(self): pass
    def readline(self):
        while b'\n' not in self.buf:
            try:
                chunk=self.sock.recv(512)
            except socket.timeout:
                return b''
            if not chunk: raise ConnectionError('ESP32 TCP connection closed')
            self.buf.extend(chunk)
            if len(self.buf)>4096: raise RuntimeError('TCP reply too long')
        end=self.buf.index(10)+1
        line=bytes(self.buf[:end]);del self.buf[:end]
        return line

HOME = (1600, 1600)
LOW, HIGH = 1350, 1850  # Requires physical verification of BOTH joints at both endpoints.
ACTIONS = ((0,100),(0,-100),(1,100),(1,-100),(0,200),(0,-200),(1,200),(1,-200),(0,50),(0,-50),(1,50),(1,-50))

def legal(p):
    return [i for i,(axis,delta) in enumerate(ACTIONS) if LOW <= p[axis]+delta <= HIGH]
ALPHA = 0.25
EPSILON_START = 0.8
EPSILON_END = 0.1
DEADBAND_CM = 0.5  # Must be calibrated using repeated full-gait stationary controls.
MAX_ABS_DELTA_CM = 15.0
MOVE_DELAY_S = 0.2
SETTLE_S = 1.2
# (lower swing amplitude, upper lift/plant amplitude, pause per phase)
GAITS = [(150, 150, 0.30), (200, 200, 0.35),
         (250, 150, 0.40), (150, 250, 0.40), (250, 250, 0.45)]
ACT_REPLY = re.compile(r'^OK ACT ([0-3]) (-?\d+) (-?\d+)$')


def exchange(ser, cmd, timeout=8.0):
    ser.reset_input_buffer()
    ser.write((cmd + '\n').encode('ascii'))
    ser.flush()
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        line = ser.readline().decode('ascii', 'replace').strip()
        if not line:
            continue
        print('ESP>', line)
        if line.startswith('ERR '):
            raise RuntimeError(f'{cmd}: {line}')
        if line.startswith(('OK ', 'DIST ', 'POSE ', 'STATUS ')):
            return line
    raise TimeoutError(f'No response for {cmd!r}')


def ok(ser, cmd):
    line = exchange(ser, cmd)
    if not line.startswith('OK '):
        raise RuntimeError(f'Expected OK for {cmd!r}, got {line!r}')
    return line


def distance(ser, before=None, attempts=3):
    """Retry only sensor failures; never retry transport/protocol faults.
    A recovered reading is a new baseline, not a learning reward.
    """
    last = None
    for attempt in range(1, attempts + 1):
        try:
            line = exchange(ser, 'distance')
        except RuntimeError as exc:
            if str(exc) != 'distance: ERR DISTANCE':
                raise
            line = 'DIST nan'
        parts = line.split()
        if len(parts) != 2 or parts[0] != 'DIST':
            raise RuntimeError(f'Unexpected distance response: {line!r}')
        d = float(parts[1])
        if math.isfinite(d) and 0 < d < 15:
            return d, 'too_close'
        if math.isfinite(d) and 15 <= d <= 250:
            if before is None or abs(before-d) <= MAX_ABS_DELTA_CM:
                return d, 'ok' if attempt == 1 else 'recovered'
            if last is not None and abs(last-d) <= 2.0:
                return d, 'recovered'
            last = d
        else:
            last = None
        print(f'Distance anomaly {attempt}/{attempts}: {d}; no movement during retry')
        if attempt < attempts:
            time.sleep(0.25)
    return None, 'invalid'


def checked_step(ser, pose, action):
    axis, delta = ACTIONS[action]
    target = list(pose)
    target[axis] += delta
    expected = tuple(target)
    if not all(LOW <= x <= HIGH for x in expected):
        raise ValueError(f'Unsafe target {expected}; stopping')
    joint = ('upper', 'lower')[axis]
    reply = ok(ser, f'{joint} {expected[axis]}')
    if reply != f'OK {joint.upper()}':
        raise RuntimeError(f'Unexpected movement reply: {reply!r}')
    actual = exchange(ser, 'pose')
    if actual != f'POSE {expected[0]} {expected[1]}':
        raise RuntimeError(f'Commanded pose mismatch: {actual!r}')
    time.sleep(MOVE_DELAY_S)
    return expected



import json
import os

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RUN_DIR = PROJECT_ROOT / 'runs' / Path(__file__).resolve().parent.name


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host',required=True)
    parser.add_argument('--tcp-port',type=int,default=8765)
    parser.add_argument('--mode',choices=['connect','train','test','diagnostic'],default='connect')
    parser.add_argument('--episodes',type=int,default=5)
    parser.add_argument('--steps',type=int,default=100)
    parser.add_argument('--safe-range-confirmed',action='store_true')
    parser.add_argument('--qtable',type=Path, default=RUN_DIR / 'checkpoint.json')
    parser.add_argument('--csv',type=Path)
    parser.add_argument('--resume',action='store_true')
    parser.add_argument('--fresh',action='store_true',help='Start new run; requires unused checkpoint and CSV paths')
    parser.add_argument('--save-every',type=int,default=10)
    parser.add_argument('--decay-steps',type=int,default=8000)
    a=parser.parse_args()
    if a.csv is None:
        a.csv = RUN_DIR / ('evaluation.csv' if a.mode == 'test' else 'training.csv')
    path = a.qtable.resolve()
    a.csv = a.csv.resolve()
    if a.mode in ('train', 'test'):
        protected = PROJECT_ROOT / 'experiments'
        outputs = (a.csv, path, path.with_suffix(path.suffix + '.tmp')) if a.mode == 'train' else (a.csv,)
        if any(p.resolve().is_relative_to(protected) for p in outputs):
            parser.error('Use a writable run directory outside the published experiments')
        if a.mode == 'train' and len({p.resolve() for p in outputs}) != len(outputs):
            parser.error('Checkpoint, checkpoint temporary file and CSV must have distinct paths')
    if a.mode == 'train' and a.resume == a.fresh:
        parser.error('Training requires exactly one of --resume or --fresh')
    if a.decay_steps<1: parser.error("decay-steps must be positive")
    if a.save_every<1: parser.error('save-every must be positive')
    if a.mode!='connect' and not a.safe_range_confirmed: parser.error('Verify all joint combinations safely first')
    if not 1<=a.episodes<=1000 or not 1<=a.steps<=1000: parser.error('Invalid episode/step count')
    q=[[0.0]*12 for _ in range(121)]
    completed=0
    visits=[[0]*12 for _ in range(121)]
    updates=[[0]*12 for _ in range(121)]
    target=a.episodes*a.steps
    if a.fresh and (path.exists() or Path(a.csv).exists()): parser.error('--fresh requires unused paths')
    if path.exists() and a.mode in ('train','test'):
        data=json.loads(path.read_text())
        if isinstance(data,dict):
            if data.get('actions') != [list(x) for x in ACTIONS] or data.get('range') != [LOW,HIGH]: raise ValueError('Checkpoint configuration mismatch')
            q=data['q']; completed=data['completed']
            if data.get('version') != '7.6': raise ValueError('V7.6 requires its own checkpoint; use new paths')
            if data['decay_steps'] != a.decay_steps and a.mode=='train': raise ValueError('Keep --decay-steps unchanged')
            visits=data['visits']; updates=data['updates']
            for counts in (visits,updates):
                if len(counts)!=121 or any(len(r)!=12 or any(type(v)!=int or v<0 for v in r) for r in counts): raise ValueError('Invalid visit counts')
            if not isinstance(completed,int) or completed<0: raise ValueError('Invalid progress')
            if a.mode=='train' and data['steps_per_episode']!=a.steps: raise ValueError('Keep --steps unchanged when resuming')
        else:
            raise ValueError('Legacy checkpoint not supported in independent V7.6 experiment')
        if len(q)!=121 or any(len(r)!=12 or not all(math.isfinite(v) for v in r) for r in q): raise ValueError('Invalid Q table')
    elif a.resume or a.mode=='test': raise FileNotFoundError(path)
    if a.mode=='train' and completed>=target:
        print(f'Target already reached: {completed}/{target}'); return
    if a.mode=='train' and Path(a.csv).exists() and not path.exists(): raise FileExistsError('CSV exists without checkpoint; choose new paths')
    print(f'Progress: {completed}/{target}')
    def idx(p): return ((p[0]-LOW)//50)*11+(p[1]-LOW)//50
    def save():
        if a.mode=='train':
            tmp=path.with_suffix(path.suffix+'.tmp')
            with tmp.open('w',encoding='utf-8') as f:
                json.dump(dict(version="7.6",q=q,completed=completed,actions=ACTIONS,range=[LOW,HIGH],steps_per_episode=a.steps,decay_steps=a.decay_steps,visits=visits,updates=updates),f)
                f.flush(); os.fsync(f.fileno())
            os.replace(tmp,path)
    if a.mode=='test' and a.csv.exists(): raise FileExistsError(a.csv)
    if a.mode in ('train', 'test'):
        for output in outputs:
            output.parent.mkdir(parents=True, exist_ok=True)
    with TcpSerial(a.host,a.tcp_port) as ser:
        if a.mode=='connect':
            print(exchange(ser,'status')); return
        try:
            ok(ser,'reset'); ok(ser,'home'); time.sleep(0.5)
            pose=HOME
            if a.mode=='diagnostic':
                for action in (0,1,2,3,4,5,6,7):
                    print(f'Diagnostic action {action}: {ACTIONS[action]}')
                    pose=checked_step(ser,pose,action)
                    time.sleep(0.7)
                return
            with open(a.csv,'a' if a.mode=='train' else 'x',newline='',encoding='utf-8') as f:
                w=csv.writer(f)
                if f.tell()==0: w.writerow(['episode','step','upper','lower','action','next_upper','next_lower','before_cm','after_cm','reward','epsilon','status','global_step','explore','cycle_period','cycle_net_cm','cycle_valid'])
                before, initial_status=distance(ser)
                if before is None or before<15: raise RuntimeError("Invalid initial distance or target too close")
                from collections import deque
                history=deque(maxlen=24)
                for ep in range(completed//a.steps if a.mode=='train' else 0,a.episodes):
                    total=0; valid=0; eps=0.0
                    for step in range(completed%a.steps if a.mode=='train' else 0,a.steps):
                        if before is None or before<15: raise RuntimeError('Invalid distance or target too close; stopping')
                        choices=legal(pose); row=q[idx(pose)]
                        eps=0 if a.mode=='test' else max(0.1, 1.0-0.9*completed/a.decay_steps)
                        explore=random.random()<eps
                        act=random.choice(choices) if explore else random.choice([i for i in choices if row[i]==max(row[j] for j in choices)])
                        nxt=checked_step(ser,pose,act)
                        after, status=distance(ser,before)
                        reward=None
                        if a.mode=='train': visits[idx(pose)][act]+=1
                        if status=='ok':
                            delta=before-after; reward=(delta if abs(delta)>=0.5 else 0)-0.02
                            if a.mode=='train':
                                row[act]+=0.1*(reward+0.95*max(q[idx(nxt)][j] for j in legal(nxt))-row[act])
                                updates[idx(pose)][act]+=1
                            total+=reward; valid+=1; status='ok'
                        if a.mode=='train' and status in ('ok','recovered'):
                            completed+=1
                        history.append((pose,act,nxt,before,after,status))
                        h=list(history); period=net=cycle_valid=''
                        for k in range(2,min(12,len(h)//2)+1):
                            if [x[:3] for x in h[-k:]]==[x[:3] for x in h[-2*k:-k]] and h[-k][0]==nxt:
                                period=k; cycle_valid=int(all(x[5]=='ok' for x in h[-2*k:])); net=h[-k][3]-after if cycle_valid else ''; break
                        w.writerow([ep+1,step+1,*pose,act,*nxt,before,after,reward,eps,status,completed if a.mode=='train' else ep*a.steps+step+1,int(explore),period,net,cycle_valid]); f.flush()
                        if a.mode=='train' and completed%a.save_every==0: save()
                        print(f"Step {ep*a.steps+step+1}: action={act} pose={nxt} reward={reward}")
                        pose=nxt
                        before=after
                        if status=='too_close': raise RuntimeError(f'Target too close: {after} cm; stopping')
                        if status=='invalid' or after is None: raise RuntimeError('Distance not reliable after 3 attempts; stopping')
                    save(); print(f'Episode {ep+1}: reward={total:.3f}, valid={valid}/{a.steps}, epsilon={eps:.3f}')
        finally:
            original_error = sys.exc_info()[1]
            save_error = None
            shutdown_error = None
            try:
                save()
                if a.mode=='train': print(f'Checkpoint saved: {completed}/{target} -> {path}')
            except Exception as exc:
                save_error = exc
                print(f'[ERROR] Checkpoint save failed: {exc}', file=sys.stderr)
            finally:
                # Never accept a delayed movement acknowledgement as OFF.
                try:
                    reply = exchange(ser, 'off', timeout=3.0)
                    if reply != 'OK OFF':
                        raise RuntimeError(f'Unexpected OFF reply: {reply!r}')
                    print('[SAFETY] OFF acknowledged by ESP32.')
                except Exception as exc:
                    shutdown_error = exc
                    print(f'[WARNING] OFF not confirmed: {exc}', file=sys.stderr)
                    print('[SAFETY] Stop training and manually disconnect motor power if needed.', file=sys.stderr)
            # Preserve the original training exception, if any.
            if original_error is None:
                if save_error is not None:
                    raise save_error
                if shutdown_error is not None:
                    raise SystemExit(2)

if __name__=='__main__': main()
