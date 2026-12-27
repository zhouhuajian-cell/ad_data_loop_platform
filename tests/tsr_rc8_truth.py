"""Freeze blind annotations without reading predictions. AI review cannot authorize deployment."""
import argparse
from collections import Counter,defaultdict
from pathlib import Path
import json
import numpy as np
import cv2
from tsr_rc4_tiles import checked
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc8_gt import VERSION, new_dir
from tsr_rc8_review import road, POOL, TEST

KEYS = ("front","ad","rear","ignore")
SHEET = "593f0e59037230986f11639cc1f99ef3ed51bc95ccedba033237e705c5eb0c6d"


def annotated(records, corrections, pool):
    ref = {r["name"]:{k:[] for k in KEYS} for r in pool}
    if set(corrections)-{str(i) for i in range(len(records))}:
        raise ValueError("unknown object")
    for i,r in enumerate(records):
        values = ref[r["name"]]
        x, y, s = r["view"]
        if str(i) not in corrections:
            values[r["kind"]].append(r["box"])
            continue
        for op in corrections[str(i)].split(","):
            if op in ("i","a","b"):
                values[dict(i="ignore",a="ad",b="rear")[op]].append(r["box"])
            elif op.startswith("f"):
                box = [round((x if j%2==0 else y)+int(p)*s/48) for j,p in enumerate(op[1:].split())]
                a,b,c,d = box
                if not (0<=a<c<=1920 and 0<=b<d<=1080):
                    raise ValueError((i,box))
                values["front"].append(box)
            else:
                raise ValueError(op)
    return ref


def signature(im):
    small = cv2.resize(im,(96,54),interpolation=cv2.INTER_AREA)[4:44,2:-2].astype(np.float32)
    smooth = cv2.GaussianBlur(small,(3,3),0)
    gradient = cv2.Sobel(smooth,cv2.CV_32F,1,0)
    return small.ravel(), gradient.ravel()


def unit(x):
    centered=x-x.mean(axis=1,keepdims=True)
    return centered/np.maximum(np.linalg.norm(centered,axis=1,keepdims=True),1e-5)


def duplicate_pairs(rows, descriptors):
    intensity,edge = (np.stack(items) for items in zip(*descriptors))
    a,b=unit(intensity),unit(edge)
    s=(a@a.T + b@b.T)/2
    pairs=[]
    for i,j in zip(*np.where(np.tril(s,k=-1)>=.945)):
        if rows[i]["country"]!=rows[j]["country"]:
            continue
        pairs.append(dict(first=rows[j]["sha"],second=rows[i]["sha"],similarity=round(float(s[i,j]),5)))
    return pairs


def freeze(base, dest):
    cv2.setNumThreads(1)
    pool = road(base,"test")
    training = road(base,"train")
    corrections = json.loads((base/"visual-corrections.json").read_bytes())
    raw = json.loads(checked(base,"blindqa/chips.json",SHEET))
    labels = annotated(raw,corrections,pool)
    a = {r["sha"] for r in training}
    b = {r["sha"] for r in pool}
    if len(a)!=1165 or len(b)!=603 or a&b:
        raise ValueError("data drift")
    features=[]
    for r in training+pool:
        data=checked(base,r["path"],r["sha"])
        im=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_REDUCED_GRAYSCALE_4)
        features.append(signature(im))
    pairs = duplicate_pairs(training+pool,features)
    # Test images always take precedence. Never discard a hard frame based on its prediction.
    banned = {p["first"] for p in pairs if p["first"] in a and p["second"] in b}
    repeated = {p["second"] for p in pairs if p["first"] in b and p["second"] in b}
    counts=defaultdict(Counter)
    for r in pool:
        ref=labels[r["name"]]
        bad=[0,0,1920,1080] in ref["ignore"]
        r.update(labels=ref,usable=not bad,repeat=r["sha"] in repeated)
        c=counts[r["country"]]
        c["total"]+=1
        if bad:
            c["unreadable"]+=1
            continue
        if r["repeat"]:
            c["repeat"]+=1
            continue
        c["unique"]+=1
        c["empty"]+=int(not ref["front"])
        c["positive"]+=int(bool(ref["front"]))
        for k in KEYS:
            c[k]+=len(ref[k])
    data=dest/"blind.json"
    data.write_text(json.dumps(pool,sort_keys=True))
    (dest/"similarity.json").write_text(json.dumps(pairs))
    report=dict(version=VERSION,pool=POOL,test=TEST,coordinates=SHEET,corrections=digest(base/"visual-corrections.json"),
                code=digest(Path(__file__)),blind=digest(data),similarity=digest(dest/"similarity.json"),
                blocked_train=sorted(banned),counts=counts,review="assistant_visual",approved=[],validation_only=True)
    (dest/"lock.json").write_text(json.dumps(report,sort_keys=True,indent=2))
    print(counts)
    print("cross-frame train blocks",len(banned),"pin",digest(dest/"lock.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    a=p.parse_args()
    freeze(local_root(Path.cwd()),new_dir(a.out))
