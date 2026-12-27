"""Blind cross-vehicle TSR check. Only the source reader has to walk the read-only shares."""
import argparse
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone
import json
import os
from pathlib import Path
import re
import struct
import time

import cv2
import numpy as np

from tsr_native_sample import BASE,EU,VEHICLES,nearest,candidates,extract,sha
from tsr_rc3_local import local_root
from tsr_rc4_full import encode
from tsr_rc4_tiles import checked,PINS
from tsr_rc8_roads import SPLIT
from tsr_rc8_review import road
from tsr_rc8_gt import new_dir
from tsr_country import digest

VERSION="tsr-fleet-blind-1.0"
SCRIPT=Path(__file__).resolve()
NATIONAL=("BG","FR","GR","HR","HU","IT","SI")
FLEET={"TH":"HS5002","BR":"EX5-001","RU":"E5-001","ID":"GS4-002"}
CAP={**{cc:192 for cc in FLEET},"DE":96,"RO":120,"AT":64,"CZ":32,"SK":40,
     **{cc:96 for cc in NATIONAL}}
SEED="blind-vehicle-dec27-v1"
TZ=timezone(timedelta(hours=8))
BUFFER=120
MIN_DISTANCE=45
TEST_BLOCKS=("train","dev")


def vehicle(cc):
    if cc not in CAP:
        raise ValueError("unregistered source")
    return FLEET.get(cc,"LYNK01-001")


def region(cc):
    return (VEHICLES[cc].parent if cc in ("RU","BR","ID") else
            VEHICLES["TH"] if cc=="TH" else EU/cc)


def day_of(t):
    if not 1767196800<=t<1798732800:
        return ""
    return datetime.fromtimestamp(t,TZ).strftime("%Y%m%d")


def folder(path):
    m=re.search(r"/(2026[01]\d[0-3]\d)(?:/|-|$)",str(path))
    if not m:
        raise ValueError("unknown collection date")
    return m[1]


def capture(path):
    path=Path(path)
    if path.suffix.lower()==".jpg":
        path=path.parent
    return path.stem.lower().replace("-","_")


def root_inputs(base,v,w,j):
    # All reference reads except paths explicitly designated as mount sources are local.
    for p in (base,v,w,j):
        if local_root(p)!=p:
            raise ValueError("unexpected reference archive")
    for path,_,key in map(json.loads,checked(v,"copies.jsonl",PINS["copies.jsonl"]).splitlines()):
        name=Path(path).with_suffix(".jpg")
        cc=name.parts[1] if len(name.parts)>2 else "ID"
        yield dict(cc=cc,time=float(name.stem),sha=key,path=str(v/"raw"/name),role="prior_gt")
    for cc,rows in json.loads(checked(v,"holdout-all/test.json",PINS["holdout-all/test.json"])).items():
        for r in rows:
            yield dict(cc=cc,time=0,sha=r["sha"],path=str(v/"holdout-all"/(r["sha"]+".jpg")),role="public")
    for key,row in json.loads((v/"ro-diagnostic.json").read_bytes()).items():
        src=Path(row["path"])
        m=re.search(r"_(\d{13})_13_",src.name)
        if not m or EU/"RO" not in src.parents:
            raise ValueError("historical RO mismatch")
        yield dict(cc="RO",time=int(m[1])/1000,sha=key,path=str(src),source=str(src),role="prior_ro")
    pins=json.loads((w/"fit.json").read_bytes())["source_pins"]
    for cc in ("BR","TH"):
        key=cc+"/index.jsonl"
        for r in map(json.loads,checked(w,key,pins[key]).splitlines()):
            if "error" in r:
                continue
            path=w/cc/r["split"]/(r["packet"]+".jpg")
            yield dict(cc=cc,time=r["ns"]/1e9,sha=r["sha"],path=str(path),packet=r["packet"],
                       source=r["path"],role=r["split"])
    split=json.loads(checked(j,"split.json",SPLIT))
    for f in sorted((j/"pool-1").glob("*/sources.jsonl")):
        for r in map(json.loads,f.read_bytes().splitlines()):
            yield dict(cc=r["country"],time=r["time"],sha=r["sha"],pixel=r["pixel_sha"],
                       path=str(f.parent/(str(r["index"])+".jpg")),packet=r["source_sha"],
                       source=r["source"],role=split[r["sha"]])
    for split in ("train","test"):
        for r in road(base,split):
            yield dict(cc=r["country"],time=r["time"],sha=r["sha"],pixel=r["pixel_sha"],
                       path=r["path"],packet=r["source_sha"],source=r["source"],role=split)


def protect(records):
    seen=set()
    clocks=defaultdict(list)
    inputs=set()
    active=set()
    gt_dates=set()
    previous=set()
    invalid=Counter()
    for r in records:
        car=vehicle(r["cc"])
        seen.update(r[k] for k in ("sha","packet","pixel") if k in r)
        stamp=r["time"]
        if r["role"]=="public":
            continue
        dt=day_of(stamp)
        if not dt:
            invalid[r["cc"]]+=1
        else:
            clocks[car].append(stamp)
        if r["role"]=="prior_gt":
            if dt:
                gt_dates.add((car,dt))
            continue
        key=capture(r["source"])
        inputs.add((car,key))
        for d in {dt,folder(r["source"])}-{""}:
            previous.add((car,d))
            if r["role"] in TEST_BLOCKS:
                active.add((car,d))
    for c in clocks:
        clocks[c].sort()
    return seen,clocks,inputs,active,gt_dates,previous,invalid


def verified(path,root):
    """Check mount flags and resolved path before opening any original."""
    if (path.is_symlink() or root.resolve(strict=True) not in path.resolve(strict=True).parents
            or not os.statvfs(path).f_flag&os.ST_RDONLY):
        raise ValueError("unverified mount or path")


def dates(root,cc,level=0):
    if level>2:
        return
    for d in sorted(root.iterdir()):
        if d.is_symlink() or not d.is_dir():
            continue
        if re.fullmatch(r"2026\d{4}",d.name) or cc=="RU" and re.fullmatch(r"2026110[1-38]-.+",d.name):
            verified(d,region(cc))
            yield d
        elif re.fullmatch(r"2026|[01]?\d",d.name):
            yield from dates(d,cc,level+1)


def key_hash(p):
    return sha((SEED+str(p)).encode())


def sources(paths,exhaust):
    stack=[(p,iter(candidates(p))) for p in sorted(paths,key=key_hash)]
    while stack:
        day,it=stack.pop(0)
        p=next(it,None)
        if p is None:
            exhaust.append(str(day))
            continue
        stack.append((day,it))
        yield day,p


def sample(base,v,w,j,out,ccs):
    if not os.statvfs(BASE).f_flag&os.ST_RDONLY:
        raise RuntimeError("read-only network mount required")
    cv2.setNumThreads(1)
    historical=list(root_inputs(base,v,w,j))
    seen,clocks,inputs,active,gt_dates,prior,invalid=protect(historical)
    clock_new=defaultdict(list)
    print("historical",len(historical),"unreliable_timestamps",dict(invalid),flush=True)
    summary={}
    for cc in ccs:
        root=region(cc)
        car=vehicle(cc)
        verified(root,BASE)
        dest=new_dir(out/cc)
        n=0
        start=time.monotonic()
        timeline=clocks[car]
        days=list(dates(root,cc))
        permitted=[d for d in days if (car,folder(d)) not in active]
        extra=[d for d in permitted if (car,folder(d)) not in prior|gt_dates]
        secondary=[d for d in permitted if d not in extra]
        stats=Counter()
        exhausted=[]
        target=CAP[cc]*2
        with (dest/"raw.jsonl").open("xb") as log:
            for pool in (extra,secondary):
                for day,src in sources(pool,exhausted):
                    if n>=target or stats["opened"]>=target*7 or stats["examined"]>=target*120:
                        break
                    stats["examined"]+=1
                    pathstr=str(src).lower()
                    if "8m" in pathstr or "2m" not in pathstr or src.is_symlink():
                        stats["sensor"]+=1
                        continue
                    cap=capture(src)
                    if (car,cap) in inputs:
                        stats["known_file"]+=1
                        continue
                    verified(src,root)
                    stats["opened"]+=1
                    try:
                        path,t,frame,im,packet=extract(src)
                    except (OSError,ValueError,RuntimeError,struct.error,cv2.error):
                        stats["invalid_stream"]+=1
                        continue
                    verified(path,root)
                    dt=day_of(t)
                    if not dt or im is None or im.shape!=(1080,1920,3):
                        stats["invalid_metadata"]+=1
                        continue
                    ids={(car,dt),(car,folder(day))}
                    if ids&active:
                        stats["active"]+=1
                        continue
                    gap=nearest(timeline,t)
                    if gap<BUFFER or any(abs(t-a)<MIN_DISTANCE for a in clock_new[car]):
                        stats["time"]+=1
                        continue
                    if path.suffix.lower()==".jpg":
                        data=path.read_bytes()
                        if sha(data)!=packet:
                            raise RuntimeError("JPEG changed")
                    else:
                        ok,buf=cv2.imencode(".jpg",im,[cv2.IMWRITE_JPEG_QUALITY,96])
                        if not ok:
                            raise ValueError("JPEG conversion failed")
                        data=buf.tobytes()
                    key=sha(data)
                    px=sha(cv2.resize(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),(64,36),interpolation=cv2.INTER_AREA).tobytes())
                    if {key,packet,px}&seen:
                        stats["duplicate"]+=1
                        continue
                    seen.update((key,packet,px))
                    inputs.add((car,cap))
                    clock_new[car].append(t)
                    output=dest/(str(n)+".jpg")
                    with output.open("xb") as image:
                        image.write(data)
                    light=float(cv2.cvtColor(im[270:900:8,::8],cv2.COLOR_BGR2GRAY).mean())
                    rec=dict(country=cc,vehicle=car,folder=folder(day),day=dt,source=str(path),time=t,
                             frame=frame,sha=key,key=cap,packet=packet,pixel=px,path=str(output),index=n,
                             role="test",gap=round(gap,3),brightness=round(light,2),gt_day=bool(ids & gt_dates),
                             prior_day=bool(ids&prior),novel_country=cc in NATIONAL)
                    log.write(encode(rec))
                    n+=1
                    stats["decoded"]+=1
                    if n%100==0:
                        log.flush()
                        print(cc,n,stats["opened"],flush=True)
        manifest=dict(count=n,checked=digest(dest/"raw.jsonl"),counts=stats,
                      available=len(days),eligible=len(permitted),new=len(extra),exhausted=len(exhausted))
        summary[cc]=manifest
        print(cc,n,stats,"elapsed",round(time.monotonic()-start,1),flush=True)
    stamp=dict(version=VERSION,seed=SEED,counts=summary,role="test",approved=[],script=digest(SCRIPT),
               scope=dict(prior=len(historical),invalid=invalid,references=sha(encode(historical))))
    (out/"captured.json").write_bytes(encode(stamp))
    print(digest(out/"captured.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("base","v","w","j","out"):
        p.add_argument(k,type=Path)
    p.add_argument("--countries",nargs="+",choices=tuple(CAP))
    a=p.parse_args()
    sample(*[local_root(root) for root in (a.base,a.v,a.w,a.j)],new_dir(a.out),a.countries or list(CAP))
