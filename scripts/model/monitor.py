"""Audit serial, ASCII OpenFOAM results and optionally drive steady solver chunks."""
import argparse
import csv
import json
import os
import re
import subprocess
from pathlib import Path

import numpy as np


def finite(a):
    if not np.isfinite(a).all() or np.max(np.abs(a)) >= 1e25:
        raise FloatingPointError('Non-finite, missing probe or runaway value')
    return a


def values(text, count, width=1):
    uniform = re.match(r'\s*uniform\s+([^;]+);', text)
    if uniform:
        row = np.fromstring(uniform[1].strip('()'),sep=' ')
        return finite(np.tile(row.reshape(width), (count,1)))
    match = re.match(r'\s*nonuniform\s+List<\w+>\s+(\d+)\s*\(',text)
    if not match or int(match[1]) != count:
        raise ValueError('Expected ASCII field with matching mesh size')
    body = text[match.end():text.index('\n)',match.end())]
    return finite(np.fromstring(body.replace('(','').replace(')',''),sep=' ').reshape(count,width))


def velocity_change(old,new,v):
    delta = np.sum(v*np.sum((new-old)**2,axis=1))
    norm = np.sum(v*np.sum(new**2,axis=1))
    if norm<=0:
        raise ValueError('Zero velocity field')
    return float(np.sqrt(delta/norm))


def flows(text,meta):
    field,boundary = text.split('internalField',1)[1].split('boundaryField',1)
    gap = values(field,int(meta['internal']))[meta['gap_faces']].sum()
    q = {}
    for key in ['livingSupply','kitchenSupply','returnAir']:
        patch = re.search(r'\b'+key+r'\s*\{([^}]+)\}',boundary)[1]
        vals = values(patch.split('value',1)[1],int(meta[key]))
        q[key] = float(vals.sum()*3600)
        if key=='returnAir':
            q['reverse_m3h'] = float(-vals[vals<0].sum()*3600)
    q['gap_m3h'] = float(gap*3600)
    incoming = -q['livingSupply']-q['kitchenSupply']
    if incoming<=0 or q['kitchenSupply']>=0 or q['livingSupply']>=0:
        raise ValueError('No supply or incorrect direction')
    q['flow'] = abs(q['returnAir']-incoming)/incoming
    q['kitchen'] = abs(q['gap_m3h']+q['kitchenSupply'])/-q['kitchenSupply']
    return q


def read_samples(case,field):
    samples = {}
    paths = case.glob('postProcessing/seats/*/'+field)
    for path in sorted(paths,key=lambda p:float(p.parent.name)):
        for line in path.read_text().splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            data = np.fromstring(line.replace('(',' ').replace(')',' '),sep=' ')
            samples[int(data[0])] = finite(data[1:].reshape(18,-1))
    return samples


def stability(speed,dp,c):
    def drift(a,prefix):
        before,after = np.split(a,2)
        old = before.mean(axis=0)
        delta = np.abs(after.mean(axis=0)-old)
        tol = np.maximum(c[prefix+'_abs'],np.abs(old)*c[prefix+'_rel'])
        return float(np.max(delta/tol)),float(np.max(delta))
    s,ds = drift(speed,'speed')
    p,dp_change = drift(dp,'pressure')
    return dict(speed_ratio=s,pressure_ratio=p,speed_change=ds,dp_change=dp_change,
                speed_range=float(np.ptp(speed[len(speed)//2:],axis=0).max()))


def decision(row,c,prior):
    if row['iteration']<c['minimum']:
        return 'WARMUP',0,['minimum']
    limits = dict(c['residual'],speed_ratio=1,pressure_ratio=1,bounding=1)
    limits.update({k:c[k] for k in ['field','flow','kitchen','speed_range']})
    failed = [k for k,v in limits.items() if not 0<=row[k]<v]
    streak = 0 if failed else prior+1
    if streak>=c['consecutive']:
        return 'CONVERGED',streak,failed
    if row['iteration']>=c['maximum']:
        return 'NOT_CONVERGED',streak,failed
    return 'CONTINUE',streak,failed


def evaluate(case,t,c,history):
    log = (case/f'log.foamRun.{t}').read_text()
    if re.search(r'\b(?:nan|inf|FOAM FATAL|Floating point exception(?! trapping))\b',log,re.I):
        raise FloatingPointError('Solver error')
    chunks = re.split(r'^Time = (\d+)s?\s*$',log,flags=re.M)
    steps = dict(zip(map(int,chunks[1::2]),chunks[2::2]))
    if sorted(steps)!=list(range(max(0,t-c['interval'])+1,t+1)) or 'End' not in steps[t]:
        raise ValueError('Incomplete solver log')
    row = dict(iteration=t,bounding=len(re.findall(r'bounding (?:k|epsilon)\b',log)))
    residuals = {}
    for key in c['residual']:
        pattern = rf'Solving for {key}, Initial residual = ([^,]+)'
        residuals[key] = finite(np.array([float(re.search(pattern,s)[1]) for s in steps.values()]))
        row[key] = float(residuals[key].max())
    folder = case/'report'
    folder.mkdir(exist_ok=True)
    with (folder/f'residuals-{t}.csv').open('w') as f:
        writer = csv.writer(f)
        writer.writerow(['iteration',*residuals])
        writer.writerows(zip(steps,*residuals.values()))
    with np.load(case/'monitor.npz') as meta:
        row.update(flows((case/str(t)/'phi').read_text(),meta))
        v = meta['volumes']
    def read(step,field,width=1):
        return values((case/str(step)/field).read_text().split('internalField',1)[1],len(v),width)
    for name in ['k','epsilon']:
        if read(t,name).min()<0:
            raise FloatingPointError('Negative '+name)
    u = read(t,'U',3)
    row['max_U'] = float(np.linalg.norm(u,axis=1).max())
    if t>c['interval']:
        row['field'] = velocity_change(read(t-c['interval'],'U',3),u,v)
    U,P = read_samples(case,'U'),read_samples(case,'p')
    times = range(max(0,t-2*c['window'])+c['sample'],t+1,c['sample'])
    speed = np.linalg.norm(np.stack([U[i][:14] for i in times]).reshape(-1,14,3),axis=2)
    pressures = np.stack([P[i][14:] for i in times]).reshape(-1,4)
    dp = c['density']*(pressures[:,:2].mean(axis=1)-pressures[:,2:].mean(axis=1))
    row.update({f'seat_{i+1:02d}':float(value) for i,value in enumerate(speed[-1])})
    row.update(dp_pa=float(dp[-1]),seat_max=float(speed[-1].max()))
    if t>=2*c['window']:
        row.update(stability(speed,dp,c))
    status,streak,failed = decision(row,c,history[-1]['streak'] if history else 0)
    row.update(status=status,streak=streak,failed=' '.join(failed))
    return row


def report(case,rows):
    folder = case/'report'
    folder.mkdir(exist_ok=True)
    tmp = folder/'history.tmp'
    tmp.write_text(json.dumps(rows,indent=2,allow_nan=False))
    tmp.replace(folder/'history.json')
    with (folder/'checks.csv').open('w') as f:
        writer = csv.DictWriter(f,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    charts = ['<meta charset="utf-8"><title>收斂檢查</title><h1>'+rows[-1]['status']+'</h1>']
    charts.append('<p>逐次初始殘差、風量與速度場相對誤差。壓差單位 Pa，座位風速單位 m/s。</p>')
    charts.append('<p>未通過項目：'+(rows[-1]['failed'] or '無')+'　連續通過：'+str(rows[-1]['streak'])+'</p>')
    charts.append('<a href="checks.csv">下載逐次檢查表與各座位風速</a><br>')
    residuals = []
    for row in rows:
        path = folder/f"residuals-{row['iteration']}.csv"
        if path.exists():
            with path.open() as f:
                residuals.extend(csv.DictReader(f))
    for key in ['p','Ux','Uy','Uz','k','epsilon','field','flow','kitchen','seat_max','dp_pa']:
        data = [(r['iteration'],r[key]) for r in rows if key in r]
        if residuals and key in residuals[0]:
            data = [(int(r['iteration']),float(r[key])) for r in residuals]
        if not data:
            continue
        vals = [v for _,v in data]
        lo,hi = min(vals),max(vals)
        pts = [(20+560*t/rows[-1]['iteration'],110-95*(v-lo)/(hi-lo or 1)) for t,v in data]
        line = ' '.join(f'{x},{y}' for x,y in pts)
        charts.append(f'<section style="display:inline-block"><h3>{key} ・ {vals[-1]:.5g}</h3>'
                      f'{lo:.4g} – {hi:.4g} / iteration 0 – {rows[-1]["iteration"]}<br>'
                      f'<svg width="600" height="120" style="background:#eef5f9">'
                      f'<polyline points="{line}" stroke="#007870" stroke-width="2" fill="none"/>'
                      f'<circle cx="{pts[-1][0]}" cy="{pts[-1][1]}" r="4"/></svg></section>')
    (folder/'index.html').write_text('\n'.join(charts))


def run(case,execute):
    c = json.loads((case/'criteria.json').read_text())
    if c['minimum'] < 2*c['window'] or c['window']%c['sample'] or c['interval']%c['sample'] or c['maximum']%c['interval']:
        raise ValueError('Incompatible window, interval or sampling settings')
    if case.name.endswith('-smoke'):
        c['interval'] = c['sample']
        if execute:
            raise ValueError('Use --run only for production cases')
    rows = []
    if (case/'report/history.json').exists():
        rows = json.loads((case/'report/history.json').read_text())
    produced = []
    while not rows or rows[-1]['status'] in ('WARMUP','CONTINUE'):
        start = rows[-1]['iteration'] if rows else 0
        t = start+c['interval']
        log = case/f'log.foamRun.{t}'
        if not log.exists():
            if not execute:
                break
            if max(int(p.name) for p in case.iterdir() if p.name.isdigit())!=start:
                raise ValueError('Unexpected restart time')
            control = case/'system/controlDict'
            control.write_text(re.sub(r'endTime \d+;',f'endTime {t};',control.read_text()))
            with log.open('x') as f:
                subprocess.run(['docker','run','--rm','--network','none','--user',f'{os.getuid()}:{os.getgid()}',
                                '-e','HOME=/tmp','-v',f'{case}:/case','docker-room','bash','-c',
                                'source /opt/openfoam13/etc/bashrc && exec foamRun'],
                               stdout=f,stderr=subprocess.STDOUT,check=True)
            produced.append(case/str(t))
        rows.append(evaluate(case,t,c,rows))
        report(case,rows)
        print(rows[-1],flush=True)
        # Only rotate solver outputs created by this invocation.
        if len(produced)>3 and c.get('rotate_fields',False):
            expired = produced.pop(0)
            for name in ('U','p','phi','k','epsilon','nut'):
                (expired/name).unlink(missing_ok=True)

    if not rows:
        raise ValueError('No completed solver chunk found')
    report(case,rows)
    if (case/'failure.json').exists():
        (case/'failure.json').rename(case/'report/previous-failure.json')
    return rows


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('case',type=Path)
    parser.add_argument('--run',action='store_true')
    args = parser.parse_args()
    case = args.case.resolve()
    try:
        run(case,args.run)
    except Exception as exc:
        status = 'DIVERGED' if isinstance(exc,FloatingPointError) else 'ERROR'
        (case/'failure.json').write_text(json.dumps(dict(status=status,message=str(exc))))
        raise
