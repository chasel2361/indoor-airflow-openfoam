"""Scaled diffuser comparison generated from the screening inputs."""
from io import BytesIO
from pathlib import Path
import json

import pymupdf
from PIL import Image, ImageDraw, ImageFont

here = Path(__file__).resolve().parent
cfg = json.loads((here/'diffusers.json').read_text())
font = pymupdf.Font('china-t').buffer
im = Image.new('RGB',(1600,1080),'#f3f3ef')
d = ImageDraw.Draw(im)
ink, accent = '#1d3543','#007670'


def text(x,y,s,size=28,c=ink):
    f = ImageFont.truetype(BytesIO(font),size)
    d.text((x,y),s,font=f,fill=c,anchor='lm')


text(55,65,'客廳送風口  /  天花板仰視',46)
text(1070,67,'同一比例   ·   單位 mm',28,accent)
text(355,151,'外觀示意',30)
text(1000,151,'CFD 等效開口',30,accent)
for i,(key,title) in enumerate([('linear','長條線型'),('grille','雙層百葉'),('slot','隱藏縫隙')]):
    n,w,L,g = cfg['profiles'][key]
    y=305+i*265
    d.rounded_rectangle((40,y-111,1560,y+134),16,'white')
    text(65,y-48,f'0{i+1}',22,accent)
    text(65,y,title,35)
    text(65,y+47,f'{n} × {L} × {w}',23)
    scale=.45
    half=L*scale/2
    h=(n*w+(n-1)*g)*scale/2
    for x in [635,1260]:
        a,b=x-half,x+half
        if x==635:
            if key!='slot':
                d.rectangle((a-11,y-h-10,b+12,y+h+13),'#acb4b6')
                d.rectangle((a-10,y-h-10,b+10,y+h+10),'#ecece9','#919b9d',2)
            for j in range(n):
                top=y-h+j*(g+w)*scale
                d.rectangle((a,top,b,top+w*scale),'#202932')
                if key=='grille':
                    for t in range(int(a+7),int(b),14):
                        d.line((t,top,t,top+w*scale),'#929a9c',4)
                    for t in range(int(top+3),int(top+w*scale),10):
                        d.rectangle((a,t,b,t+4),'#d0d6d6')
                        d.line((a,t,b,t),'white',1)
                elif key=='linear':
                    d.rectangle((a,top+2,b,top+5),'#919a9d')
                    d.line((a,top+2,b,top+2),'#eef0ef',1)
                    for t in [a+130,b-130]:
                        d.line((t,top,t,top+w*scale),'#bbc2c3',3)
            text(363,y+91,['細長導流葉片','交錯葉片，示意兩軸導風','無外露寬框，兩道細縫'][i],23)
        else:
            for j in range(n):
                top=y-h+j*(g+w)*scale
                d.rectangle((a,top,b,top+w*scale),accent)
            area=n*L*w/1e6
            speed=cfg['total_m3h']*cfg['living_fraction']/3600/area
            text(990,y+91,f'{area:.4f} m²   /   向下 {speed:.2f} m/s',24,accent)
text(56,1020,'左圖框邊與葉片為示意。右圖綠色為有效送風面積，速度取開口法向分量。',26)
im.save(here.parents[1]/'docs/images/diffusers.png')
