"""Source-group-isolated experimental sign/non-sign classifier."""
import argparse
import json
from pathlib import Path
from collections import Counter
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked
from tsr_country import digest
from tsr_acceptance import metric
from tsr_binary import VERSION,features,predict

DATA="966da952467bcae67692c2f9393b6fe6ea7d2d657f373015ff4d648ec52e5103"
TEST="8a5020a7a8df58e3bc3ab6f0b615cc1023f903a5ba04b8625142a934a5113af7"


def fit(x,y,groups):
    if set(y)!={0,1} or len(y)!=len(x) or len(y)!=len(groups):
        raise ValueError("missing positive or negative data")
    # Reduce the influence of near-identical captures. Train a single binary margin.
    counts=Counter(groups)
    weights=np.array([1/np.sqrt(counts[g]) for g in groups])
    weights/=np.bincount(y,weights=weights)[y]
    weights*=len(y)/2
    xx=features(x).astype(float)
    def fun(w):
        z=xx@w[:-1]+w[-1]
        residual=(expit(z)-y)*weights
        return float(weights@(np.logaddexp(0,z)-y*z)+.125*w[:-1]@w[:-1]),np.r_[xx.T@residual+.25*w[:-1],residual.sum()]
    result=minimize(fun,np.zeros(769),jac=True,method="L-BFGS-B",options={"maxiter":500,"ftol":1e-10})
    if not result.success:
        raise RuntimeError(result.message)
    return dict(weights=result.x,version=np.array(VERSION))


def stats(y,ok):
    return metric(int(sum(y & ok)),int(sum((~y)&ok)),int(sum(y&(~ok))))


def tune(z,y):
    if not np.isfinite(z).all() or set(y)!={False,True}:
        raise ValueError("incomplete binary calibration")
    options=[(float(t),stats(y,z>=t)) for t in np.unique(z)]
    cut,_=max(options,key=lambda p:(min(p[1]["p"],p[1]["r"]),p[1]["p"]+p[1]["r"]))
    low=max((t for t,s in options if t<=cut and s["r"]>=.98),default=0.)
    # Conservative tail. Require actual support; disable rescue if the development set is insufficient.
    high=min((t for t,s in options if t>=cut and s["p"]>=.95 and s["tp"]>=20),default=1.)
    return dict(low=np.array(low),cut=np.array(cut),high=np.array(high))


def train(root,out):
    pins=json.loads(checked(root,"fit.json",DATA))["source_pins"]
    data=json.loads(checked(root,"real-training.json",pins["real-training.json"]))
    if digest(root/"real-features.npy")!=pins["real-features.npy"]:
        raise ValueError("feature drift")
    x=np.load(root/"real-features.npy",allow_pickle=False)[:,:768]
    train=np.array([r["split"]=="train" for r in data])
    dev=np.array([r["split"]=="dev" for r in data])
    if (not (dev|train).all() or len(data)!=len(x)
            or any(r["label"] not in ("front","ad","rear","junk") for r in data)):
        raise ValueError("unexpected labels")
    for k in ("group","sha"):
        if {r[k] for r in data if r["split"]=="train"}&{r[k] for r in data if r["split"]=="dev"}:
            raise ValueError("fit/development overlap")
    y=np.array([r["label"]=="front" for r in data])
    params=fit(x[train],y[train].astype(int),[r["group"] for r in data if r["split"]=="train"])
    z=predict(x[dev],params)
    cuts=tune(z,y[dev])
    file=out/"face.npz"
    np.savez(file,**params,**cuts)
    pin=dict(version=VERSION,model=digest(file),data=DATA,validation_only=True,approved=[],
             train=int(sum(train)),dev=int(sum(dev)),positive=int(sum(train&y)),negative=int(sum(train&~y)),
             thresholds={k:float(t) for k,t in cuts.items()},dev_results={k:stats(y[dev],z>=t) for k,t in cuts.items()})
    (out/"frozen.json").write_text(json.dumps(pin,indent=2,allow_nan=False))
    return data,dict(params,**cuts)


def evaluate(root,out,data,params):
    # Training regions were archived with exactly these per-proposal DINO descriptors.
    held=json.loads(checked(root,"challenge-result.json",TEST))["rows"]
    known={r["sha"] for r in data}
    groups={r["group"] for r in data}
    pins=json.loads(checked(root,"fit.json",DATA))["source_pins"]
    results={}
    for cc in ("BR","TH"):
        folder=root/cc
        rows=list(map(json.loads,checked(root,cc+"/proposals.jsonl",pins[cc+"/proposals.jsonl"]).splitlines()))
        files=sorted(folder.glob("vectors-*.npy"))
        vectors=np.concatenate([np.load(f,allow_pickle=False) for f in files])
        if len(vectors)!=len(rows) or any(r["id"]!=i for i,r in enumerate(rows)):
            raise ValueError("proposal mismatch")
        index={(r["sha"],tuple(r["box"])):r for r in rows if r["split"]=="holdout"}
        samples=[s for s in held if s["country"]==cc]
        regions=[index[s["sha"],tuple(s["box"])] for s in samples]
        if any(s["sha"] in known or s["day"] in groups or r["day"]!=s["day"] for s,r in zip(samples,regions)):
            raise ValueError("external overlap")
        z=predict(vectors[[r["id"] for r in regions]],params)
        y=np.array([r["weak"]=="front" for r in samples])
        accept=z>=params["cut"]
        results[cc]=dict(n=len(samples),old=stats(y,np.array([r["rc3"]=="front" for r in samples])),
                         binary=stats(y,accept),remaining={label:int(sum(bool(k) and s["weak"]==label for k,s in zip(accept,samples)))
                            for label in ("front","ad","rear")},features={f.name:digest(f) for f in files})
    (out/"challenge.json").write_text(json.dumps(dict(weak_labels=True,approved=[],results=results),indent=2))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("rc4",type=Path)
    cli.add_argument("out",type=Path)
    a=cli.parse_args()
    if a.out.name in ("",".",".."):
        raise ValueError("fresh output required")
    root=local_root(a.rc4)
    output=local_root(a.out.parent)/a.out.name
    output.mkdir()
    local_root(output)
    rows,params=train(root,output)
    evaluate(root,output,rows,params)
