"""Train an isolated frame prior from reviewed labels; boxes are never inferred from them."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from perception_learning import Features, fit, predict
from perception_validation import audit, digest, score
from road_feedback import FEATURES, LABELS, VERSION


def measure(rows, old, new, split):
    # The prior is not the detector. Its scores cannot authorize an actual rollout.
    selected=[dict(r,truth={l:v for l,v in r["truth"].items() if l in LABELS}) for r in rows]
    selected=[r for r in selected if r["truth"]]
    def restrict(pred):
        return {r["sha256"]:{k:pred[r["sha256"]][k] for k in r["truth"]}
                for r in selected if r["split"]==split}
    report=score(selected,restrict(old),restrict(new),dict(classes=list(LABELS)),split)
    return dict(per_class={l:v["all"] for l,v in report["by_label"].items()},
                blocked=report["blocked"],n=report["samples"])


def fit_regions(history, cases, cache):
    """Confirmed absence makes every proposed bump region a valid hard negative."""
    from train_bump_classifier import fit as ridge, metrics
    from bump_classifier import predict as region_scores
    prior=json.loads((history/"train.json").read_bytes())
    with np.load(history/"train.npz",allow_pickle=False) as data:
        keys=list(data["keys"])
        x=data["x"]
    if keys!=[r["key"] for r in prior] or len(keys)!=len(set(keys)) or set(keys)&{r["sha256"] for r in cases}:
        raise ValueError("overlap or misaligned region training inventory")
    y=[r["truth"] for r in prior]
    extra={}
    builds=set()
    for r in cases:
        if r["split"]!="train" or r["truth"].get("减速带")!=0:
            continue
        key=r["sha256"]
        if len(key)!=64 or any(c not in "0123456789abcdef" for c in key):
            raise ValueError("invalid sample digest")
        data=json.loads((cache/(key+".json")).read_bytes())
        if data["key"]!=key:
            raise ValueError("unmatched region feature")
        builds.add(data["build"])
        for hit in data["baseline"]:
            if hit["label"]=="减速带":
                box=",".join(map(str,hit["box"]))
                extra[key,box]=data["roi"][box]
    if not extra or len(builds)!=1:
        raise ValueError("no hard negatives or mixed encoders")
    x=np.vstack([x,list(extra.values())])
    if x.shape[1]!=2304:
        raise ValueError("expected paired SigLIP contexts")
    y=np.array(y+[0]*len(extra))
    region=ridge(x,y)
    region.update(hard_negatives=len(extra),samples=len(y),encoder=builds.pop(),
                  inputs=digest([keys,list(extra),hashlib.sha256(x.tobytes()).hexdigest()]),
                  fit_metrics=metrics(y,region_scores(region,x)))
    return region


def train(reference, cases, vectors, out, region=None):
    extra=[]
    for r in cases:
        if r["split"] not in ("train","holdout") or not set(r["truth"])<=set(LABELS):
            raise ValueError("unexpected split or class")
        extra.append(dict(sha256=r["sha256"],truth=r["truth"],group=r["group"],
                          split="train" if r["split"]=="train" else "test",origin="human"))
    rows=reference+extra
    audit(rows)
    if not any(r["split"]=="test" for r in extra):
        raise ValueError("missing independent inputs")
    # Do not initialize from the live shadow: it may already have seen held-out frames.
    base=fit([r for r in reference if r["split"] in ("train","dev")],vectors)
    model=fit([r for r in rows if r["split"] in ("train","dev")],vectors,base)
    if model["update"]!="incremental" or not model["new_samples"]:
        raise ValueError("no incremental update")
    # Do not move a class boundary using only positive feedback.
    frozen=[]
    for label in LABELS:
        if {r["truth"][label] for r in extra if r["split"]=="train" and label in r["truth"]} != {0,1}:
            frozen.append(label)
            model["heads"][label]=base["heads"][label]
    artifact=dict(version=VERSION,features=FEATURES,reference=digest(base),
                  training=digest([r for r in rows if r["split"]=="train"]),
                  calibration=digest([r for r in rows if r["split"]=="dev"]),
                  heads={k:{f:model["heads"][k][f] for f in ("cut","weights","count")} for k in LABELS})
    artifact["frozen"]=frozen
    if region is not None:
        artifact["region"]=region
    out.mkdir(exist_ok=False,parents=True)
    raw=json.dumps(artifact,sort_keys=True,allow_nan=False,ensure_ascii=False).encode()
    (out/"road.json").write_bytes(raw)
    report=dict(version=VERSION,model_sha256=hashlib.sha256(raw).hexdigest(),
                training_increment=model["new_samples"],eligible=False,scope="frame_prior_only",
                reasons=["full_detector_replay_required","independent_dense_boxes_required"])
    for split in ("regression","test"):
        batch=[r for r in rows if r["split"]==split]
        if batch:
            report[split]=measure(rows,predict(base,batch,vectors),predict(model,batch,vectors),split)
    (out/"scores.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf8")
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("cases",type=Path)
    p.add_argument("index",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--bump-history",type=Path)
    p.add_argument("--region-cache",type=Path)
    args=p.parse_args()
    reference=[json.loads(line) for line in args.manifest.read_text(encoding="utf8").splitlines()]
    cases=json.loads(args.cases.read_bytes())
    indexed=Features(args.index)
    cache={}
    def vectors(rows):
        missing=[r for r in rows if r["sha256"] not in cache]
        if missing:
            data=[r for r in missing if "vector_id" in r]
            if data:
                cache.update((r["sha256"],x) for r,x in zip(data,indexed(data)))
            for r in missing:
                k=r["sha256"]
                if k not in cache:
                    if len(k)!=64 or not all(c in "0123456789abcdef" for c in k):
                        raise ValueError("invalid sample key")
                    cache[k]=np.load(args.cases.parent/(k+".npy"),allow_pickle=False)
        return np.stack([cache[r["sha256"]] for r in rows])
    if not args.bump_history or not args.region_cache:
        p.error("supply --bump-history and --region-cache for the road specialist")
    head=fit_regions(args.bump_history,cases,args.region_cache)
    print(json.dumps(train(reference,cases,vectors,args.out,head),ensure_ascii=False))


if __name__=="__main__":
    main()
