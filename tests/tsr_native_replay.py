"""Frozen 2M road replay. AI annotations provide diagnostics only, never a release gate."""
from pathlib import Path
import json
import re
import sys
import os
from datetime import datetime, timezone, timedelta
from collections import Counter

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
import numpy as np
from tsr_acceptance import metric,pairs,score
from tsr_binary import split,load,predict
from tsr_mining import iou
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_native_features import entries,hits,MODELS

PINS={"split.json":"d6818bd0373f3079b392460673e606a1529f6629439ebf6a17a41af0987b53db",
      "chips.json":"baef9ddd7015d89b74e13fa266791b8e17938819ac7601b809c0eb5af6b629d1",
      "weak.json":"a151ae93fdf15e0ec3db77815e8d3be1369e3229f253ab2cef5f62250622aa4e",
      "review.json":"df45f0a3a086accc0bded62a5079bc8c7fee7229cf6dd6183e75ec909d58e49d"}


def data(root,name):
    if digest(root/name)!=PINS[name]:
        raise ValueError("frozen labels or split changed")
    return json.loads((root/name).read_bytes())


def audit(rows):
    seen=set()
    roles={}
    for r,role,path in rows:
        cc=r["country"]
        if role not in ("train","dev","test") or (cc=="RO" and role!="test"):
            raise ValueError("country split")
        ids={r[k] for k in ("sha","source_sha","pixel_sha")}
        if seen & ids or r["margin_s"]<120 or digest(path)!=r["sha"]:
            raise ValueError("leakage or image drift")
        seen.update(ids)
        nominal=re.search(r"/(2026[0-9]{4})",r["source"])[1]
        actual=datetime.fromtimestamp(r["time"],timezone(timedelta(hours=8))).strftime("%Y%m%d")
        for kind,date in (("file",nominal),("clock",actual)):
            if roles.setdefault((cc,kind,date),role)!=role:
                raise ValueError("shared acquisition day")


def assign(rows):
    """Rebuild the pre-inference partition using linked nominal and capture days."""
    split={}
    for cc in sorted({r["country"] for r in rows}):
        groups=[]
        dates={}
        for r in rows:
            if r["country"]!=cc:
                continue
            nominal=re.search(r"/(2026[0-9]{4})",r["source"])[1]
            actual=datetime.fromtimestamp(r["time"],timezone(timedelta(hours=8))).strftime("%Y%m%d")
            dates[r["sha"]]=nominal
            keys={nominal,"clock-"+actual}
            linked=[s for s in groups if keys&s]
            groups=[s for s in groups if s not in linked]+[set.union(keys,*linked)]
        sizes=sorted((sum(d in g for d in dates.values()),sorted(d for d in g if d.isdigit())) for g in groups)
        if cc!="RO" and len(sizes)<3:
            raise ValueError("insufficient independent days")
        for i,(_,days) in enumerate(sizes):
            mode="test" if cc=="RO" or i>=max(2,len(sizes)-2) else ("train" if i else "dev")
            split.update({k:mode for k,d in dates.items() if d in days})
    return split


def vectors(root,key,code):
    return np.load(root/"vectors"/(key+code+".npy"),allow_pickle=False)


def train(root,rows):
    from fit_tsr_binary import fit,tune,stats
    chips=data(root,"chips.json")
    y=data(root,"weak.json")
    samples=[]
    idx=0
    for r,role,path in rows:
        if role=="test":
            continue
        key=r["sha"]
        boxes=hits(root,key,"rc4")
        x=vectors(root,key,"rc4")
        if len(x)!=len(boxes):
            raise ValueError("descriptor alignment")
        for h,vec in zip(boxes,x):
            if chips[idx]!=dict(key=key,box=h["box"],split=role):
                raise ValueError("proposal drift")
            if str(idx) in y:
                samples.append((role,key,vec,y[str(idx)]))
            idx+=1
    if idx!=len(chips) or len(samples)!=len(y):
        raise ValueError("coverage")
    def batch(role):
        groups,x,y=zip(*[(k,x,y) for s,k,x,y in samples if s==role])
        return groups,np.stack(x),np.array(y)
    groups,x,y=batch("train")
    params=fit(x,y,groups)
    _,dx,dy=batch("dev")
    prob=predict(dx,params)
    limits=tune(prob,dy.astype(bool))
    f=root/"native-face.npz"
    with f.open("xb") as stream:
        np.savez(stream,**params,**limits)
    result=dict(version="tsr-native-1.0-rc1",sha=digest(f),models=MODELS,pins=PINS,
                train=len(y),positive=int(sum(y)),dev=len(dy),dev_positive=int(sum(dy)),
                thresholds={k:float(t) for k,t in limits.items()},
                dev_scores={k:stats(dy.astype(bool),prob>=t) for k,t in limits.items()},
                approved=[],validation_only=True)
    (root/"native-fit.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print(result["thresholds"],result["dev_scores"])


def inside(box,areas):
    x,y,u,b=box
    return any(l<=(x+u)/2<=r and t<=(y+b)/2<=v for l,t,r,v in areas)


def assess(labels,raw):
    truth=[dict(box=b) for b in labels["front"]]
    hits=[h for h in raw if not inside(h["box"],labels["ignore"])
          or any(iou(h["box"],g["box"])>=.5 for g in truth)]
    matches=list(pairs(truth,hits,.5))
    missed=[g["box"] for g in truth if not any(g is a for a,_,_ in matches)]
    fp=[h["box"] for h in hits if not any(h is a for _,a,_ in matches)]
    return dict(boxes=[h["box"] for h in hits],matched=len(matches),missed=missed,fp=fp,
                scores=[h["score"] for h in hits],ignored=len(raw)-len(hits),
                ad=sum(inside(b,labels["ad"]) for b in fp),
                rear=sum(inside(b,labels["rear"]) for b in fp))


def summarize(rows,code):
    a=[(r["labels"],r[code]) for r in rows]
    pairs_in=[([dict(box=b) for b in g["front"]],[dict(box=b,score=s) for b,s in zip(h["boxes"],h["scores"])]) for g,h in a]
    res=score(pairs_in)
    tp=sum(bool(h["matched"]) for g,h in a)
    res["localized"]=metric(tp,sum(bool(h["boxes"]) and not h["matched"] for g,h in a),
                            sum(bool(g["front"]) and not h["matched"] for g,h in a))
    res.update(frames=len(a),empty=sum(not g["front"] for g,h in a))
    for key in ("ad","rear"):
        res[key+"_areas"]=sum(len(g[key]) for g,h in a)
        res[key+"_fp"]=sum(h[key] for g,h in a)
    return res


def evaluate(root,rows):
    fit=json.loads((root/"native-fit.json").read_bytes())
    if fit["models"]!=MODELS or fit["pins"]!=PINS:
        raise ValueError("incompatible version")
    params=load(root/"native-face.npz",fit["sha"])
    labels=data(root,"review.json")
    out=[]
    for r,role,path in rows:
        name=r["country"]+str(r["index"])
        if name not in labels:
            continue
        if role!="test":
            raise ValueError("not held out")
        result=dict(name=name,source=r,labels=labels[name])
        for code in MODELS:
            raw=hits(root,r["sha"],code)
            accept,_=split(raw,vectors(root,r["sha"],code),params)
            result[code]=assess(labels[name],[h for h in raw if h["score"]>=.35])
            result[code+"_face"]=assess(labels[name],accept)
        out.append(result)
    if set(labels)!={r["name"] for r in out} or len(out)!=108:
        raise ValueError("incomplete replay")
    summary={}
    for cc in ["INT8","AT","BR","CZ","DE","ID","RU","SK","TH","RO"]:
        subset=[r for r in out if (r["name"][:2]!="RO" if cc=="INT8" else r["name"][:2]==cc)]
        summary[cc]={k:summarize(subset,k) for k in ("rc4","rc5","rc4_face","rc5_face")}
    (root/"native-report.json").write_text(json.dumps(dict(fit=fit,summary=summary,rows=out),allow_nan=False))
    print(summary["INT8"])


if __name__=="__main__":
    root=local_root(Path.cwd())
    data(root,"split.json")
    rows=list(entries(root))
    audit(rows)
    if assign([r for r,_,_ in rows])!=data(root,"split.json"):
        raise ValueError("partition drift")
    if Counter(s for _,s,_ in rows)!={"train":128,"dev":44,"test":252}:
        raise ValueError("unexpected split")
    {"train":train,"evaluate":evaluate}[sys.argv[1]](root,rows)
