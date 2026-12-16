"""只讀取封存檔，重算指標、驗證 Q 值並繪圖。"""
import csv
import hashlib
import sys
from pathlib import Path
from collections import Counter
from itertools import accumulate
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import MaxNLocator

BASE = Path(__file__).resolve().parent
ROOT = BASE.parents[2]
sys.path.insert(0, str(ROOT/'versions/v0.4.0'))
import train as t

def save_csv(name, records):
    with (BASE/name).open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]))
        w.writeheader()
        w.writerows(records)

def verify(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read():
    path = BASE/'MG996R'
    cp = path/'checkpoint.json'
    src = path/'training.csv'
    d = t.load_checkpoint(cp)
    t.verify_resume_csv(src, d['completed'])
    if (d['steps_per_episode'], d['decay_steps']) != (100,8000):
        raise ValueError('訓練設定不符')
    with src.open(encoding='utf8', newline='') as f:
        rows = list(csv.DictReader(f))
    with (BASE/'field_notes.csv').open(encoding='utf-8-sig') as f:
        notes = list(csv.reader(f))[1:]
    for step, label, record, completed, old, end, start, new in notes:
        prev, curr = rows[int(record)-2:int(record)]
        if (prev['status']!=old or curr['status']!=new or completed!=curr['global_step']
                or float(start)!=float(curr['before_cm']) or (end or prev['after_cm'])
                and float(end)!=float(prev['after_cm'])):
            raise ValueError(('人工註記與資料不符',step))
    q, visits, updates = ([[0]*8 for _ in t.STATES] for _ in range(3))
    data, events = [], []
    prev = None
    for i, r in enumerate(rows, 1):
        p = int(r['upper']), int(r['lower'])
        z = int(r['next_upper']), int(r['next_lower'])
        a = int(r['action'])
        state = t.encode_state(p)
        axis, delta = t.ACTIONS[a]
        dest = list(p)
        dest[axis] += delta
        n = len(data)
        if a not in t.legal(p) or tuple(dest)!=z or divmod(n,100)!=(int(r['episode'])-1,int(r['step'])-1):
            raise ValueError((i,'動作或步序不符'))
        if abs(float(r['epsilon'])-max(.1,1-.9*n/8000))>1e-10:
            raise ValueError((i,'探索率不符'))
        visits[state][a]+=1
        status = r['status']
        gap = prev and (prev['after_cm']!=r['before_cm'] or
                        (prev['next_upper'],prev['next_lower'])!=(r['upper'],r['lower']))
        if gap or status!='ok':
            events.append(dict(record=i,global_step=r['global_step'],status=status,
                               discontinuity=int(bool(gap)),previous_after_cm=prev['after_cm'] if prev else '',
                               before_cm=r['before_cm'],after_cm=r['after_cm']))
        prev=r
        if status=='ok':
            diff=float(r['before_cm'])-float(r['after_cm'])
            reward=t.distance_reward(diff)
            if reward!=float(r['reward']):
                raise ValueError((i,'獎勵不符'))
            best=max(q[t.encode_state(z)][j] for j in t.legal(z))
            q[state][a]+=t.ALPHA*(reward+t.GAMMA*best-q[state][a])
            updates[state][a]+=1
        elif r['reward'] or status not in ('recovered','invalid','too_close'):
            raise ValueError((i,'狀態不符'))
        if status in ('ok','recovered'):
            data.append(r)
    if (q,visits,updates)!=(d['q'],d['visits'],d['updates']):
        raise ValueError('逐筆核算結果與封存資料不符')
    print(len(data),Counter(r['status'] for r in rows),'已核對 Q 值與次數')
    return data, events, notes

def metrics(rows):
    reward=list(accumulate(float(r['reward'] or 0) for r in rows))
    net=list(accumulate(float(r['before_cm'])-float(r['after_cm']) if r['status']=='ok' else 0 for r in rows))
    avg=[v/i for i,v in enumerate(reward,1)]
    eps=[float(r['epsilon']) for r in rows]
    blocks=[rows[i:i+100] for i in range(0,len(rows),100)]
    ep=[sum(float(r['reward'] or 0) for r in b) for b in blocks]
    cycles=[100*sum(bool(r['cycle_period']) for r in b)/len(b) for b in blocks]
    action=[100*sum(int(r['action'])==a for r in rows)/len(rows) for a in range(8)]
    return reward,ep,avg,net,eps,action,cycles

def plot(values, rows, indices, filename, title):
    labels=['累積獎勵','每回合獎勵','截至該步的平均獎勵','感測累積淨變化（cm）','探索率 ε','動作占比（%）','每回合週期標記率（%）','週期長度分布（標記步數）']
    fig,axes=plt.subplots(2,2,figsize=(13,7.6),layout='constrained')
    fig.suptitle('EXP009   /   MG996R     •     '+title,fontsize=18,weight='bold')
    teal,orange='#007875','#bf4b21'
    for ax,idx in zip(axes.flat,indices):
        ax.set_title(labels[idx],loc='left',fontsize=13)
        ax.grid(axis='y',alpha=.23)
        ax.set_axisbelow(True)
        ax.spines[['right','top']].set_visible(False)
        if idx in (5,7):
            if idx==5:
                names=['上+100','上-100','下+100','下-100','上+200','上-200','下+200','下-200']
                bars=ax.bar(names,values[5],color=[teal,teal,orange,orange]*2)
                ax.set_xlabel('軸與指令變化（μs）')
                ax.bar_label(bars,fmt='%.2f',padding=3,fontsize=9)
            else:
                counts=Counter(int(x['cycle_period']) for x in rows if x['cycle_period'])
                bars=ax.bar([str(k) for k in sorted(counts)],[counts[k] for k in sorted(counts)],color=teal)
                ax.bar_label(bars,padding=3)
                ax.set_xlabel('週期長度（步），相鄰視窗可能重疊')
            ax.margins(y=.16)
            ax.tick_params(axis='x',labelsize=9)
        else:
            v=values[idx]
            x=range(1,len(v)+1)
            if idx==1:
                ax.bar(x,v,color=[teal if y>=0 else orange for y in v],width=.9)
            else:
                ax.plot(x,v,color=teal,lw=1.5)
            ax.set_xlabel('回合（每回合 100 步）' if idx in (1,6) else '已完成步數')
            ax.xaxis.set_major_locator(MaxNLocator(nbins=6,integer=True))
            ax.set_xlim(0,len(v)+1)
            if idx==3:
                ax.text(.03,.92,'只加總有效步內差值，未獨立量測車體行程',transform=ax.transAxes,fontsize=10)
    fig.savefig(BASE/filename,dpi=155)
    plt.close(fig)

if __name__=='__main__':
    for line in (BASE/'SHA256SUMS.txt').read_text().splitlines():
        digest, name=line.split('  ',1)
        if verify(BASE/name)!=digest:
            raise ValueError(name)
    rows,events,notes=read()
    save_csv('events.csv',events)
    episodes=[]
    v=metrics(rows)
    for i in range(0,len(rows),100):
        chunk=rows[i:i+100]
        j=i+len(chunk)-1
        episodes.append(dict(episode=i//100+1,steps=len(chunk),
            ok=sum(x['status']=='ok' for x in chunk),reward=round(v[1][i//100],6),
            cumulative_reward=round(v[0][j],6),mean_to_date=round(v[2][j],8),
            cumulative_sensor_cm=round(v[3][j],6),epsilon=v[4][j],
            cycle_pct=round(v[6][i//100],4)))
    save_csv('episodes.csv',episodes)
    font=Path('C:/Windows/Fonts/msjh.ttc')
    if font.exists():
        font_manager.fontManager.addfont(str(font))
        plt.rcParams['font.family']=[font_manager.FontProperties(fname=str(font)).get_name(),'DejaVu Sans']
    else:
        plt.rcParams['font.family']='Noto Sans CJK TC'
    plot(v,rows,[0,1,2,3],'outcomes.png','獎勵與測距')
    plot(v,rows,[4,5,6,7],'behavior.png','探索、動作與循環')
    fig,ax=plt.subplots(figsize=(13,4),layout='constrained')
    ax.scatter([int(x['global_step']) for x in rows],[float(x['after_cm']) for x in rows],
               s=2,color='#007875',label='完成步的動作後距離')
    seen=set()
    for step,label,*rest in notes:
        charge=label=='沒電充電'
        ax.axvline(int(step),color='#7032a0' if charge else '#c75223',lw=2 if charge else 1,
                   ls='-' if charge else '--',label=label if label not in seen else None)
        seen.add(label)
    ax.set(xlim=(0,10000),xlabel='已完成步數',ylabel='超音波測距（cm）')
    ax.set_title('EXP009   /   MG996R     •     測距與現場事件',loc='left',fontsize=15)
    ax.legend(ncol=3,loc='upper right',markerscale=3)
    ax.spines[['right','top']].set_visible(False)
    fig.savefig(BASE/'field_events.png',dpi=155)
    plt.close(fig)
