"""Fit an orthogonal finite-volume mesh to the axis-aligned screening STL."""
import json
import shutil
import sys
from pathlib import Path

import numpy as np

repo = Path(__file__).resolve().parents[2]
model = repo/'private/home/model/v3'
cfg = json.loads(Path(__file__).with_suffix('.json').read_text())
if '--side' in sys.argv:
    cfg['case']='A-side-slot'
opened = '--open' in sys.argv
if opened:
    if '--side' in sys.argv:
        raise ValueError('Open door comparison uses ceiling slots')
    cfg['case']='A-open-slot'
source = model/'screening'/cfg['case']
case = model/'mesh'/cfg['case']
out = case/'constant/polyMesh'
out.mkdir(parents=True, exist_ok=True)
if '--metadata-only' not in sys.argv:
    shutil.copytree(repo/'cases/01-empty-room/system', case/'system',
                ignore=shutil.ignore_patterns('blockMeshDict','*.bak'), dirs_exist_ok=True)

# Split only at face planes, ignoring redundant triangulation vertices.
groups = {}
for line in (source/'room.stl').read_text().splitlines():
    fields = line.split()
    if fields[0]=='solid':
        group = groups.setdefault(fields[1], [])
    if fields[0]=='vertex':
        group.append(fields[1:])
groups = {k:(np.array(v,float).reshape(-1,3,3)*1000).round(5) for k,v in groups.items()}
tris = np.concatenate(list(groups.values()))
flat = np.ptp(tris,axis=1)==0
if not (flat.sum(axis=1)==1).all():
    raise ValueError('Only axis-aligned surfaces supported')
gap = json.loads((model/'screening.json').read_text())['slider'][0]
planes = []
for axis in range(3):
    bounds = np.unique(tris[flat[:,axis],0,axis])
    steps = []
    for a,b in zip(bounds,bounds[1:]):
        size = cfg['bulk_mm']
        if not opened and axis==2 and b<=gap[4]:
            size = cfg['gap_mm']
        if axis==0 and any(t[:,0].min()<=a and b<=t[:,0].max()
                           for k,ts in groups.items() if k!='walls' for t in ts):
            size = cfg['port_mm']
        if axis==2 and any(np.ptp(t[:,0])==0 and t[:,2].min()<=a and b<=t[:,2].max()
                           for t in groups['livingSupply']):
            size = cfg['port_mm']
        steps.extend(np.linspace(a,b,int(np.ceil((b-a)/size)),endpoint=False))
    planes.append(np.array(steps+[bounds[-1]]))

# Scan vertical columns, using the outward normal of each top or bottom.
def classify(planes):
    x,y,z = [(p[1:]+p[:-1])/2 for p in planes]
    shape = len(x),len(y),len(z)
    crossings = np.zeros((*shape[:2],len(z)+1),np.int8)
    patch = np.zeros_like(crossings)
    for index,(name,ts) in enumerate(groups.items(),1):
        for t in ts:
            if np.ptp(t[:,2])!=0:
                continue
            a,b,c = t
            sign = np.sign(np.cross(b-a,c-a)[2])
            inside = np.ones(shape[:2],bool)
            for u,v in zip(t,np.roll(t,-1,axis=0)):
                inside &= sign*((v[0]-u[0])*(y-u[1])-(v[1]-u[1])*(x[:,None]-u[0]))>=-1e-6
            k = planes[2].searchsorted(a[2])
            crossings[:,:,k][inside] = -sign
            patch[:,:,k][inside] = index
    winding = crossings.cumsum(axis=2)
    assert not winding[:,:,-1].any() and np.isin(winding,[0,1]).all()
    fluid = winding[:,:,:-1].astype(bool)
    return (x,y,z),shape,fluid,patch


# Each gap needs at least two cells across, and size jumps need bounding.
for iteration in range(12):
    (x,y,z),shape,fluid,patch = classify(planes)
    changed = False
    for i,p in enumerate(planes):
        adj = np.zeros(shape,bool)
        for step in [-1,1]:
            shifted = np.roll(fluid,step,axis=i)
            side = [slice(None)]*3
            side[i] = 0 if step==1 else -1
            shifted[tuple(side)] = False
            adj |= shifted
        split = (fluid & ~adj).any(axis=tuple(j for j in range(3) if j!=i))
        widths = np.diff(p)
        split[1:] |= widths[1:]>5*widths[:-1]
        split[:-1] |= widths[:-1]>5*widths[1:]
        if split.any():
            planes[i] = np.sort(np.r_[p,(p[:-1]+widths/2)[split]])
            changed = True
    if not changed:
        break
else:
    raise ValueError('Refinement failed to settle')
n = fluid.sum()
ids = np.full(shape,-1,dtype=np.int32)
ids[fluid] = np.arange(n)
grid = np.arange(np.prod(np.array(shape)+1),dtype=np.int32).reshape(tuple(np.array(shape)+1))
stride = [s//grid.itemsize for s in grid.strides]
base = grid[:-1,:-1,:-1]
blocks = []
areas = {k:0. for k in groups}
for i in range(3):
    j,l = (i+1)%3,(i+2)%3
    d,e = stride[j],stride[l]
    for direction in [1,-1]:
        other = np.roll(ids,-direction,axis=i)
        end = [slice(None)]*3
        end[i] = -1 if direction==1 else 0
        other[tuple(end)] = -1
        mask = fluid if direction==1 else fluid & (other<0)
        owner,neighbour = ids[mask],other[mask]
        verts = base[mask,None] + (stride[i] if direction==1 else 0)
        verts = verts + np.array([0,d,d+e,e] if direction==1 else [0,e,d+e,d],np.int32)
        tags = np.where(neighbour<0,list(groups).index('walls')+1,0)
        if i==2 and direction==1:
            ext = mask & (other<0)
            tags[neighbour<0] = patch[:,:,1:][ext]
            assert (tags[neighbour<0]>0).all()
            area = np.broadcast_to((np.diff(planes[0])[:,None]*np.diff(planes[1]))[:,:,None],shape)
            for ix,key in enumerate(groups,1):
                areas[key] += area[ext & (patch[:,:,1:]==ix)].sum()/1e6
        if i==0 and direction==-1 and '--side' in sys.argv:
            # Mark -X faces using projected triangle tests in the YZ plane.
            ix,iy,iz = np.nonzero(mask)
            keep = np.zeros(len(ix),bool)
            for tri in groups['livingSupply']:
                inside = np.isclose(planes[0][ix],tri[0,0])
                for a,b in zip(tri,np.roll(tri,-1,axis=0)):
                    inside &= ((b[1]-a[1])*(z[iz]-a[2])-(b[2]-a[2])*(y[iy]-a[1])) <= 1e-6
                keep |= inside
            tags[keep] = list(groups).index('livingSupply')+1
            areas['livingSupply'] = (np.diff(planes[1])[iy[keep]]*np.diff(planes[2])[iz[keep]]).sum()/1e6
        blocks.append(np.column_stack((tags.astype(np.int32),owner,neighbour,verts)))
faces = np.concatenate(blocks)
del blocks
faces = faces[np.lexsort((faces[:,2],faces[:,1],faces[:,0]))]
used = np.zeros(grid.size,bool)
used[faces[:,3:]] = True
faces[:,3:] = (used.cumsum()-1)[faces[:,3:]]
points = np.column_stack([p[idx] for p,idx in zip(planes,np.unravel_index(np.flatnonzero(used),grid.shape))])/1000
sizes = np.bincount(faces[:,0])
for name,target in json.loads((source/'targets.json').read_text()).items():
    assert abs(areas[name]-target['area_m2'])<1e-8, (name,areas[name])
# Check the complete plane through the opening or undercut.
height = gap[7] if opened else gap[4]
cut = (np.abs(x-(gap[2]+gap[5])/2)).argmin()
opening = fluid[cut] & ((y>=gap[3]) & (y<=gap[6]))[:,None]
assert np.array_equal(opening,((y>=gap[3]) & (y<=gap[6]))[:,None] & (z<height))
print(n,'cells',areas,'opening layers',sum(z<height),flush=True)


# Owner ordering increases in +X. Integrate phi on one plane inside the opening.
left = ids[cut][opening]
right = ids[cut+1][opening]
internal = faces[:sizes[0]]
indices = np.searchsorted(internal[:,1],left)
gap_faces = []
for owner,neighbour,start in zip(left,right,indices):
    assert neighbour > owner
    while internal[start,1] == owner and internal[start,2] != neighbour:
        start += 1
    assert internal[start,1] == owner
    gap_faces.append(start)
dx,dy,dz = [np.diff(p)/1000 for p in planes]
volumes = (dx[:,None,None]*dy[None,:,None]*dz[None,None,:])[fluid]
np.savez_compressed(case/'monitor.npz',volumes=volumes,gap_faces=gap_faces,
                    internal=sizes[0],**dict(zip(groups,sizes[1:])))
if '--metadata-only' in sys.argv:
    sys.exit(0)


def write(name,cls,values,fmt):
    with (out/name).open('w') as f:
        print('FoamFile\n{\n version 2.0; format ascii; class',cls,'; object',name,';\n}',file=f)
        print(len(values),'\n(',file=f)
        if fmt:
            np.savetxt(f,values,fmt=fmt)
        else:
            print(*values,sep='\n',file=f)
        print(')',file=f)


write('points','vectorField',points,'(%.12g %.12g %.12g)')
write('faces','faceList',faces[:,3:],'4(%d %d %d %d)')
write('owner','labelList',faces[:,1],'%d')
write('neighbour','labelList',faces[:sizes[0],2],'%d')
boundary = []
for i,key in enumerate(groups,1):
    kind = 'wall' if key=='walls' else 'patch'
    boundary.append(f'{key}\n{{ type {kind}; nFaces {sizes[i]}; startFace {sizes[:i].sum()}; }}')
write('boundary','polyBoundaryMesh',boundary,None)
(case/'room.foam').touch()
