"""Prepare a separate serial OpenFOAM case, leaving the mesh baseline alone."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import shutil

here = Path(__file__).resolve().parent
root = here.parents[1]
v3 = root/'private/home/model/v3'
template = root/'cases/01-empty-room'
limits = json.loads((here/'criteria.json').read_text())


def prepare(name, angle, smoke, share=None):
    side = name == 'A-side-slot'
    if angle not in ((0,15) if side else (30,45)):
        raise ValueError('Use 0/15 for the side face or 30/45 for the ceiling')
    suffix = f'-{share}-{100-share}' if share else ''
    case = v3/'runs'/f'{name}-{angle}{suffix}{"-smoke" if smoke else ""}'
    mesh = v3/'mesh'/name
    target = 'targets.json' if angle == (0 if side else 45) else f'targets-{angle}deg.json'
    data = json.loads((v3/'screening'/name/target).read_text())
    if share:
        total = -data['returnAir']['inward_m3h']
        for key,pct in [('livingSupply',share),('kitchenSupply',100-share)]:
            patch = data[key]
            q = total*pct/100
            patch['target_U_ms'] = [v*q/patch['inward_m3h'] for v in patch['target_U_ms']]
            patch['inward_m3h'] = q
    local = json.loads((v3/'screening.json').read_text())
    case.mkdir(parents=True,exist_ok=False)
    (case/'targets.json').write_text(json.dumps(data,indent=2))
    shutil.copytree(mesh/'constant',case/'constant')
    shutil.copytree(mesh/'system',case/'system')
    for file in ['physicalProperties','momentumTransport']:
        shutil.copy(template/'constant'/file,case/'constant')
    shutil.copy(mesh/'monitor.npz',case)
    (case/'0').mkdir()
    settings = json.loads((here/'diffusers.json').read_text())
    intensity = settings['steady']['inlet_intensity']
    _,width,length_mm,_ = settings['profiles'][name.split('-')[-1]]
    diameter = 2*width*length_mm/(width+length_mm)/1000
    for field in ['p','U','k','epsilon','nut']:
        src = (template/'0'/field).read_text()
        supply = re.search(r'    supply .*',src)[0]
        patches = []
        for patch in ['livingSupply','kitchenSupply']:
            u = data[patch]['target_U_ms']
            k = 1.5*(intensity*math.hypot(*u))**2
            length = 0.07*(diameter if patch=='livingSupply' else 0.2)
            eps = 0.09**0.75*k**1.5/length
            value = {'U':'('+' '.join(map(str,u))+')','k':k,'epsilon':eps}
            line = supply.replace('supply',patch)
            if field in value:
                line = re.sub('uniform [^;]+;',f'uniform {value[field]};',line)
            patches.append(line)
        (case/'0'/field).write_text(src.replace(supply,'\n'.join(patches)))
    with (v3/'screening/probes.csv').open() as f:
        points = [list(map(float,row[1:])) for row in list(csv.reader(f))[1:]]
    assert len(points)==14
    points += local['pressure_probes_m']
    coords = '\n'.join('('+ ' '.join(map(str,p))+')' for p in points)
    step = limits['sample'] if smoke else limits['interval']
    text = (template/'system/controlDict').read_text().replace('startFrom startTime','startFrom latestTime')
    text = re.sub('endTime [0-9]+;',f'endTime {step};',text)
    text = text.replace('writeInterval 100;',f'writeInterval {step};')
    text += """
functions
{
    seats
    {
        type probes;
        libs ("libsampling.so");
        writeControl timeStep;
        writeInterval %d;
        fields (U p);
        probeLocations
        (
%s
        );
    }
}
""" % (limits['sample'],coords)
    (case/'system/controlDict').write_text(text)
    (case/'room.foam').touch()
    shutil.copy(here/'criteria.json',case)
    print(case)


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('name')
    p.add_argument('--angle',type=int,choices=[0,15,30,45],default=45)
    p.add_argument('--share',type=int,choices=[70,85,90],help='Living supply percent')
    p.add_argument('--smoke',action='store_true')
    a = p.parse_args()
    prepare(a.name,a.angle,a.smoke,a.share)
