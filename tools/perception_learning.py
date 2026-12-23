"""Versioned shadow retrieval heads. Refit on corrections, update on additions."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import tempfile
import time

import numpy as np
from perception_validation import audit, digest, read_json, score

VERSION = "review-heads-1"


def normalize(x):
    x=np.asarray(x,dtype=np.float64)
    if x.ndim!=2 or not np.isfinite(x).all():
        raise ValueError("invalid features")
    norms=np.linalg.norm(x,axis=1,keepdims=True)
    if np.any(norms<1e-9):
        raise ValueError("invalid features")
    return x/norms


def fit(rows, features, previous=None):
    """Keep class sums and membership hashes, never individual visual features."""
    audit(rows)
    training=[r for r in rows if r["split"]=="train"]
    membership={r["sha256"]:digest(r["truth"]) for r in training}
    previous=previous or {}
    extend=bool(previous) and all(membership.get(k)==v for k,v in previous["members"].items())
    heads={}
    if extend:
        for name,h in previous["heads"].items():
            heads[name]=dict(count=list(h["count"]),sums=np.array(h["sums"],dtype=float))
    new=[r for r in training if not extend or r["sha256"] not in previous["members"]]
    for offset in range(0,len(new),32):
        part=new[offset:offset+32]
        x=normalize(features(part))
        if len(x)!=len(part):
            raise ValueError("feature count mismatch")
        for row,z in zip(part,x):
            for label,y in row["truth"].items():
                if label not in heads:
                    heads[label]=dict(count=[0,0],sums=np.zeros((2,len(z))))
                h=heads[label]
                h["count"][y]+=1
                h["sums"][y]+=z
    for h in heads.values():
        h["sums"]=h["sums"].tolist()
        h["state"]="insufficient_samples"
        if min(h["count"])>=4:
            negative,positive=normalize(h["sums"])
            h.update(weights=(positive-negative).tolist(),state="needs_validation")
    dev=[r for r in rows if r["split"]=="dev"]
    if dev:
        x=normalize(features(dev))
        if len(x)!=len(dev):
            raise ValueError("validation count mismatch")
        for label,h in heads.items():
            if "weights" not in h:
                continue
            selected=[i for i,r in enumerate(dev) if label in r["truth"]]
            y=np.array([dev[i]["truth"][label] for i in selected])
            if min(int(y.sum()),len(y)-int(y.sum()))<2:
                continue
            values=x[selected]@h["weights"]
            order=np.argsort(-values,kind="stable")
            tp=y[order].cumsum()
            f1=2*tp/(np.arange(1,len(y)+1)+y.sum())
            ends=np.r_[np.diff(values[order])!=0,True]
            h.update(cut=float(values[order[np.argmax(f1*ends)]]),state="shadow")
    return dict(version=VERSION,members=membership,heads=heads,
                update="incremental" if extend else "rebuild",new_samples=len(new))


def predict(model, rows, features):
    x=normalize(features(rows))
    if len(x)!=len(rows):
        raise ValueError("incomplete inference")
    return {r["sha256"]:{k:int(z@model["heads"][k]["weights"]>=model["heads"][k]["cut"])
                        for k in r["truth"]} for r,z in zip(rows,x)}


def disagreements(bundle, embeddings, predictions, labels):
    """Return separate review suggestions. Do not mutate business hits or scores."""
    if len(embeddings)!=len(predictions):
        raise ValueError("misaligned review batch")
    x=normalize(embeddings)
    output=[[] for _ in predictions]
    for name,h in bundle["heads"].items():
        if name not in labels or h["state"]!="shadow":
            continue
        for i,margin in enumerate(x@h["weights"]-h["cut"]):
            detected=any(hit["label"]==name for hit in predictions[i])
            if detected!=bool(margin>=0):
                output[i].append(dict(label=name,detected=detected,margin=round(float(margin),6),
                                      reason="possible_fp" if detected else "possible_fn"))
    return output


def mine(model,rows,features):
    """Rank unlabelled review candidates without treating disagreements as truth."""
    output=[]
    for start in range(0,len(rows),32):
        part=rows[start:start+32]
        if any(r["split"]!="pool" or r["sha256"] in model["members"] or
               any(type(x) is not int or x not in (0,1) for x in r["predictions"].values()) for r in part):
            raise ValueError("review pool overlaps training or evaluation")
        hits=[[dict(label=k) for k,v in r["predictions"].items() if v] for r in part]
        ideas=disagreements(model,features(part),hits,set(model["heads"]))
        for row,items in zip(part,ideas):
            for item in items:
                if item["label"] in row["predictions"]:
                    output.append(dict(item,sha256=row["sha256"],group=row["group"]))
    return sorted(output,key=lambda item:-abs(item["margin"]))


class Features:
    def __init__(self,index=None):
        self.index=self.model=None
        if index:
            import faiss
            self.index=faiss.read_index(str(index))
            if self.index.d!=1152 or self.index.ntotal!=105830:
                raise ValueError("unsupported Mapillary index")

    def __call__(self,rows):
        import hashlib
        result=[None]*len(rows)
        indexed=[i for i,r in enumerate(rows) if "vector_id" in r]
        if indexed:
            ids=np.array([rows[i]["vector_id"] for i in indexed],dtype=np.int64)
            if self.index is None or ids.min()<0 or ids.max()>=self.index.ntotal:
                raise ValueError("unavailable index")
            for i,v in zip(indexed,self.index.reconstruct_batch(ids)):
                result[i]=v
        direct=[i for i,v in enumerate(result) if v is None]
        if direct:
            import perception_engine as engine
            if not engine.core.service_endpoint():
                raise RuntimeError("new reviews require isolated encoder service")
            if self.model is None:
                self.model=engine.ObjectEncoder({})
            for start in range(0,len(direct),6):
                batch=direct[start:start+6]
                images=[]
                for i in batch:
                    data,im,_=engine.read_image(rows[i]["path"])
                    if hashlib.sha256(data).hexdigest()!=rows[i]["sha256"]:
                        raise ValueError("review source changed")
                    images.append(im)
                for i,v in zip(batch,self.model.features(images).cpu().numpy()):
                    result[i]=v
        return np.stack(result)


def atomic(path,value):
    with tempfile.NamedTemporaryFile("w",dir=path.parent,encoding="utf8",delete=False) as f:
        json.dump(value,f,ensure_ascii=False,allow_nan=False,sort_keys=True)
    os.replace(f.name,path)


def cycle(rows, features, root, identity, hard=()):
    audit(rows)
    root.mkdir(exist_ok=True,parents=True)
    fingerprint=digest([VERSION,identity,rows,hard])
    current=root/"shadow.json"
    prior=read_json(current) if current.exists() else {}
    if prior.get("inputs")==fingerprint:
        return prior
    key=digest([fingerprint,prior.get("id")])
    old=None
    if prior.get("identity")==identity:
        old=read_json(root/prior["id"]/"model.json")
        if digest(old)!=prior["model_sha256"]:
            raise ValueError("prior model changed")
    model=fit(rows,features,old)
    # A failed update may provide accumulators, but must never lower the reference.
    anchor=prior.get("anchor") if old else None
    reference=None
    if anchor:
        reference=read_json(root/anchor["id"]/"model.json")
        if digest(reference)!=anchor["sha256"]:
            raise ValueError("frozen reference changed")
    active=[k for k,h in model["heads"].items() if h["state"]=="shadow"]
    results={}
    for split in ("dev","regression"):
        samples=[r for r in rows if r["split"]==split]
        if not samples:
            continue
        requested=set().union(*(set(r["truth"]) for r in samples))
        if not requested.issubset(active) or not reference or any(
                reference["heads"].get(k,{}).get("state")!="shadow" for k in requested):
            results[split]=dict(eligible=False,blocked=["missing_baseline_or_candidate"])
            continue
        # This loop evaluates shadow retrieval only. Deployment requires the
        # separately pinned full detector/scene suite and provenance policy.
        x=features(samples)
        before=predict(reference,samples,lambda _:x)
        after=predict(model,samples,lambda _:x)
        results[split]=score(rows,before,after,dict(classes=sorted(requested)),split)
    folder=root/key
    folder.mkdir(exist_ok=True)
    if anchor is None and active:
        anchor=dict(id=key,sha256=digest(model))
    summary=dict(id=key,inputs=fingerprint,model_sha256=digest(model),identity=identity,parent=prior.get("id"),
                 anchor=anchor,
                 mode="shadow",update=model["update"],new_samples=model["new_samples"],
                 counts=dict(Counter(r["split"] for r in rows)),active=sorted(active),
                 difficult=len(hard),reports={k:v["blocked"] for k,v in results.items()},
                 status="blocked" if not results or any(v["blocked"] for v in results.values()) else "review")
    inventory=[{k:v for k,v in r.items() if k not in ("path","vector_id")} for r in rows if r["split"]!="test"]
    for name,value in (("model",model),("inventory",inventory),("reports",results),
                       ("difficult",list(hard)),("run",summary)):
        atomic(folder/(name+".json"),value)
    atomic(current,summary)
    return summary


def main():
    import fcntl
    import perception_pipeline as core
    from perception_feedback import collect
    p=argparse.ArgumentParser()
    p.add_argument("--manifest", type=Path,required=True)
    p.add_argument("--index",type=Path)
    p.add_argument("--reviews",type=Path)
    p.add_argument("--reserve",type=Path,help="JSON array of frozen evaluation frame digests")
    p.add_argument("--pool", type=Path, help="unlabelled JSONL with production predictions for review")
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--watch",type=int,default=0,help="poll interval in seconds")
    args=p.parse_args()
    if args.watch<0:
        p.error("negative interval")
    args.out.mkdir(parents=True,exist_ok=True)
    lock=open(args.out/"learning.lock","a")
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    features=Features(args.index)
    identity=digest([core.release_id(),core.model_identity(args.index) if args.index else None])
    while True:
        rows=[json.loads(line) for line in args.manifest.read_text(encoding="utf8").splitlines() if line.strip()]
        reserved=set(read_json(args.reserve)) if args.reserve else set()
        if any(r["sha256"] in reserved and r["split"] in ("train","dev") for r in rows):
            raise ValueError("reserved sample in training or calibration")
        hard=[]
        if args.reviews:
            extra,hard=collect(args.reviews,reserved|{r["sha256"] for r in rows if r["split"]!="train"})
            # Explicit new decisions override provisional training annotations.
            updates={r["sha256"]:r for r in extra}
            for row in rows:
                if row["sha256"] in updates:
                    row["truth"].update(updates.pop(row["sha256"])["truth"])
            rows.extend(updates.values())
        result=cycle(rows,features,args.out,identity,hard)
        if args.pool:
            pool=[json.loads(line) for line in args.pool.read_text(encoding="utf8").splitlines() if line.strip()]
            used={r["sha256"] for r in rows}|reserved
            if any(r["sha256"] in used for r in pool):
                raise ValueError("review pool overlaps a reserved frame")
            folder=args.out/result["id"]
            target=folder/("review-pool-"+digest(pool)+".json")
            if not target.exists():
                model=read_json(folder/"model.json")
                if digest(model)!=result["model_sha256"]:
                    raise ValueError("changed model")
                atomic(target,mine(model,pool,features))
        print(json.dumps(result,ensure_ascii=False),flush=True)
        if not args.watch:
            break
        time.sleep(args.watch)


if __name__=="__main__":
    main()
