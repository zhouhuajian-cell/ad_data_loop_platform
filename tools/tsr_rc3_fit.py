"""Build RC3 only from pinned road frames, visual weak labels, and existing positive XML."""
from collections import Counter
from pathlib import Path
import json
import sys
import cv2
import numpy as np
from tsr_v4_train import read,DINO,SOURCE_PIN,TEST_PIN
from tsr_country import digest
from tsr_training_guard import training_lease
from tsr_v3_mine import free
from tsr_v4_faces import crop, KINDS, evidence
from tsr_rc3_classifier import VERSION,REAR_VERSION,ContextEncoder


def lines(name):
    return [json.loads(s) for s in open(name,encoding="utf8")]


def inputs(v,old):
    if digest(v/"sources.json")!=SOURCE_PIN or digest(v/"holdout-all/test.json")!=TEST_PIN:
        raise ValueError("changed V3 inputs")
    sources=read(v/"sources.json")["selected"]
    traffic={item['sha'] for rows in read(v/"holdout-all/test.json").values() for item in rows}
    traffic.update(read(v/"ro-diagnostic.json"))
    paths=["BR","TH"]
    raw=[r for cc in paths for r in lines(cc+"/index.jsonl")]
    road={r["sha"]:r for r in raw if "error" not in r}
    if len(road)!=sum("error" not in r for r in raw):
        raise ValueError("overlapping road frames")
    overlap={s for s in road if s in sources or s in traffic}
    duplicate={r['sha'] for r in raw if r.get('error','').startswith("duplicate")}
    reserved=set(read(old/"selected.json")) | traffic | overlap | duplicate
    groups={"BR":lines("BR/proposals.jsonl"),"TH":lines("TH/proposals.jsonl"),"archive":lines("real-candidates.jsonl")}
    selection={(r["source"],r["id"]):r for r in read("selected-real.json")}
    if any(r["source"] not in groups for r in selection.values()):
        raise ValueError("unknown review set")
    per_frame=Counter()
    for r in groups["archive"]:
        x,y,u,b=r["box"]
        if r["origin"]!="xml" or min(u-x,b-y)<20 or r["sha"] in reserved:
            continue
        if per_frame[r["sha"]]>=1 or ("archive",r["id"]) in selection:
            continue
        if r["night"] or r["sat"]<.12 or r["dark"]>.55:
            selection["archive",r["id"]]=dict(kind="front",source="archive",id=r["id"])
            per_frame[r["sha"]]+=1
    records=[]
    for (group,i),chosen in sorted(selection.items()):
        row=groups[group][i]
        key=row['sha']
        if i!=row['id']:
            raise ValueError("changed crop ordering")
        if key in reserved:
            continue
        if group in paths:
            meta=road[key]
            subset=meta["split"]
            if subset not in ("train","dev") or row['split']!=subset or meta["day"]!=row["day"]:
                raise ValueError("Brazilian holdout entered fit")
            location=Path(group)/subset/(meta["packet"]+".jpg")
            source=meta["path"]
            night=row["light"]<70
            cc=group
            route=meta["day"]
        else:
            meta=sources[key]
            if meta["split"]!="train" or meta["country"]=="RO":
                raise ValueError("not an overseas training source")
            subset="train"
            source=meta["path"]
            location=v/"raw"/source
            cc=meta["country"]
            night=row["night"]
            route=str(Path(source).parent)
        label=chosen["kind"]
        actual="front" if label=="electronic" else label
        if actual not in KINDS:
            raise ValueError(label)
        if row["origin"]=="xml" and actual!="front":
            raise ValueError("cannot override original XML")
        records.append(dict(sha=key,file=str(location),box=row["box"],label=actual,source=source,
                        origin=row["origin"],split=subset,country=cc,group=route,
                        visual_review="panel" in chosen,night=night,gray=row["sat"]<.12,
                        electronic=label=="electronic",index=i))
    train={r["sha"] for r in records if r["split"]=="train"}
    valid={r["sha"] for r in records if r["split"]=="dev"}
    if train&valid or any(r["sha"] in reserved for r in records):
        raise ValueError("cross-split source")
    for a,b in [("train","dev"),("train","holdout"),("dev","holdout")]:
        if {r["day"] for r in road.values() if r["split"]==a} & {r["day"] for r in road.values() if r["split"]==b}:
            raise ValueError("capture day overlap")
    challenge=read("challenge.json")
    for sample in challenge:
        source=sample.get("country","BR")
        hit=groups[source][sample["id"]]
        if hit["split"]!="holdout" or hit["sha"] in train|valid|duplicate|overlap:
            raise ValueError("challenge contamination")
    Path("real-training.json").write_text(json.dumps(records,ensure_ascii=False))
    Path("excluded-keys.json").write_text(json.dumps(sorted(duplicate|overlap)))
    return records


def encode(records):
    import torch
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(.42)
    net=ContextEncoder(DINO,"cuda")
    cache={}
    if Path("first-fit/real-training.json").is_file():
        previous=read("first-fit/real-training.json")
        features=np.load("first-fit/real-features.npy")
        pins=read("first-fit/fit.json")["source_pins"]
        for name in ["real-training.json","real-features.npy"]:
            if digest(Path("first-fit")/name)!=pins[name]:
                raise ValueError("feature cache drift")
        cache={(r["sha"],tuple(r["box"])):z for r,z in zip(previous,features)}
    values=np.empty((len(records),1920),dtype="f")
    for start in range(0,len(records),24):
        if free()<2500:
            raise RuntimeError("gpu reserve")
        local=[];surround=[]
        missing=[]
        for idx,rec in enumerate(records[start:start+24],start):
            old=cache.get((rec["sha"],tuple(rec["box"])))
            if old is not None:
                values[idx]=old
                continue
            missing.append(idx)
            p=Path(rec['file'])
            if digest(p)!=rec["sha"]:
                raise ValueError("changed source")
            image=cv2.imread(str(p))
            local.append(crop(image,rec["box"]))
            surround.append(crop(image,rec["box"],.48))
        if missing:
            values[missing]=net.encode(local,surround)
        if start%480==0:
            print(start,len(records),free(),flush=True)
    np.save("real-features.npy",values)


def linear(x,y,weights,classes,regularization):
    if set(y)!=set(range(classes)) or not np.isfinite(x).all():
        raise ValueError("incomplete real supervision")
    weights=weights/(np.bincount(y)[y].astype(float)**.7)
    weights/=weights.mean()
    center=np.average(x,axis=0,weights=weights)
    features=np.column_stack((x-center,np.ones(len(x))))
    reg=np.eye(features.shape[1])*regularization
    reg[-1,-1]=0.
    c=np.linalg.solve((features.T*weights)@features+reg,(features.T*weights)@np.eye(classes)[y])
    return dict(mean=center.astype('f'),coef=c.astype('f'))


def train(records):
    vec=np.load("real-features.npy")
    y=np.array([KINDS.index(r["label"]) for r in records])
    mask=np.array([r["split"]=="train" for r in records])
    # Emphasize the target fleet, without allowing it to set the class prior.
    w=np.array([1.6 if r["origin"] in ("BR","TH") else 1. for r in records])
    face=linear(vec[mask],y[mask],w[mask],4,.5)
    rear=linear(vec[mask,:768]/.65,(y[mask]==1).astype(int),w[mask],2,.5)
    np.savez("faces.npz",version=VERSION,kinds=KINDS,**face)
    np.savez("rear.npz",version=REAR_VERSION,**rear)
    logits=evidence(vec,face)
    support=evidence(vec[:,:768]/.65,rear)
    f=logits[:,0]-logits[:,1:].max(1)
    d=support[:,1]-support[:,0]
    result={}
    for i,kind in enumerate(KINDS):
        idx=(y==i)&~mask
        matrix=np.bincount(logits[idx].argmax(1),minlength=4).tolist()
        result[kind]=dict(training=int(sum(mask&(y==i))),dev=int(sum(idx)),by_class=matrix)
        if np.any(idx):
            print(kind,result[kind],np.round(np.percentile(f[idx],[0,5,10,25,50,90,100]),2),
                  np.round(np.percentile(d[idx],[0,10,50,90,100]),2))
    result["source_pins"]={s:digest(Path(s)) for s in ("real-training.json","real-features.npy",
        "selected-real.json","BR/index.jsonl","BR/proposals.jsonl","TH/index.jsonl","TH/proposals.jsonl","challenge.json","real-candidates.jsonl")}
    Path("fit.json").write_text(json.dumps(result,indent=2))
    Path("supervision.json").write_text(json.dumps([dict(sha=r["sha"],kind=r["label"],subset=r["split"]) for r in records]))


if __name__=="__main__":
    from tsr_rc3_local import local_root
    local_root(Path.cwd())
    rows=inputs(Path(sys.argv[1]),Path(sys.argv[2]))
    print(len(rows),Counter((r["split"],r["label"]) for r in rows))
    with training_lease():
        encode(rows)
    train(rows)
