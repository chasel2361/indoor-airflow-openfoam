"""Run velocity convection comparisons once the first-order queue finishes."""
import fcntl
import json
import subprocess
from experiments import runs, clone_checkpoint

sources = ['A-side-slot-0-85-15', 'A-side-slot-15-85-15', 'A-slot-45-85-15']


def prepare(source, label):
    case = runs/f'{source.name}-{label}'
    row = json.loads((source/'report/history.json').read_text())[-1]
    if row['status'] not in ('CONVERGED','NOT_CONVERGED'):
        raise ValueError(f'Incomplete baseline {source}')
    old = 'div(phi,U) Gauss upwind;'
    text = (source/'system/fvSchemes').read_text()
    if text.count(old) != 1:
        raise ValueError('Unexpected velocity convection scheme')
    clone_checkpoint(source, case, row, 500, 1000)
    (case/'system/fvSchemes').write_text(text.replace(old,'div(phi,U) Gauss linearUpwind grad(U);'))
    print('Prepared',case,'from',row['iteration'],flush=True)
    return case


if __name__ == '__main__':
    with (runs/sources[1]/'.monitor.lock').open('r') as lock:
        print('Waiting for first-order 15 degree monitor',flush=True)
        fcntl.flock(lock,fcntl.LOCK_SH)
        cases = [prepare(runs/name,f'H{i}') for i,name in enumerate(sources,1)]
    subprocess.run(['bash','scripts/model/compare.sh',*(c.name for c in cases)],check=True)
