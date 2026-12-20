"""Millimetre solids in, metre STL out."""
from pathlib import Path
import json
import struct

import manifold3d as m
import numpy as np


def block(bounds):
    x,y,z,X,Y,Z = bounds
    return m.Manifold.cube((X-x,Y-y,Z-z)).translate((x,y,z))


def leaf(bounds, spec, thickness):
    x,y,head,X,Y,_ = bounds
    angle,gap = spec['angle'],spec['gap']
    if not (0 <= angle <= 90 and 0 <= gap < head):
        raise ValueError(spec)
    vertical = Y-y > X-x
    length = Y-y if vertical else X-x
    if not 0 < thickness <= min(X-x,Y-y):
        raise ValueError('Invalid leaf thickness')
    # Hinge on the jamb face toward the swing side.
    dx,dy = spec['direction']
    if vertical:
        origin = (X if dx>0 else x, y if dy>0 else Y, gap)
        along,across = (0,dy),(-dx,0)
        rotation = -dx*dy*angle
    else:
        origin = (x if dx>0 else X, Y if dy>0 else y, gap)
        along,across = (dx,0),(0,-dy)
        rotation = dx*dy*angle
    a,b = np.array(along)*length,np.array(across)*thickness
    # A fully open leaf seats against the jamb, not just its corner.
    if angle == 90:
        origin = tuple(np.array(origin)-np.array([*along,0])*thickness)
    # Allow head clearance on moving leaves; closed leaves seal by default.
    if angle:
        head -= 5
    corners = np.array([[0,0],a,a+b,b])
    solid = block([*corners.min(0).tolist(),0,*corners.max(0).tolist(),head-gap])
    return solid.rotate((0,0,rotation)).translate(origin)


def mesh(solid):
    data = solid.to_mesh()
    return data.vert_properties[:,:3], data.tri_verts


def export(solid, path):
    vertices,faces = mesh(solid)
    triangles = vertices[faces].astype(float)/1000
    a,b,c = triangles.transpose(1,0,2)
    normals = np.cross(b-a,c-a)
    lengths = np.linalg.norm(normals,axis=1)
    if np.any(lengths == 0):
        raise ValueError('Degenerate triangles')
    _,idx = np.unique(vertices,axis=0,return_inverse=True)
    faces = idx[faces]
    edges = np.concatenate([faces[:,[i,(i+1)%3]] for i in range(3)])
    _,counts = np.unique(np.sort(edges,axis=1),axis=0,return_counts=True)
    if not np.all(counts==2) or len(np.unique(edges,axis=0)) != len(edges):
        raise ValueError('Open or inconsistent mesh')
    with path.open('wb') as stream:
        stream.write(struct.pack('<80sI',b'indoor air, metres',len(faces)))
        for normal,tri in zip(normals/lengths[:,None],triangles):
            stream.write(struct.pack('<12fH',*normal,*tri.flat,0))
    return len(faces)


def domain(parts, config, height, slab):
    rooms,obstacles,doors = [],[],{}
    for group,name,*bounds in parts.copy():
        if group=='floor':
            x,y,_,X,Y,_ = bounds
            rooms.append(block([x,y,0,X,Y,height]))
            parts.append(['ceiling',name,x,y,height,X,Y,height+slab])
        elif group!='deck':
            obstacles.append(block(bounds))
        if name.endswith(' lintel') and name[:-7] not in doors and name[:-7] in config['doors']:
            key = name[:-7]
            doors[key] = leaf(bounds,config['doors'][key],config['thickness'])
    if doors.keys()!=config['doors'].keys():
        raise ValueError('Missing doorway')
    envelope = m.Manifold.batch_boolean(rooms,m.OpType.Add)
    air = m.Manifold.batch_boolean([envelope,*obstacles,*doors.values()],m.OpType.Subtract)
    if air.status()!=m.Error.NoError or air.is_empty():
        raise ValueError(air.status())
    return doors,sorted(air.decompose(),key=lambda s:-s.volume())


def write_domain(root, zones):
    out = root/'surface'
    out.mkdir(exist_ok=True)
    report = []
    for i,zone in enumerate(zones):
        path = out/f'air-{i}.stl'
        report.append(dict(file=path.name,volume_m3=round(zone.volume()/1e9,6),
                           triangles=export(zone,path)))
    for path in out.glob('air-*.stl'):
        if path.stem[4:].isdigit() and int(path.stem[4:])>=len(zones):
            path.unlink()
    (out/'zones.json').write_text(json.dumps(report,indent=2))
    print(report)
