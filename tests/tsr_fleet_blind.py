"""Raw-only visual review of a frozen sample. No detector output in either pass."""
import argparse
from collections import defaultdict,Counter
import io
import json
from pathlib import Path
import re
from PIL import Image,ImageDraw
from tsr_fleet_replay import frozen
from tsr_fleet_sample import VERSION
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_full import encode
from tsr_rc4_tiles import checked
from tsr_rc8_gt import new_dir

SCRIPT=Path(__file__).resolve()
LEVELS={"f":"front","a":"ad","b":"rear","i":"ignore"}
COLOURS={"front":"#66ffaf","ad":"#ffa42f","rear":"#5ee5ff","ignore":"#d6b7f2"}
SIZE=120


def original(root,row):
    data=checked(root,row["path"],row["sha"])
    with Image.open(io.BytesIO(data)) as im:
        if im.size!=(1920,1080):
            raise ValueError("image dimension changed")
        return im.convert("RGB")


def brighten(im):
    light=im.convert("L").resize((1,1)).getpixel((0,0))
    if light<76:
        power=.48 if light<30 else .68
        return im.point([round(255*(p/255)**power) for p in range(256)]*3)
    return im


def boards(root,rows,out):
    for offset in range(0,len(rows),8):
        chunk=rows[offset:offset+8]
        sheet=Image.new("RGB",(1280,((len(chunk)+1)//2)*378),"#091322")
        d=ImageDraw.Draw(sheet,"RGBA")
        for i,r in enumerate(chunk):
            x=(i%2)*640
            y=(i//2)*378
            view=brighten(original(root,r).resize((640,360),Image.LANCZOS))
            sheet.paste(view,(x,y+18))
            d.text((x+2,y+2),str(offset+i),fill="yellow")
            for h in range(50,640,50):
                d.text((x+h-6,y+2),str(h),fill="white")
                d.line((x+h,y+18,x+h,y+377),fill=(255,231,55,45))
            for v in range(50,360,50):
                d.text((x+2,y+v+12),str(v),fill="yellow",stroke_width=1,stroke_fill="black")
                d.line((x+18,y+v+18,x+639,y+v+18),fill=(255,231,55,45))
        sheet.save(out/("%04d.jpg"%offset),quality=94,subsampling=0)
    print("boards",(len(rows)+7)//8,len(rows))


def parse(index,text):
    if text=="-":
        return []
    if text=="?":
        return [dict(frame=index,kind="ignore",box=[0,0,1920,1080])]
    result=[]
    for s in text.split(","):
        m=re.fullmatch(r"([fiab]?)(\d+) (\d+) (\d+) (\d+)",s)
        if not m:
            raise ValueError((index,s))
        x,y,w,h=map(int,m.groups()[1:])
        if min(w,h)<1 or x+w>640 or y+h>360:
            raise ValueError((index,s))
        result.append(dict(frame=index,kind=LEVELS[m[1] or "f"],box=[3*x,3*y,3*(x+w),3*(y+h)]))
    return result


def objects(labels,rows):
    if set(labels)!={str(i) for i in range(len(rows))}:
        raise ValueError("incomplete blind review")
    return [entry for i in range(len(rows)) for entry in parse(i,labels[str(i)])]


def focus(box):
    x,y,r,b=box
    width=min(1080,max(51,round(2.4*max(r-x,b-y))))
    left=min(1920-width,max(0,round((x+r-width)/2)))
    top=min(1080-width,max(0,round((y+b-width)/2)))
    return [left,top,width]


def chips(root,rows,out,marks):
    inputs=json.loads(marks.read_bytes())
    raw=objects(inputs,rows)
    indices=[r for r in raw if r["kind"] in ("front","ignore") and r["box"]!=[0,0,1920,1080]]
    records=[]
    last=None
    for n in range(0,len(indices),80):
        batch=indices[n:n+80]
        sheet=Image.new("RGB",(10*SIZE,140*((len(batch)+9)//10)),"#0a1219")
        d=ImageDraw.Draw(sheet,"RGBA")
        for i,r in enumerate(batch):
            frame=r["frame"]
            if last!=frame:
                im=original(root,rows[frame])
                last=frame
            x,y=(i%10)*SIZE,(i//10)*140
            left,top,s=focus(r["box"])
            item=brighten(im.crop((left,top,left+s,top+s)))
            sheet.paste(item.resize((SIZE,SIZE),Image.LANCZOS),(x,y+20))
            colour=COLOURS[r["kind"]]
            a,b,c,e=[round((z-(left if j%2==0 else top))*SIZE/s) for j,z in enumerate(r["box"])]
            d.text((x+1,y+2),"%d  %d %d %d %d"%(n+i,a,b,c,e),fill=colour)
            for p,q,di,dj in ((a,b,1,1),(c,b,-1,1),(a,e,1,-1),(c,e,-1,-1)):
                d.line((x+p+di*6,y+20+q,x+p,y+20+q,x+p,y+20+q+dj*6),fill=colour,width=1)
            for k in (20,40,60,80,100):
                d.line((x+k,y+20,x+k,y+24),fill="white")
                d.line((x,y+20+k,x+4,y+20+k),fill="white")
            records.append(dict(r,view=[left,top,s]))
        sheet.save(out/("%04d.jpg"%n),quality=96,subsampling=0)
    (out/"chips.json").write_bytes(encode(records))
    print("objects",len(raw),"zoom",len(records),"sheets",(len(records)+79)//80)
    return digest(out/"chips.json")


def refine(entry,change):
    if change=="-":
        return []
    result=[]
    for part in change.split(","):
        m=re.fullmatch(r"([fiab])(?:(\d+) (\d+) (\d+) (\d+))?",part)
        if not m:
            raise ValueError(part)
        if m[2]:
            a,b,c,e=map(int,m.groups()[1:])
            if not (0<=a<c<=SIZE and 0<=b<e<=SIZE):
                raise ValueError(part)
            x,y,s=entry["view"]
            box=[round((x if i%2==0 else y)+z*s/SIZE) for i,z in enumerate((a,b,c,e))]
        else:
            box=entry["box"]
        result.append(dict(frame=entry["frame"],kind=LEVELS[m[1]],box=box))
    return result


def final(rows,out,marks,zoom,deltas,lock):
    raw=objects(json.loads(marks.read_bytes()),rows)
    stamp=json.loads(checked(zoom,"ready.json",lock))
    if stamp["coords"]!=digest(marks) or stamp["code"]!=digest(SCRIPT):
        raise ValueError("different blind pass")
    index=json.loads(checked(zoom,"chips.json",stamp["chips"]))
    changes=json.loads(deltas.read_bytes())
    if not set(changes)<={str(i) for i in range(len(index))}:
        raise ValueError("bad object id")
    labels=[{k:[] for k in LEVELS.values()} for _ in rows]
    for r in raw:
        if r["kind"] in ("ad","rear") or r["box"]==[0,0,1920,1080]:
            labels[r["frame"]][r["kind"]].append(r["box"])
    for i,r in enumerate(index):
        for item in (refine(r,changes[str(i)]) if str(i) in changes else [r]):
            a,b,c,d=item["box"]
            if not (0<=a<c<=1920 and 0<=b<d<=1080):
                raise ValueError("empty or invalid reference")
            ls=labels[r["frame"]][item["kind"]]
            if item["box"] in ls:
                raise ValueError("duplicate reference")
            ls.append(item["box"])
    stats=defaultdict(Counter)
    path=out/"blind.jsonl"
    with path.open("xb") as f:
        for ref,g in zip(rows,labels):
            s=stats[ref["country"]]
            usable=[0,0,1920,1080] not in g["ignore"]
            s["all"]+=1
            if usable:
                s["valid"]+=1
                s["positive" if g["front"] else "empty"]+=1
                for k in g:
                    s[k]+=len(g[k])
            f.write(encode(dict(sha=ref["sha"],name=ref["name"],labels=g,usable=usable)))
    print(dict(stats))
    return dict(counts=dict(stats),evidence=digest(path),deltas=digest(deltas),source=lock,weak=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("mode",choices=("boards","zoom","lock"))
    ap.add_argument("pool",type=Path)
    ap.add_argument("pin")
    ap.add_argument("out",type=Path)
    ap.add_argument("--coords",type=Path)
    ap.add_argument("--zoom",type=Path)
    ap.add_argument("--lock")
    ap.add_argument("--deltas",type=Path)
    a=ap.parse_args()
    root=local_root(Path.cwd()/"photos")
    out=new_dir(a.out)
    rows=frozen(local_root(a.pool),a.pin)
    stamp=dict(version=VERSION,pool=a.pin,review="assistant_visual",approved=[],validation_only=True,
               count=len(rows),code=digest(SCRIPT),step=a.mode)
    if a.mode=="boards":
        boards(root,rows,out)
    else:
        stamp.update(coords=digest(a.coords))
        if a.mode=="zoom":
            stamp.update(chips=chips(root,rows,out,a.coords))
        else:
            zoom=local_root(a.zoom)
            if json.loads(checked(zoom,"ready.json",a.lock))["pool"]!=a.pin:
                raise ValueError("wrong pool")
            stamp.update(final(rows,out,a.coords,zoom,a.deltas,a.lock))
    (out/"ready.json").write_bytes(encode(stamp))
    print(len(rows),digest(out/"ready.json"))
