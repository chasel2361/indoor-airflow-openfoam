"""Check preliminary HVAC boxes and draw an offline plan over the furnished model."""
import base64
import csv
import html
import math
import json
import sys
from pathlib import Path

base = Path(__file__).resolve().parents[2] / 'private/home/model'
sys.path[:0] = [str(base/'shared'), str(base/'v2')]
from layout import H, parts, config
from interior import furnish

out = base/'v3'
plan = json.loads((out/'placement.json').read_text())
furnish(parts, config, H)
units = plan['units']
colors = {'冷送':'#1455cf','冷回':'#843cc0'}


def overlaps(a,b):
    return all(a[i]<b[i+3] and b[i]<a[i+3] for i in range(3))


def check(rows):
    boxes = [(g+' '+n,b) for g,n,*b in parts]
    zone=json.loads((base/'shared/hvac.json').read_text())['zone_mm']
    for name,*bounds in units:
        x,y,z,X,Y,Z=bounds
        if not (zone[0]<=x<X<=zone[2] and zone[1]<=y<Y<=zone[3] and z<Z<=H):
            raise ValueError((name,'outside reservation'))
        if not any(g=='finish' and a<=x and b<=y and c<=z and A>=X and B>=Y
                   for g,n,a,b,c,A,B,C in parts):
            raise ValueError((name,'outside plenum'))
        for label,other in boxes:
            if overlaps(bounds,other) and not (label.startswith('finish ') and bounds[2]>=other[2]):
                raise ValueError((name,label))
        boxes.append((name,bounds))
    for room,kind,x,y,z,w,d,dx,dy in rows:
        l,r,b,t=x-w/2,x+w/2,y-d/2,y+d/2
        if not any(g=='finish' and Z==z and X<=l and Y<=b and U>=r and V>=t
                   for g,n,X,Y,Z,U,V,_ in parts):
            raise ValueError((room,kind,'ceiling'))
        bounds=[l,b,z-30,r,t,z+60]
        for label,other in boxes:
            if not label.startswith('finish ') and overlaps(bounds,other):
                raise ValueError((room,kind,label))
        boxes.append((room+kind,bounds))


def rect(x,y,w,d,color):
    return (f'<rect x="{50+(x-w/2)/17}" y="{580-(y+d/2)/17}" width="{w/17}" '
            f'height="{d/17}" fill="{color}" fill-opacity=".3" stroke="{color}" stroke-width="1.5"/>')


def label(x,y,text,color):
    return f'<text x="{x}" y="{y}" fill="{color}">{html.escape(text)}</text>'


def render(rows):
    content=''
    for name,x,y,z,X,Y,Z in units:
        content+=rect((x+X)/2,(y+Y)/2,X-x,Y-y,'#344255')
        u,v=50+(x+X)/34,580-(y+Y)/34
        content+=label(u,v+3,name,'#344255')
    for room,kind,x,y,z,w,d,dx,dy in rows:
        u,v=50+x/17,580-y/17
        c=colors[kind]
        content+=rect(x,y,w,d,c)
        content+=label(u,v-10 if w>=d else v+3,kind,c)
        if dx or dy:
            content+=arrow(u+dx*10,v-dy*10,dx,-dy,c)
    return content


def arrow(x,y,dx,dy,color):
    return (f'<path transform="translate({x} {y}) rotate({math.degrees(math.atan2(dy,dx))})" '
            f'd="M0 0H35 M29 -5L35 0L29 5" fill="none" stroke="{color}" stroke-width="2"/>')


layers=[]
for key,variant in plan['variants'].items():
    rows=plan['common']+[variant]
    check(rows)
    with (out/f'ports-{key}.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        writer.writerow('空間 類別 X_mm Y_mm Z_mm X寬_mm Y深_mm 方向X 方向Y'.split())
        writer.writerows(rows)
    layers.append(f'<g class="case{key}">{render(rows)}</g>')
bg=base64.b64encode((base/'v2/plan-v2.png').read_bytes()).decode()
template=Path(__file__).with_name('placement.tpl').read_text()
(out/'shell-v3.html').write_text(template.replace('BACKGROUND',bg).replace('LAYERS',''.join(layers)))
print(len(units),'units,',len(rows),'ceiling ports per option')
