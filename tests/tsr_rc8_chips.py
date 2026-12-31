"""Inspect only blind coordinates at native scale; never read detector proposals."""
from pathlib import Path
from collections import Counter
from PIL import Image,ImageDraw
import io, json, math, os
import numpy as np
from tsr_rc8_review import road
from tsr_rc4_tiles import checked
from tsr_rc8_gt import new_dir, local_root
from tsr_country import digest


def load_labels(coords,rows):
    if set(coords)!={r["name"] for r in rows}:
        raise ValueError("incomplete independent review")
    for r in rows:
        ln=coords[r["name"]]
        if ln=="-":
            continue
        for i,s in enumerate(ln.split(",")):
            kind={"i":"ignore","a":"ad","b":"rear"}.get(s[0],"front")
            x,y,w,h=[int(n)*3 for n in s.lstrip("iab").split()]
            if not (0<=x<x+w<=1920 and 0<=y<y+h<=1080):
                raise ValueError((r["name"],s))
            yield dict(name=r["name"],index=i,kind=kind,box=[x,y,x+w,y+h])


def build(base,out):
    source=base/"blind-coordinates.json"
    coords=json.loads(source.read_bytes())
    rows=road(base,"test")
    paths={r['name']:r for r in rows}
    records=list(load_labels(coords,rows))
    for j in range(0,len(records),144):
        canvas=Image.new("RGB",(12*100,12*116))
        d=ImageDraw.Draw(canvas)
        last=None
        for n,r in enumerate(records[j:j+144]):
            key=r["name"]
            if key!=last:
                im=Image.open(io.BytesIO(checked(base,paths[key]["path"],paths[key]["sha"]))).convert("RGB")
                last=key
            x,y,u,b=r["box"]
            cx,cy=(x+u)//2,(y+b)//2
            # Leave enough space around the reference for visual correction.
            side=max(18,round(max(u-x,b-y)*.85))
            a,c=cx-side,cy-side
            chip=im.crop((a,c,a+side*2,c+side*2)).resize((96,96),Image.LANCZOS)
            if chip.convert("L").resize((1,1)).getpixel((0,0))<64:
                chip=chip.point([round(255*(p/255)**.65) for p in range(256)]*3)
            l=n%12*100
            t=n//12*116
            canvas.paste(chip,(l,t+16))
            color=dict(front="lime",ignore="yellow",rear="cyan",ad="orange")[r["kind"]]
            d.text((l,t),str(j+n)+" "+key,fill=color)
            d.rectangle((l+(x-a)*48/side,t+16+(y-c)*48/side,l+(u-a)*48/side,t+16+(b-c)*48/side),outline=color)
            r["view"]=[a,c,side]
        canvas.save(out/("%04d.jpg"%j),quality=95)
    (out/"chips.json").write_text(json.dumps(records))
    print(Counter(r["kind"] for r in records),digest(source),digest(out/"chips.json"))


if __name__=="__main__":
    build(local_root(Path.cwd()),new_dir(Path("blindqa")))
