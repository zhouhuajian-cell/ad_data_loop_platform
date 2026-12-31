"""Dev-only real road backgrounds. Do not append to or relabel any test cohort."""
from collections import defaultdict,Counter
from pathlib import Path
import argparse
import io
import json
from PIL import Image,ImageDraw

from tsr_country import digest
from tsr_native_sample import nearest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked, PINS, sha
from tsr_rc4_full import encode
from tsr_rc8_gt import new_dir, VERSION
from tsr_rc8_review import REAL, road
from tsr_rc8_roads import SPLIT, identity
from tsr_rc8_forward import PANELS, samples

INDEX={"BR":"8f2f149ef84d1909c32c55dae09b2ad3a889d52fc037232ea9ab3a6bdc2ff2cd",
       "TH":"a621a8e15920f35ed8c826666fd3262ecc9e2bed71bd1279c87916e6bad6d4fc"}


def pool(base,v,w,j):
    exclude={k for _,k,_ in samples(base,["site","calibration","native","external"])}
    days=set()
    times=defaultdict(list)
    for path,_,k in map(json.loads,checked(v,"copies.jsonl",PINS["copies.jsonl"]).splitlines()):
        p=Path(path)
        cc=p.parts[1] if len(p.parts)>2 else "ID"
        times[cc].append(float(p.stem))
        exclude.add(k)
    for split in ("train","test"):
        for r in road(base,split):
            times[r["country"]].append(r["time"])
            days.update(identity(r["country"],r["source"],r["time"]))
            exclude.update([r["sha"],r["source_sha"]])
    exclude.update(r["sha"] for r in json.loads(checked(w,"real-training.json",REAL)))
    sources=defaultdict(list)
    for cc,pin in INDEX.items():
        for r in map(json.loads,checked(w,cc+"/index.jsonl",pin).splitlines()):
            if "error" in r:
                continue
            t=r["ns"]/1e9
            if r["split"]!="dev":
                times[cc].append(t)
                days.update(identity(cc,r["path"],t))
                exclude.update([r["sha"],r["packet"]])
                continue
            p=w/cc/"dev"/(r["packet"]+".jpg")
            sources[cc].append((cc,t,r["path"],r["sha"],r["packet"],p))
    split=json.loads(checked(j,"split.json",SPLIT))
    for f in sorted((j/"pool-1").glob("*/sources.jsonl")):
        for r in map(json.loads,f.read_bytes().splitlines()):
            cc,t=r["country"],r["time"]
            if split[r["sha"]]!="dev":
                times[cc].append(t)
                days.update(identity(cc,r["source"],t))
                exclude.update([r["sha"],r["source_sha"]])
                continue
            p=f.parent/(str(r["index"])+".jpg")
            sources["native"].append((cc,t,r["source"],r["sha"],r["source_sha"],p))
    used=defaultdict(list)
    for k in times:
        times[k].sort()
    for kind in sorted(sources):
        taken=0
        for cc,t,path,key,packet,p in sorted(sources[kind],key=lambda a:sha(("background"+a[3]).encode())):
            if (cc=="RO" or key in exclude or packet in exclude or set(identity(cc,path,t))&days
                    or nearest(times[cc],t)<120 or any(abs(t-prev)<45 for prev in used[cc])):
                continue
            used[cc].append(t)
            exclude.update([key,packet])
            yield dict(country=cc,sha=key,path=str(p),source=path,time=t,kind=kind,role="dev")
            taken+=1
            if taken>=100:
                break


def render(base,v,w,j,out):
    entries=list(pool(base,v,w,j))
    print(Counter(r["country"] for r in entries))
    for k in range(0,len(entries),8):
        sheet=Image.new("RGB",(1280,1512))
        d=ImageDraw.Draw(sheet)
        for i,r in enumerate(entries[k:k+8]):
            data=checked(w if r["kind"]!="native" else j,r["path"],r["sha"])
            im=Image.open(io.BytesIO(data))
            if im.size!=(1920,1080):
                raise ValueError("resolution mismatch")
            view=im.convert("RGB").resize((640,360),Image.LANCZOS)
            if view.convert("L").resize((1,1)).getpixel((0,0))<70:
                view=view.point([round(255*(p/255)**.65) for p in range(256)]*3)
            x,y=(i%2)*640,(i//2)*378
            d.text((x+4,y+2),str(k+i)+" "+r["country"],fill="yellow")
            sheet.paste(view,(x,y+18))
        sheet.save(out/("%04d.jpg"%k),quality=94)
    f=out/"sources.jsonl"
    f.write_bytes(b"".join(encode(r) for r in entries))
    print(len(entries),digest(f))


def freeze(base,v,w,j,out,source,pin,decisions):
    entries=list(map(json.loads,checked(source,"sources.jsonl",pin).splitlines()))
    if entries!=list(pool(base,v,w,j)) or len(set(decisions))!=len(decisions) or min(decisions)<0:
        raise ValueError("invalid development selection")
    rows=[]
    for i in sorted(decisions):
        r=entries[i]
        key=r["sha"]
        data=checked(w if r["kind"]!="native" else j,r["path"],key)
        p=out/(key+".jpg")
        with p.open("xb") as f:
            f.write(data)
        rows.append(dict(r,path=str(p),index=i,reviewer="assistant_visual",weak=True,
                         labels=dict(front=[],ad=[],rear=[],ignore=[])))
    if len(rows)<20:
        raise ValueError("insufficient background evidence")
    f=out/"negative.jsonl"
    f.write_bytes(b"".join(encode(r) for r in rows))
    meta=dict(version=VERSION,panels=PANELS,source=pin,review="assistant_visual",
              role="calibration_only",images=digest(f),totals=Counter(r["country"] for r in rows),
              decisions=sorted(decisions),count=len(rows),approved=[],validation_only=True)
    (out/"ready.json").write_bytes(encode(meta))
    print(len(rows),meta["totals"],digest(out/"ready.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("v","w","j","out"):
        p.add_argument(k,type=Path)
    p.add_argument("--src",type=Path)
    p.add_argument("--pin")
    p.add_argument("--ids",type=int,nargs="+")
    a=p.parse_args()
    args=local_root(Path.cwd()),local_root(a.v),local_root(a.w),local_root(a.j),new_dir(a.out)
    if a.src:
        freeze(*args,local_root(a.src),a.pin,a.ids)
    else:
        render(*args)
