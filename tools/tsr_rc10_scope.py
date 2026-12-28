"""RC10. Frozen front-only definition and train-only acquisition/event index."""
import json
import os
import math
from pathlib import Path
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from tsr_country import digest
from tsr_rc4_tiles import checked
from tsr_rc4_full import parse,encode
from tsr_rc8_forward import PANELS, samples
from tsr_rc8_gt import new_dir
from tsr_rc8_data import verify,blockers
from tsr_rc8_chain import DATA
from tsr_mining import iou

VERSION="front-sign-rc10.1"
HOME=Path(__file__).resolve().parent.parent
ROOT=HOME.parent
B=ROOT/"tsr-recovery-rc8-20261227"
V=ROOT/"v3-ro-20261226"
W=ROOT/"v4-rc3-20261226"
F=ROOT/"tsr-fleet-eval-20261227/photos/lock1"
FLEET="eeee19229d396bcd7fa19d8503a87cd4333c144aa3c68c3435d3762b5e64faa8"
MT=Path("/mnt/Data_Platform/zhj_datamining/Oversea_data_test/MTSD_Tsr/mtsd_fully/annotations")
RULE=dict(positive="visible front traffic sign including regulatory, warning, guide, supplementary and variable message panels",
          negative=["advertisement","rear","vehicle decal","traffic lamp","paint","plain barrier"],
          undecided="ambiguous, dummy, exterior, barrier or unclear face requires separate adjudication",
          keep_hard=["occluded","out-of-frame","night","small"],legacy="all original boxes, no exclusions",
          acceptance="per-country box, presence and localized frame P/R > 0.90, no regression, full human GT required",
          match="one-to-one descending score, IoU >= 0.50",release=False)


def require(ok,why):
    if not ok:
        raise ValueError(why)


def local():
    require(HOME.resolve()==HOME and HOME.stat().st_dev==Path("/data").stat().st_dev,"unsafe output")
    for d in (B,V,W,F,Path("/mnt")):
        require(d.resolve()==d and os.statvfs(d).f_flag & os.ST_RDONLY,"missing read-only scope")


def held():
    info=json.loads(checked(F,"lock.json",FLEET))
    rows=list(map(json.loads,checked(F,"sample.jsonl",info["manifest"]).splitlines()))
    require(len(rows)==1760,"incomplete fleet")
    return blockers(V,W,B)|{r["sha"] for r in rows}


def scope(dest):
    from tsr_rc4_tiles import PINS
    require(os.statvfs(MT).f_flag & os.ST_RDONLY,"unsafe share")
    test=json.loads(checked(V,"holdout-all/test.json",PINS["holdout-all/test.json"]))
    table={r["sha"]:r for cc in test for r in test[cc]}
    refs=list(map(json.loads,checked(B/"panels1","external.jsonl",
        json.loads(checked(B/"panels1","panels.json",PANELS))["panels"]["external"]).splitlines()))
    counts=defaultdict(Counter)
    def tag(g):
        item=table[g["sha"]]
        key=item["key"]
        path=(MT/key[0]/(key+".json")).resolve(strict=True)
        require(MT in path.parents,"annotation escape")
        doc=json.loads(path.read_bytes())
        boxes=[[obj["bbox"][k] for k in ("xmin","ymin","xmax","ymax")] for obj in doc["objects"]]
        require(not doc["ispano"] and boxes==g["labels"]["front"] and all(obj["label"]==r["code"]
            for obj,r in zip(doc["objects"],item["objects"])),"source mismatch")
        review=[]
        for box,obj in zip(boxes,doc["objects"]):
            flags=sorted(k for k,val in obj["properties"].items() if val)
            pending=bool(set(flags)&{"ambiguous","barrier","dummy","exterior"})
            review.append(dict(box=box,flags=flags,role="adjudicate" if pending else "front_reference"))
        return dict(sha=g["sha"],country=g["country"],objects=review)
    target=dest/"external.jsonl"
    with ThreadPoolExecutor(4) as pool,target.open("xb") as out:
        for row in pool.map(tag,refs):
            c=counts[row["country"]]
            c["frames"]+=1
            c.update(o["role"] for o in row["objects"])
            out.write(encode(row))
    require(len(refs)==len(table)==1468,"external size")
    return dict(policy=RULE,panels=PANELS,external=digest(target),counts=counts)


def describe(row):
    import cv2
    raw=checked(V/"raw",row["path"],row["sha"])
    im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_REDUCED_GRAYSCALE_8)
    h,w=im.shape
    tiny=cv2.resize(im[h//5:4*h//5],(80,32),interpolation=cv2.INTER_AREA).astype(np.int16)
    xml=checked(V/"raw",Path(row["path"]).with_suffix(".xml"),row["xml_sha"])
    boxes,_=parse(xml,(w*8,h*8))
    return tiny,boxes


def similar(a,b):
    if len(a[1])!=len(b[1]) or np.abs(a[0]-b[0]).mean()>15:
        return False
    unused=list(b[1])
    for box in a[1]:
        candidates=[(iou(box[1:],x[1:]),i) for i,x in enumerate(unused) if box[0]==x[0]]
        overlap,j=max(candidates,default=(0,-1))
        if overlap<.5:
            return False
        unused.pop(j)
    return True


def group(dest):
    import cv2
    cv2.setNumThreads(1)
    rows,_,_=verify(B/"dataset01",DATA)
    blocked=held()
    buckets=defaultdict(dict)
    reserved={Path(r["path"]).parent for r in rows if r["split"]=="val"}
    for r in rows:
        if r["kind"]=="negative" or r["split"]!="train":
            continue
        path=Path(r["path"])
        require(r["country"]!="RO" and r["sha"] not in blocked and path.parent not in reserved,"GT overlap")
        buckets[path.parent][r["sha"]]=r
    counts=defaultdict(Counter)
    index=dest/"events.jsonl"
    num=0
    with ThreadPoolExecutor(3) as pool,index.open("xb") as out:
        for folder,source in sorted(buckets.items()):
            ordered=sorted(source.values(),key=lambda r:float(Path(r["path"]).stem))
            anchor=None
            previous=None
            for row,features in zip(ordered,pool.map(describe,ordered)):
                now=float(Path(row["path"]).stem)
                require(math.isfinite(now),"timestamp")
                c=counts[row["country"]]
                if previous is None or now-previous>3 or now-start>12:
                    event=row["sha"]
                    start=now
                    anchor=None
                    c["events"]+=1
                if anchor is None or now-at>1 or not similar(anchor,features):
                    leader=row["sha"]
                    anchor=features
                    at=now
                    c["representatives"]+=1
                c["sources"]+=1
                out.write(encode(dict(sha=row["sha"],country=row["country"],route=str(folder),
                                      time=now,event=event,leader=leader)))
                previous=now
                num+=1
                if num%5000==0:
                    print(num,flush=True)
    require(num==49313,"reference count")
    return dict(data=DATA,events=digest(index),groups=counts,folders=len(buckets),fleet=FLEET)


if __name__=="__main__":
    import sys
    local()
    fn={"scope":scope,"group":group}[sys.argv[1]]
    dest=new_dir(HOME/sys.argv[2])
    result=fn(dest)
    result.update(version=VERSION,script=digest(Path(__file__)),validation_only=True,approved=[])
    (dest/"ready.json").write_bytes(encode(result))
    print(result)
