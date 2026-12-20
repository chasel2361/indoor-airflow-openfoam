"""Run one serial/MPI interval and recover global face and cell numbering."""
import os
import re
import subprocess


def latest(folder):
    return max(int(p.name) for p in folder.iterdir() if p.name.isdigit())


def solve(case, start, end, ranks):
    def invoke(command, name):
        with (case/name).open('x') as out:
            subprocess.run(['docker','run','--rm','--network','none','--shm-size=1g',
                            '--user',f'{os.getuid()}:{os.getgid()}','-e','HOME=/tmp',
                            '-v',f'{case}:/case','docker-room','bash','-c',
                            'source /opt/openfoam13/etc/bashrc && exec '+command],
                           stdout=out,stderr=subprocess.STDOUT,check=True)

    if latest(case)!=start:
        raise ValueError('Unexpected restart time')
    control = case/'system/controlDict'
    control.write_text(re.sub(r'endTime \d+;',f'endTime {end};',control.read_text()))
    folders = {p for p in case.glob('processor*') if p.is_dir()}
    command = 'foamRun'
    if ranks>1:
        if not folders:
            path = case/'system/decomposeParDict'
            text = re.sub(r'numberOfSubdomains\s+\d+;',f'numberOfSubdomains {ranks};',path.read_text())
            path.write_text(re.sub(r'method\s+\w+;', 'method scotch;',text))
            invoke(f'decomposePar -time {start}',f'log.split.{start}')
            folders = {p for p in case.glob('processor*') if p.is_dir()}
        if folders!={case/f'processor{i}' for i in range(ranks)}:
            raise ValueError('MPI partition count mismatch')
        if any(latest(p)!=start for p in folders):
            raise ValueError('MPI restart times disagree')
        command = f'mpirun --oversubscribe --bind-to none -np {ranks} foamRun -parallel'
    elif folders:
        raise ValueError('Use matching --ranks to resume parallel case')
    invoke(command,f'log.foamRun.{end}')
    if ranks>1:
        invoke(f'reconstructPar -time {end}',f'log.reconstruct.{end}')
    for key in ('U','phi','p','k','epsilon','nut'):
        if not (case/str(end)/key).is_file():
            raise ValueError(f'Missing {end}/{key}')
    return [p/str(end) for p in [case,*folders]]
