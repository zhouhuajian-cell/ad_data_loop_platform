"""Calibrate the existing proposal ranker by coarse detector category, never by country."""
from pathlib import Path
import json
import argparse
import numpy as np

if __package__:
    from .tsr_acceptance import score, pairs
    from .tsr_country import digest
    from .tsr_mining import CLASSES
    from .tsr_rc3_local import local_root
    from .tsr_rc4_tiles import PINS, checked
    from . import tsr_rc4_rerank as ranker
else:
    from tsr_acceptance import score, pairs
    from tsr_country import digest
    from tsr_mining import CLASSES
    from tsr_rc3_local import local_root
    from tsr_rc4_tiles import PINS, checked
    import tsr_rc4_rerank as ranker

VERSION="tsr-conditional-cut-1"
BASE="328af3b87f5ca407ef12fd31979cf7e8dbc4e55693a95f04f348f08288b60389"
RAW="170b4efcb50518aa5c1b761da6a2e6df3dd2c16527f35cdc240a462853b03d8e"


def select(hits,policy):
    if policy["version"]!=VERSION or policy["parent"]!=BASE:
        raise ValueError("ranker mismatch")
    if not 0<=policy["fallback"]<=1 or not set(policy["cuts"])<=set(CLASSES) or not all(
            0<=s<=1 for s in policy["cuts"].values()):
        raise ValueError("invalid operating point")
    groups=([],[])
    for h in hits:
        if h["rerank_version"]!=ranker.VERSION or h["tsr_class"] not in CLASSES or not 0<=h["score"]<=1:
            raise ValueError("invalid rank output")
        passed=h["score"]>=policy["cuts"].get(h["tsr_class"],policy["fallback"])
        groups[int(not passed)].append(dict(h,needs_review=not passed,decision="front" if passed else "review",
                                            priority=passed,validation_only=True))
    return groups


def calibrate(examples,default):
    # Targets here are physical signs at IoU .50. The predicted group is not a fine-class truth.
    buckets={k:[] for k in CLASSES}
    for gt,hits in examples:
        correct={id(h) for _,h,_ in pairs(gt,hits,.5)}
        for h in hits:
            buckets[h["tsr_class"]].append((h["score"],id(h) in correct))
    cuts={}
    counts={}
    for name,rows in buckets.items():
        n=sum(t for _,t in rows)
        counts[name]=[n,len(rows)-n]
        if n<20 or len(rows)-n<10:
            continue
        s,y=map(np.array,zip(*rows))
        grid=np.unique(np.r_[s,default])
        def stats(t):
            keep=s>=t
            return int(y[keep].sum()),int((~y[keep]).sum())
        tp,fp=stats(default)
        if not tp:
            continue
        best=(0,0,0,default)
        for candidate in grid:
            threshold=default+(candidate-default)*len(rows)/(len(rows)+64.)
            a,b=stats(threshold)
            if a<tp or a*fp<tp*b:
                continue
            # Reduce false positives or recover missed positives without losing either rate.
            objective=(a-tp+fp-b,fp-b,-abs(threshold-default),float(threshold))
            best=max(best,objective)
        if best[0]>0:
            cuts[name]=best[-1]
    policy=dict(version=VERSION,parent=BASE,fallback=float(default),cuts=cuts,support=counts,
                diagnostic_only=True,approved=[])
    before=ranker._counts((gt,[h for h in hits if h["score"]>=default]) for gt,hits in examples)
    def evaluate():
        return ranker._counts((gt,select(hits,policy)[0]) for gt,hits in examples)
    policy["before"]=before
    trial=evaluate()
    if any(trial[k][m] is None or trial[k][m]<before[k][m] for k in ("box","frame") for m in "pr"):
        policy.update(rejected_cuts=cuts,cuts={})
    policy["after"]=evaluate()
    return policy


def fit(root,out):
    base=root/"rank-44"
    features=root/"pro-features"
    frozen=json.loads(checked(base,"frozen.json",BASE))
    meta=json.loads(checked(features,"info.json",frozen["training"]))
    if digest(base/"rank.npz")!=frozen["head"] or digest(Path(ranker.__file__))!=frozen["learner"]:
        raise ValueError("rank model changed")
    if digest(features/"roi.npy")!=meta["matrix"] or meta["source"]["source"]!=PINS:
        raise ValueError("different training set")
    with np.load(base/"rank.npz",allow_pickle=False) as z:
        params=dict(z)
    rows=list(map(json.loads,checked(features,"rows.jsonl",meta["rows"]).splitlines()))
    tr,dev=ranker._holdout(rows)
    if tr!=set(params["train_groups"]) or dev!=set(params["dev_groups"]) or dev&tr:
        raise ValueError("development groups changed")
    x=np.load(features/"roi.npy",allow_pickle=False)
    kept,review=ranker.split_rows(rows,x,params)
    examples=[(r["gt"],a+b) for r,a,b in zip(rows,kept,review) if r["group"] in dev]
    policy=calibrate(examples,float(params["threshold"]))
    if policy["before"]!=frozen["dev_metrics"]["selected"]:
        raise ValueError("development baseline drift")
    policy.update(development_frames=len(examples),test=PINS["holdout-all/test.json"],code=digest(Path(__file__)))
    pin=out/"frozen.json"
    with pin.open("x") as f:
        json.dump(policy,f,sort_keys=True,allow_nan=False)
    print("frozen",digest(pin),policy["cuts"],flush=True)
    return policy


def replay(v,root,out):
    policy=json.loads((out/"frozen.json").read_bytes())
    if digest(Path(__file__))!=policy["code"]:
        raise ValueError("code drift")
    test=json.loads(checked(v,"holdout-all/test.json",policy["test"]))
    before=json.loads((root/"rank-44/ranked.json").read_bytes())
    rows=list(map(json.loads,checked(root/"rank-44","predictions.jsonl",RAW).splitlines()))
    lookup={r["sha"]:r for r in rows}
    keys=[r["sha"] for items in test.values() for r in items]
    if set(keys)!=set(lookup) or len(keys)!=len(rows) or len(keys)!=len(lookup):
        raise ValueError("incomplete test split")
    output=dict(identity=digest(out/"frozen.json"),test=policy["test"],diagnostic_only=True,approved=[],countries={})
    joint=[]
    def summarize(cc,records):
        base=score([(g,a) for g,a,b in records])
        if any(base[k]!=before["countries"][cc]["ranked"][k] for k in ("iou50","frame")):
            raise ValueError("unaligned replay")
        new=score([(g,b) for g,a,b in records])
        return dict(before=base,after=new,regressions=[k+"."+m for k in ("iou50","frame","iou75","iou85")
                    for m in "pr" if new[k][m] is None or base[k][m] is None or new[k][m]<base[k][m]])
    if __package__:
        from .perception_engine import calibrated_signs
    else:
        from perception_engine import calibrated_signs
    for cc,items in test.items():
        records=[]
        for entry in items:
            r=lookup[entry["sha"]]
            if r["cc"]!=cc or len(r["auto"])+len(r["review"])!=len(r["hits"]):
                raise ValueError("invalid proposal coverage")
            auto,_=calibrated_signs(r["auto"]+r["review"],policy)
            records.append((entry["objects"],r["auto"],auto))
        output["countries"][cc]=summarize(cc,records)
        if cc!="RO":
            joint.extend(records)
    output["countries"]["INT8"]=summarize("INT8",joint)
    with (out/"report.json").open("x") as f:
        json.dump(output,f,indent=2,allow_nan=False)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("v3","rc4","output"):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    if a.output.name in ("",".",".."):
        raise ValueError("fresh output required")
    out=local_root(a.output.parent)/a.output.name
    out.mkdir()
    fit(local_root(a.rc4),out)
    replay(local_root(a.v3),local_root(a.rc4),out)
