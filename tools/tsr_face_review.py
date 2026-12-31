"""Versioned, reversible box-level triage for one existing review job."""
from collections import Counter
from contextlib import closing
from pathlib import Path
import argparse
import hashlib
import json
import os
import sqlite3
import tempfile

import numpy as np

LABELS=("front","back","ad","junk")
VERSION="tsr-faces-1.0-rc1"


def fit(features, labels):
    x=np.asarray(features,dtype=np.float32)
    if set(labels)!=set(LABELS):
        raise ValueError("incomplete face evidence")
    y=np.eye(len(LABELS))[[LABELS.index(k) for k in labels]]
    mean=x.mean(0)
    centered=x-mean
    bias=y.mean(0)
    coef=centered.T@np.linalg.solve(centered@centered.T+.05*np.eye(len(x)),y-bias)
    return mean,coef.astype(np.float32),bias


def decision(scores,meta):
    front,back,ad,junk=scores
    x,y,r,b,sat,brightness,bar=meta
    if bar:
        return "artifact"
    if back>.48 and back>max(ad,junk) and sat<.23:
        return "back_suspect"
    if ad>.55 and ad>front and ad>junk:
        return "ad"
    if junk>.63 and junk>front:
        return "junk"
    if max(back,ad,junk)>.37 or front<.44:
        return "unclear"
    return "front"


def key(row):
    boxes=[h["box"] for h in row["hits"]]
    return row["sha256"]+":"+hashlib.sha256(json.dumps(boxes,separators=(",",":")).encode()).hexdigest()


def atomic(path,obj):
    payload=json.dumps(obj,ensure_ascii=False,allow_nan=False,separators=(",",":"))
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf8",dir=path.parent,delete=False) as f:
        f.write(payload)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)


def apply(folder,labels_file,review_dir,*,publish=False):
    folder=Path(folder)
    rows=json.loads((folder/"rows.json").read_bytes())
    labels=json.loads(labels_file.read_bytes())
    signed=hashlib.sha256(labels_file.read_bytes()).hexdigest()
    if labels["job"]!=folder.name:
        raise ValueError("wrong calibration job")
    records={}
    with closing(sqlite3.connect((folder/"sign-faces.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        binding=db.execute("SELECT payload FROM meta WHERE name='binding'").fetchone()[0]
        if json.loads(binding)[0]!=folder.name:
            raise ValueError("changed face evidence")
        for token,boxes,raw in db.execute("SELECT id,boxes,vectors FROM evidence"):
            boxes=json.loads(boxes)
            vectors=np.frombuffer(raw,np.float16).reshape(len(boxes),1152)
            records[token]=(boxes,vectors)
    training=labels["train"]
    examples=[records[s["key"]][1][s["index"]] for s in training]
    mean,coef,bias=fit(examples,[s["kind"] for s in training])
    flags={}
    by_key={(s["key"],s["index"]):s["kind"] for s in training+labels.get("checks",[])}
    counts=Counter()
    pool=[]
    decisions=[]
    for row in rows:
        token=key(row)
        if token not in records:
            continue
        regions,x=records[token]
        if len(regions)!=len(row["hits"]):
            raise ValueError("changed candidate list")
        scores=(x.astype(np.float32)-mean)@coef+bias
        groups=[]
        for j,(region,score) in enumerate(zip(regions,scores)):
            group=by_key.get((token,j),decision(score,region))
            if group not in (*LABELS,"artifact","back_suspect","unclear"):
                raise ValueError("unknown triage class")
            if region[-1]:
                group="artifact"
            groups.append(group)
            counts[group]+=1
            if group!="front":
                decisions.append(dict(key=token,index=j,group=group,scores=score.round(3).tolist()))
        flags[token]=groups
        if "back" in groups:
            # Keep mixed-frame neighbors as protected regions. No replacement authorization.
            pool.append(dict(path=row["path"],sha256=row["sha256"],width=row["width"],height=row["height"],
                             boxes=[dict(box=regions[i][:4],source_index=i,label="Other",subtype="back")
                                    for i,k in enumerate(groups) if k=="back"],
                             protected=[regions[i][:4] for i,k in enumerate(groups) if k!="back"]))
    review_dir.mkdir(parents=True,exist_ok=True)
    revision=dict(version=VERSION,job=folder.name,labels_sha256=signed,
                  code=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  evidence=hashlib.sha256(binding.encode()).hexdigest())
    atomic(review_dir/"triage.json",decisions)
    print(dict(counts),len(flags),len(pool))
    if not publish:
        return
    if len(flags)!=len(rows) or len(rows)!=len(records):
        raise ValueError("incomplete face review")
    if len({r["sha256"] for r in rows})!=len(rows):
        raise ValueError("duplicate source")
    if not pool:
        raise ValueError("no verified backs")
    pool_id="RO_BACK_"+folder.name+"_"+signed[:12]
    pool_root=folder.parent.parent/"clean_pools"
    pool_root.mkdir(exist_ok=True)
    atomic(pool_root/(pool_id+".json"),dict(pool_id=pool_id,country="RO",source_job=folder.name,
           items=pool,count=len(pool),review_only=True,revision=revision))
    atomic(folder/"face-review.json",dict(revision=revision,counts=counts,groups=flags,pool_id=pool_id))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("folder","labels_file","review_dir"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--publish",action="store_true")
    apply(**vars(parser.parse_args()))
