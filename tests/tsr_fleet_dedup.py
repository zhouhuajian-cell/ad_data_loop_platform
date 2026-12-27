"""Separate consented archive inputs and reject near repeats before seeing model output."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import json
import os

import cv2
import numpy as np

from tsr_fleet_sample import (VERSION, CAP, BUFFER, MIN_DISTANCE, SEED, EU, SCRIPT as CAPTURE,
    root_inputs, protect, vehicle, day_of, region, folder, capture, key_hash, verified)
from tsr_country import digest
from tsr_native_sample import nearest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked,sha
from tsr_rc4_full import encode
from tsr_rc8_gt import new_dir

CUTOFF=.94
SCRIPT=Path(__file__).resolve()


def thumbnail(raw):
    im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_REDUCED_GRAYSCALE_8)
    if im is None or min(im.shape)<10:
        raise ValueError("invalid JPEG")
    return cv2.resize(im,(64,36),interpolation=cv2.INTER_AREA)[3:30,2:-2]


def signature(images):
    x=images.astype(np.float32)
    edge=np.stack([cv2.Sobel(cv2.GaussianBlur(row,(3,3),0),cv2.CV_32F,1,0) for row in x])
    def unit(a):
        a=a.reshape(len(x),-1)
        a=a-a.mean(axis=1,keepdims=True)
        return a/np.maximum(1e-7,np.linalg.norm(a,axis=1,keepdims=True))
    return np.concatenate([unit(x),unit(edge)],axis=1)*np.float32(.5**.5)


def reference(base,v,w,j,out):
    catalog=list(root_inputs(base,v,w,j))
    summary=Counter()
    f=out/"reference.npy"
    a=np.lib.format.open_memmap(f,mode="w+",dtype=np.uint8,shape=(len(catalog),27,60))
    cache={}
    for i,r in enumerate(catalog):
        p=Path(r["path"])
        key=r["sha"]
        if key in cache:
            a[i]=a[cache[key]]
        else:
            if r["role"]=="prior_ro":
                verified(p,EU/"RO")
                data=p.read_bytes()
                if sha(data)!=key:
                    raise ValueError("previous source changed")
            else:
                d=next(root for root in (base,v,w,j) if root in p.parents)
                data=checked(d,p,key)
            a[i]=thumbnail(data)
            cache[key]=i
        summary[r["role"]]+=1
        if (i+1)%5000==0:
            print("reference",i+1,len(catalog),flush=True)
            a.flush()
    a.flush()
    del a
    stamp=dict(version=VERSION,script=digest(SCRIPT),refs=sha(encode(catalog)),rows=len(catalog),
               thumbnails=digest(f),summary=summary,unique=len(cache))
    (out/"verified.json").write_bytes(encode(stamp))
    print(stamp,flush=True)


def cohort(r):
    if r["gt_day"]:
        return "gt_day_separate_capture"
    if r["prior_day"]:
        return "prior_holdout_date"
    return "fresh_date"


def ordered(rows):
    """Randomize within date, then spread visits evenly across distinct acquisition dates."""
    dates=defaultdict(list)
    for r in rows:
        dates[r["day"]].append(r)
    for group in dates.values():
        group.sort(key=lambda r:key_hash(r["sha"]))
    while dates:
        for k in sorted(list(dates),key=key_hash):
            yield dates[k].pop()
            if not dates[k]:
                del dates[k]


def validate(rows,historical):
    seen,clocks,inputs,active,gt_dates,prior,_=protect(historical)
    stamps=defaultdict(list)
    for r in rows:
        cc,car,t=r["country"],r["vehicle"],r["time"]
        keys={r[k] for k in ("sha","pixel","packet")}
        path=Path(r["source"])
        ids={(car,r["day"]),(car,r["folder"])}
        if (r["role"]!="test" or keys&seen or vehicle(cc)!=car or
                region(cc) not in path.parents or ".." in path.parts or "8m" in str(path).lower() or
                "2m" not in str(path).lower() or folder(path)!=r["folder"] or day_of(t)!=r["day"]
                or capture(path)!=r["key"] or (car,r["key"]) in inputs or active&ids
                or bool(ids & gt_dates)!=r["gt_day"] or bool(ids & prior)!=r["prior_day"]
                or nearest(clocks[car],t)<BUFFER or abs(nearest(clocks[car],t)-r["gap"])>.001
                or any(abs(t-u)<MIN_DISTANCE for u in stamps[car])):
            raise ValueError("source or time overlap")
        seen.update(keys)
        inputs.add((car,r["key"]))
        stamps[car].append(t)


def freeze(base,v,w,j,out,photos,ref):
    prior=list(root_inputs(base,v,w,j))
    prep=json.loads((ref/"verified.json").read_bytes())
    index=json.loads((photos/"captured.json").read_bytes())
    origin=sha(encode(prior))
    if (prep["script"]!=digest(SCRIPT) or prep["refs"]!=origin or index["scope"]["references"]!=origin
            or prep["version"]!=VERSION or index["version"]!=VERSION or set(index["counts"])!=set(CAP)
            or index["script"]!=digest(CAPTURE) or index["seed"]!=SEED or index["role"]!="test"
            or index["approved"] or digest(ref/"reference.npy")!=prep["thumbnails"]):
        raise ValueError("frozen archive mismatch")
    history=np.load(ref/"reference.npy",mmap_mode="r",allow_pickle=False)
    if len(history)!=len(prior):
        raise ValueError("reference mismatch")
    rows=[]
    for cc in CAP:
        stats=index["counts"][cc]
        values=list(map(json.loads,checked(photos,cc+"/raw.jsonl",stats["checked"]).splitlines()))
        if (len(values)!=stats["count"] or any(r["country"]!=cc or r["index"]!=i
                for i,r in enumerate(values))):
            raise ValueError("source manifest mismatch")
        rows.extend(ordered(values))
    validate(rows,prior)
    fresh=np.stack([thumbnail(checked(photos,r["path"],r["sha"])) for r in rows])
    vectors=signature(fresh)
    best=np.full(len(rows),-1,dtype=np.float32)
    idx=np.zeros(len(rows),dtype=np.int64)
    for k in range(0,len(history),2048):
        overlap=vectors@signature(history[k:k+2048]).T
        this=overlap.max(axis=1)
        mask=this>best
        idx[mask]=k+overlap[mask].argmax(axis=1)
        best[mask]=this[mask]
        if k%10240==0:
            print("duplicate check",k,len(history),flush=True)
    same=vectors@vectors.T
    selected=[]
    detail=[]
    count=defaultdict(Counter)
    with (out/"sample.jsonl").open("xb") as log:
        for i,r in enumerate(rows):
            cc=r["country"]
            stats=count[cc]
            stats["eligible"]+=1
            data=dict(sha=r["sha"],country=cc,reference=prior[idx[i]]["sha"],
                      reference_similarity=round(float(best[i]),6))
            if best[i]>=CUTOFF:
                stats["archive_repeat"]+=1
                reason="archive_repeat"
            elif selected and max(same[i,selected])>=CUTOFF:
                stats["near_repeat"]+=1
                reason="near_repeat"
            elif stats["frozen"]>=CAP[cc]:
                stats["reserve"]+=1
                reason="reserve"
            else:
                reason="frozen"
                name=cc+str(stats["frozen"])
                stats["frozen"]+=1
                stats[cohort(r)]+=1
                stats["dim"]+=int(r["brightness"]<60)
                selected.append(i)
                log.write(encode(dict(r,name=name,cohort=cohort(r),closest=data["reference_similarity"])))
            detail.append(dict(data,outcome=reason))
    (out/"exclusions.jsonl").write_bytes(b"".join(encode(r) for r in detail))
    kept=[rows[i] for i in selected]
    if not kept or set(vehicle(r["country"]) for r in kept)!=set(map(vehicle,CAP)):
        raise ValueError("incomplete car coverage")
    manifest=dict(version=VERSION,seed=SEED,role="test",validation_only=True,approved=[],frames=len(kept),
            days=len({(r["vehicle"],r["day"]) for r in kept}),counts=dict(count),cap=CAP,
            vehicles=Counter(r["vehicle"] for r in kept),cohorts=Counter(map(cohort,kept)),
            origin=origin,reference=digest(ref/"verified.json"),capture=digest(photos/"captured.json"),
            manifest=digest(out/"sample.jsonl"),exclusions=digest(out/"exclusions.jsonl"),
            cutoff=CUTOFF,code=digest(SCRIPT),largest=float(best[selected].max()))
    (out/"lock.json").write_bytes(encode(manifest))
    print("locked",manifest["frames"],manifest["vehicles"],manifest["cohorts"],digest(out/"lock.json"))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=("reference","freeze"))
    for k in ("base","v","w","j","out"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--photos",type=Path)
    parser.add_argument("--ref",type=Path)
    a=parser.parse_args()
    if os.environ.get("CUDA_VISIBLE_DEVICES")!="":
        raise RuntimeError("CPU-only")
    cv2.setNumThreads(1)
    args=tuple(map(local_root,(a.base,a.v,a.w,a.j)))+(new_dir(a.out),)
    if a.mode=="reference":
        reference(*args)
    else:
        freeze(*args,local_root(a.photos),local_root(a.ref))
