"""Clone the 85:15 checkpoint without modifying any production case."""
import json
from pathlib import Path
import shutil

runs = Path(__file__).resolve().parents[2]/'private/home/model/v3/runs'
base = runs/'A-slot-45-85-15'
start = 10000
variants = {'S1': (.25,.5), 'S2': (.2,.4), 'S3': (.25,.5)}


def clone_checkpoint(base, case, row, warmup, steps):
    start = row['iteration']
    case.mkdir()
    for root in [Path('.'), *(Path(f'processor{i}') for i in range(4))]:
        for directory in ['constant', str(start)]:
            shutil.copytree(base/root/directory, case/root/directory)
    for directory in ['system', 'postProcessing/seats']:
        shutil.copytree(base/directory,case/directory)
    for filename in ['monitor.npz','targets.json','room.foam']:
        shutil.copy2(base/filename,case/filename)
    limits = json.loads((base/'criteria.json').read_text())
    limits.update(minimum=start+warmup, maximum=start+steps, rotate_fields=False)
    (case/'criteria.json').write_text(json.dumps(limits,indent=2))
    (case/'report').mkdir()
    (case/'report/history.json').write_text(json.dumps([dict(row,status='CONTINUE',streak=0)]))


def prepare(name, pressure, transport):
    case = runs/f'{base.name}-{name}'
    row = json.loads((base/'report/history.json').read_text())[-1]
    if row['iteration'] != start or row['status'] != 'NOT_CONVERGED':
        raise ValueError('Expected original unconverged checkpoint')
    clone_checkpoint(base, case, row, 300, 500)
    settings = case/'system/fvSolution'
    text = settings.read_text()
    changes = {'p 0.3;': f'p {pressure};', ' 0.7;': f' {transport};'}
    if name == 'S3':
        changes.update({'relTol 0.05;':'relTol 0.01;', 'relTol 0.1;':'relTol 0.05;'})
    for old,new in changes.items():
        if text.count(old) != (3 if old==' 0.7;' else 1):
            raise ValueError(f'Unexpected template for {old}')
        text = text.replace(old,new)
    settings.write_text(text)
    print(case,flush=True)


if __name__ == '__main__':
    for name,params in variants.items():
        prepare(name,*params)
