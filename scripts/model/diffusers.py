"""Build six isothermal screening surfaces, with named ceiling patches."""
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

from domain import block, domain, mesh, export

base = Path(__file__).resolve().parents[2] / 'private/home/model'
sys.path[:0] = [str(base/'shared'), str(base/'v2')]
from layout import parts, config, H, SLAB
from interior import furnish

settings = json.loads(Path(__file__).with_suffix('.json').read_text())
source = base/'v3'
local = json.loads((source/'screening.json').read_text())
furnish(parts, config, H)
for leaf in config['doors'].values():
    leaf.update(angle=0, gap=0)
parts.extend(local['ceiling_fill'])
opened = '--open' in sys.argv
parts.extend(local['slider'][1:] if opened else local['slider'])
_, zones = domain(parts, config, H, SLAB)
probe = block(local['public_probe'])
public, = [z for z in zones if (z ^ probe).volume() > 0]
if (public ^ block(local['kitchen_probe'])).volume() < 0.99:
    raise ValueError('Kitchen supply has no path to the dining return')
if len(zones) != 7 or public.bounding_box()[-1] > local['max_ceiling']:
    raise ValueError('Check closed doors and ceiling coverage')


def openings(row, shape):
    x,y,z,w,d,dx,dy = map(float,row[2:])
    count,width,length,gap = shape
    span = count*width+(count-1)*gap
    if span>w or length>d:
        raise ValueError('Opening exceeds reserved area')
    for i in range(count):
        left = x-span/2+i*(width+gap)
        yield [left,y-length/2,z,left+width,y+length/2,z+settings['neck_depth_mm']]


def write_surface(folder, patches, side=False):
    solid = public
    for boxes in patches.values():
        for bounds in boxes:
            solid = solid + block(bounds)
    if len(solid.decompose()) != 1:
        raise ValueError('Detached patch')
    folder.mkdir(parents=True,exist_ok=True)
    export(solid,folder/'closed.stl')
    vertices,faces = mesh(solid)
    tri = vertices[faces].astype(float)
    cross = np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
    norm = np.linalg.norm(cross,axis=1)
    normal = cross/norm[:,None]
    groups = {}
    areas = {}
    wall = np.ones(len(tri),dtype=bool)
    for name,boxes in patches.items():
        mask = np.zeros(len(tri),dtype=bool)
        if side and name=='livingSupply':
            for x,y,z,X,Y,Z in boxes:
                mask |= np.all((tri >= [x,y,z]) & (tri <= [x,Y,Z]),axis=(1,2))
            axis,sign=0,-1
        else:
            for x,y,z,X,Y,Z in boxes:
                mask |= np.all((tri >= [x,y,Z]) & (tri <= [X,Y,Z]),axis=(1,2))
            axis,sign=2,1
        area = norm[mask].sum()/2
        expected = sum((b[5-axis]-b[2-axis])*(b[4]-b[1]) for b in boxes)
        if not math.isclose(area,expected) or not np.all(normal[mask,axis]*sign>0):
            raise ValueError((name,area,expected))
        groups[name] = mask
        areas[name] = area/1e6
        wall &= ~mask
    groups['walls'] = wall
    with (folder/'room.stl').open('w') as f:
        for name,mask in groups.items():
            print('solid',name,file=f)
            for i in np.flatnonzero(mask):
                print('facet normal',*normal[i],file=f)
                print(' outer loop',file=f)
                for point in tri[i]:
                    print('  vertex',*(point/1000),file=f)
                print(' endloop\nendfacet',file=f)
            print('endsolid',name,file=f)
    return areas


def build(option, name, shape, side=False):
    with (source/f'ports-{option}.csv').open(encoding='utf-8-sig') as f:
        rows = {r[0]:r for r in list(csv.reader(f))[1:]}
    patches = {'livingSupply':list(openings(rows['客廳'],shape)),
               'kitchenSupply':list(openings(rows['廚房'],[1,120,600,0])),
               'returnAir':list(openings(rows['餐廳'],[1,300,800,0]))}
    folder = source/'screening'/f'{option}-{name}'
    if side:
        folder = source/'screening'/'A-side-slot'
        # Centre both slots on the vertical dining/living ceiling step.
        step = next(p for p in parts if p[1]=='entry dining')
        top = next(p for p in parts if p[0]=='finish' and p[1]=='living')[4]
        x = step[5]
        center = (step[4]+top)/2
        count,width,length,gap = shape
        y = float(rows['客廳'][3])
        bottom = center-(count*width+(count-1)*gap)/2
        patches['livingSupply'] = []
        for i in range(count):
            z = bottom+i*(width+gap)
            patches['livingSupply'].append([x-settings['neck_depth_mm'],y-length/2,z,
                                            x,y+length/2,z+width])
    if opened:
        folder = source/'screening'/'A-open-slot'
    areas = write_surface(folder,patches,side)
    q = settings['total_m3h']/3600
    fraction = settings['living_fraction']
    for angle in ([0,15] if side else settings['living_angles_below_horizontal']):
        targets(folder,rows,areas,q,fraction,angle,side)
    print(folder.name,areas['livingSupply'],round(q*fraction/areas['livingSupply'],3))


def targets(folder,rows,areas,q,fraction,down,side=False):
    if not (0 <= down < 90 if side else 0 < down <= 90):
        raise ValueError('Invalid discharge angle')
    result = {}
    for patch,room,flow in [('livingSupply','客廳',q*fraction),
                            ('kitchenSupply','廚房',q*(1-fraction)),
                            ('returnAir','餐廳',-q)]:
        dx,dy = map(float,rows[room][-2:])
        angle = math.radians(90-down if patch == "livingSupply" else settings["degrees_from_vertical"])
        speed = flow/areas[patch]
        result[patch] = dict(area_m2=areas[patch],inward_m3h=flow*3600,
                             target_U_ms=[dx*speed*math.tan(angle),dy*speed*math.tan(angle),-speed])
    if side:
        speed=q*fraction/areas['livingSupply']
        result['livingSupply']['target_U_ms']=[speed,0,-speed*math.tan(math.radians(down))]
    flux = sum(p['area_m2']*(-p['target_U_ms'][0] if side and k=='livingSupply'
                             else p['target_U_ms'][2]) for k,p in result.items())
    if abs(flux)>1e-10:
        raise ValueError('Unbalanced target flows')
    filename = 'targets.json' if down == (0 if side else 45) else f'targets-{down}deg.json'
    (folder/filename).write_text(json.dumps(result,indent=2))


def write_probes():
    points = []
    for group, seats in local['seating_mm'].items():
        for x,y in seats:
            for z in (600,1100):
                if (public ^ block([x,y,z,x+1,y+1,z+1])).volume() < 0.99:
                    raise ValueError((group,x,y,z))
                points.append((group,x/1000,y/1000,z/1000))
    with (source/'screening'/'probes.csv').open('w',newline='') as f:
        csv.writer(f).writerows([['area','x_m','y_m','z_m'],*points])


if __name__=='__main__':
    if opened:
        if '--side' in sys.argv:
            raise ValueError('Open door comparison uses ceiling slots')
        build('A','slot',settings['profiles']['slot'])
    elif '--side' in sys.argv:
        build('A','slot',settings['profiles']['slot'],side=True)
    else:
        for option in ('A','B2'):
            for name,shape in settings['profiles'].items():
                build(option,name,shape)
        write_probes()
