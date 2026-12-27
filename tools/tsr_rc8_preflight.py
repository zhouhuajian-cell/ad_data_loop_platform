"""Check every input against its sealed contents and planned number of exposures, on CPU."""
from collections import Counter, defaultdict
import argparse
import io
import json
import math
import os
from pathlib import Path
from PIL import Image
import numpy as np

from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import CLASSES
from tsr_rc4_full import encode
from tsr_rc8_data import verify
from tsr_rc8_gt import new_dir, VERSION
from tsr_rc8_stage import raw_pair

SCRIPT = Path(__file__).resolve()


def inspect(r, raw, targets, size=1536):
    if len(targets.splitlines()) != r["boxes"] or (not targets) != (r["kind"]=="negative"):
        raise ValueError("wrong annotation count")
    with Image.open(io.BytesIO(raw)) as image:
        w,h=image.size
        if image.format!="JPEG" or image.getexif().get(274,1) not in (1,0):
            raise ValueError("unexpected codec or orientation")
    if not raw.endswith(b"\xff\xd9") or min(w,h)<10:
        raise ValueError("incomplete JPEG")
    factor=size/max(w,h)
    stats=Counter()
    risk=0
    seen=set()
    for line in targets.splitlines():
        k,x,y,u,v=map(float,line.split())
        if (not all(map(math.isfinite,(k,x,y,u,v))) or k!=int(k) or not 0<=k<len(CLASSES)
                or not (0<=x<=1 and 0<=y<=1 and 0<u<=1 and 0<v<=1)
                or min(x-u/2,y-v/2,1-x-u/2,1-y-v/2)<-1e-5):
            raise ValueError("invalid bounding box")
        seen.add((k,x,y,u,v))
        stats["class_"+str(int(k))]+=1
        a,b=w*u*factor,h*v*factor
        risk+=int(min(a,b)<=2.01 or max(a/b,b/a)>=99.9)
        for threshold in (4,8,16,32):
            if min(a,b)<threshold:
                stats["under_"+str(threshold)]+=1
    stats["duplicate_boxes"]=len(targets.splitlines())-len(seen)
    stats["affine_risk"]=risk
    stats["risk_all"]=int(bool(targets) and risk==r["boxes"])
    stats["negatives"]=int(not targets)
    stats["frames"]=1
    stats["boxes"]=r["boxes"]
    return stats


def run(folder, pin, out):
    import cv2
    cv2.setNumThreads(1)
    rows,plan,stamp=verify(folder,pin)
    seen=Counter(s for p in plan for s in p)
    counts=defaultdict(Counter)
    totals=defaultdict(Counter)
    observations=defaultdict(Counter)
    for n,r in enumerate(rows,1):
        raw,targets=raw_pair(folder,r)
        try:
            stats=inspect(r,raw,targets)
            im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_REDUCED_GRAYSCALE_8)
            if im is None or not im.size:
                raise ValueError("cannot decode pixels")
        except ValueError as exc:
            raise ValueError("invalid training item "+r["name"]) from exc
        split=r["split"]
        count=seen[r["name"]]
        if not ((split=="train" and 1<=count<=4) or (split=="val" and count==0)):
            raise ValueError("exposure or leakage")
        counts[split+"/"+r["country"]].update(stats)
        totals[split].update(stats)
        if count:
            observations[r["country"]]["exposures"]+=count
            observations[r["country"]]["boxes"]+=count*r["boxes"]
            observations[r["country"]]["negative"]+=count*stats["negatives"]
        if n%5000==0:
            print(n,len(rows),flush=True)
    if (sum(s["exposures"] for s in observations.values())!=98304 or totals["train"]["frames"]!=70922
            or totals["train"]["boxes"]!=258529 or totals["val"]["frames"]!=8260
            or totals["val"]["boxes"]!=49284):
        raise ValueError("coverage changed")
    meta=dict(version=VERSION,source=digest(SCRIPT),data=pin,counts=counts,totals=totals,
              schedule=stamp["plan"],planned=observations,approved=[],validation_only=True)
    (out/"checked.json").write_bytes(encode(meta))
    print(dict(totals),digest(out/"checked.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("data",type=Path)
    p.add_argument("pin")
    p.add_argument("out",type=Path)
    a=p.parse_args()
    if os.environ.get("CUDA_VISIBLE_DEVICES")!="":
        raise RuntimeError("CPU-only")
    run(local_root(a.data),a.pin,new_dir(a.out))
