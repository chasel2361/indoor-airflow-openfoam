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
parts.extend(local['slider'])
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


def write_surface(folder, patches):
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
        for x,y,z,X,Y,Z in boxes:
            mask |= np.all((tri >= [x,y,Z]) & (tri <= [X,Y,Z]),axis=(1,2))
        area = norm[mask].sum()/2
        expected = sum((b[3]-b[0])*(b[4]-b[1]) for b in boxes)
        if not math.isclose(area,expected) or not np.all(normal[mask,2]>0):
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


def build(option, name, shape):
    with (source/f'ports-{option}.csv').open(encoding='utf-8-sig') as f:
        rows = {r[0]:r for r in list(csv.reader(f))[1:]}
    patches = {'livingSupply':list(openings(rows['客廳'],shape)),
               'kitchenSupply':list(openings(rows['廚房'],[1,120,600,0])),
               'returnAir':list(openings(rows['餐廳'],[1,300,800,0]))}
    folder = source/'screening'/f'{option}-{name}'
    areas = write_surface(folder,patches)
    q = settings['total_m3h']/3600
    fraction = settings['living_fraction']
    for angle in settings['living_angles_below_horizontal']:
        targets(folder,rows,areas,q,fraction,angle)
    print(folder.name,areas['livingSupply'],round(q*fraction/areas['livingSupply'],3))


def targets(folder,rows,areas,q,fraction,down):
    if not 0 < down <= 90:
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
    flux = sum(p['area_m2']*p['target_U_ms'][2] for p in result.values())
    if abs(flux)>1e-10:
        raise ValueError('Unbalanced target flows')
    filename = 'targets.json' if down == 45 else f'targets-{down}deg.json'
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


for option in ('A','B2'):
    for name,shape in settings['profiles'].items():
        build(option,name,shape)

write_probes()
