"""Generate a furnished variant from the local layout without touching the baseline."""
import json
import sys
from copy import deepcopy
from pathlib import Path

import ezdxf
from PIL import Image, ImageDraw

from domain import block, mesh, write_domain

base = Path(__file__).resolve().parents[2] / 'private/home/model'
sys.path[:0] = [str(base / 'shared'), str(base / 'v2')]
from layout import H, parts, config, active_domain, faces, vertices
from interior import furnish

root = base / 'v2'
root.mkdir(exist_ok=True)
hvac = json.loads((base/'shared'/'hvac.json').read_text())
reservation = dict(zone_mm=hvac['zone_mm'], zone_label=hvac['zone_label'], plane=H)
parts, config = deepcopy(parts), deepcopy(config)
furnish(parts, config, H)
night=deepcopy(config)
for room in hvac['night_closed']:
    night['doors'][room].update(angle=0,gap=0)
_,night_zones=active_domain(parts.copy(),night)
night_root=root/'night'
night_root.mkdir(exist_ok=True)

doors,zones = active_domain(parts, config)
if len(night_zones) != 3 or len(zones) != 1:
    raise ValueError('Expected three night zones and one daytime zone')
write_domain(night_root,night_zones)
write_domain(root,zones)
doc=ezdxf.new(units=ezdxf.units.MM)
space=doc.modelspace()
for group,color in zip(sorted({p[0] for p in parts}),[30,32,254,8,9,254,253,33,151,42,7],strict=True):
    doc.layers.add(group,color=color)
for p in parts:
    points=vertices(p)
    for face in faces:
        space.add_3dface([points[i] for i in face],dxfattribs={'layer':p[0]})
doc.layers.add('door',color=32)
for door in doors.values():
    points,triangles = mesh(door)
    for tri in triangles:
        space.add_3dface(points[tri].tolist(),dxfattribs={'layer':'door'})
lo = [min(p[i] for p in parts) for i in (2,3)]
hi = [max(p[i] for p in parts) for i in (5,6)]
doc.set_modelspace_vport(height=1.2*(hi[1]-lo[1]),center=tuple((a+b)/2 for a,b in zip(lo,hi)))
doc.saveas(root/'shell-v2.dxf')
check=ezdxf.readfile(root/'shell-v2.dxf')
assert len(check.modelspace())==6*len(parts)+sum(d.num_tri() for d in doors.values()) and not check.audit().errors
def triangles(solid):
    v,f=mesh(solid)
    return v[f].tolist()
extra = [[triangles(d) for d in doors.values()],[triangles(z) for z in zones]]

cut = block([-20000,-20000,-1000,20000,20000,1180])
extra.append([triangles(z ^ cut) for z in zones])
(root/'shell-v2.html').write_text((Path(__file__).with_name('viewer.tpl')).read_text().replace('交屋格局','裝潢配置').replace('V1.3','V2.0').replace('ZONE_JSON',json.dumps(reservation)).replace('HEIGHT_M',str(H/1000)).replace('PARTS_JSON',json.dumps(parts)).replace('EXTRA_JSON',json.dumps(extra)))
print(len(parts),'components')

im=Image.new('RGB',(650,700),'#edf1f3')
draw=ImageDraw.Draw(im)
for group,color in [('floor','#e6cda9'),('deck','#9ab1ba'),('column','#384f59'),('wall','#19374a'),('glass','#55bade'),('kitchen','#57a598'),('cabinet','#976548'),('furniture','#d09265')]:
    for g,n,x,y,z,X,Y,Z in parts:
        if g==group and z<1180:
            draw.rectangle((50+x/17,580-Y/17,50+X/17,580-y/17),fill=('#384f59' if n in ('hob','sink') else '#83a9a9' if any(t in n for t in ('bed','sofa','chaise','arm')) else color))
for door in doors.values():
    points,triangles=mesh(door)
    for tri in triangles:
        draw.polygon([(50+float(x)/17,580-float(y)/17) for x,y,z in points[tri]],fill='#c17642')
im.save(root/'plan-v2.png')
