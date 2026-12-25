"""Seal paired review predictions from frozen raw GPU outputs before accepting labels."""
import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import numpy as np
import road_feedback as rf
from perception_objects import LABELS,read_image
from perception_validation import digest,metrics


def read(f):
    return json.loads(f.read_bytes())


def normalized(hits,w,h):
    result={k:[] for k in rf.LABELS}
    for hit in hits:
        x,y,u,v=hit["box"]
        box=[max(0,x/w),max(0,y/h),min(1,u/w),min(1,v/h)]
        if not (0<=box[0]<box[2]<=1 and 0<=box[1]<box[3]<=1):
            raise ValueError("invalid prediction box")
        result[hit["label"]].append(box)
    return result


def order(r):
    source,ref=r["path"].split("/.ad-ref-v1/")
    return source,int(ref.split("/")[1])


def replay(root,out):
    model=rf.load(root/"rc3/road.json",read(root/"rc3/scores.json")["model_sha256"])
    jobs=read(root/"cases.json")
    independent=read(root/"blind100.json")
    batches={"independent":independent,"diagnostic":[r for r in jobs if r["split"]=="holdout"],
             "training":[r for r in jobs if r["split"]=="train"]}
    if len({r["sha256"] for r in jobs+independent})!=len(jobs)+len(independent):
        raise ValueError("duplicate frame")
    groups=set()
    out.mkdir(exist_ok=False)
    frames=out/"frames"
    frames.mkdir()
    items=[]
    for split,rows in batches.items():
        group_ids={r["group"] for r in rows}
        if group_ids & groups:
            raise ValueError("recording group leakage")
        groups.update(group_ids)
        history=rf.RepeatedRegion()
        for r in sorted(rows,key=order):
            key=r["sha256"]
            raw,im,_=read_image(r["path"])
            if hashlib.sha256(raw).hexdigest()!=key:
                raise ValueError("source changed")
            data=read(root/"gpu"/(key+".json"))
            if data["key"]!=key or data["build"]!=model["region"]["encoder"]:
                raise ValueError("incompatible GPU output")
            (frames/(key+".jpg")).write_bytes(raw)
            original=data["baseline"]
            hits=deepcopy(original)
            hits+=rf.verify_extra(data["props"],data["scores"],list(LABELS),len(LABELS)+11,model,data["vector"])
            rf.apply_regions(model,hits,[data["roi"][",".join(map(str,h["box"]))] for h in rf.region_targets(hits)])
            support=rf.positive(model,data["vector"],rf.BUMP)
            hits=[h for h in hits if h["label"]!=rf.BUMP or h.get("scale")!="local-rubber"
                  or rf.retain_bump(h,history.repeated(r["path"],im,h["box"]),support)]
            items.append(dict(sha256=key,width=im.width,height=im.height,group=r["group"],split=split,
                              baseline=normalized(original,*im.size),candidate=normalized(hits,*im.size)))
            if len(items)%20==0:print("replayed",len(items),flush=True)
    manifest=dict(version=rf.VERSION,model=read(root/"rc3/scores.json")["model_sha256"],
                  baseline=model["region"]["encoder"],labels=list(rf.LABELS),items=items)
    payload=json.dumps(manifest,ensure_ascii=False,allow_nan=False).encode()
    (out/"manifest.json").write_bytes(payload)
    print("sealed",hashlib.sha256(payload).hexdigest(),flush=True)
    labels={r["sha256"]:r["truth"] for r in jobs}
    report={}
    for split in ("training","diagnostic"):
        report[split]={}
        for label in rf.LABELS:
            selected=[r for r in items if r["split"]==split and label in labels[r["sha256"]]]
            def evaluate(side):
                counts=Counter((labels[r["sha256"]][label],int(bool(r[side][label]))) for r in selected)
                return metrics([counts[k] for k in ((1,1),(0,1),(1,0),(0,0))])
            report[split][label]={side:evaluate(side) for side in ("baseline","candidate")}
    (out/"diagnostic.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    print(report)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("out",type=Path)
    args=parser.parse_args()
    replay(args.root,args.out)
