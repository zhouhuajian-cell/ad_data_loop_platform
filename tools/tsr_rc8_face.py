"""First-stage TSR front verifier. No fine classes, unpickling or publication."""
from pathlib import Path
from collections import Counter
import json
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

if __package__:
    from .tsr_binary import features
    from .tsr_country import digest
else:
    from tsr_binary import features
    from tsr_country import digest

FACE = "tsr-rc8-front-dino-1"
REGIONS = ("front","ad","rear","junk")
# Exact feature-training revision, before the two heads were packaged together.
WIDE_TRAINER="1466d3d887b0e0f7e9883225815b473eb4cbf23fa8d6555dda155b1c0fc98b77"


def legacy_split(base, old):
    """Filter earlier crop training as strictly as new detector training."""
    from tsr_rc4_tiles import checked
    from tsr_rc8_review import REAL
    from tsr_rc8_stage import GT
    from tsr_rc8_gt import intersects
    from tsr_geometry import bounds
    import xml.etree.ElementTree as ET
    legacy=json.loads(checked(old,"real-training.json",REAL))
    info=json.loads(checked(base,"gt02/complete.json",GT))
    full={r["sha"]:r["xml_sha"] for r in map(json.loads,checked(base,"gt02/ledger.jsonl",info["ledger"]).splitlines())
          if r["status"]=="train" and "full" in r["prior"]}
    train=[]
    dev=[]
    skipped=Counter()
    for i,row in enumerate(legacy):
        # Old index is local to a proposal pool. tsr_rc3_fit.encode stored the
        # feature array in manifest order, with gaps and repeated proposal ids.
        r=dict(row,feature_row=i)
        if r["country"]=="RO" or not isinstance(r["index"],int) or r["label"] not in REGIONS:
            raise ValueError("old chip metadata changed")
        if r["split"]=="dev" and r["origin"] in ("BR","TH"):
            dev.append(r)
            continue
        if r["split"]!="train":
            raise ValueError("unknown old split")
        if r["origin"] in ("xml","unmatched") and r["sha"] not in full:
            skipped["unsafe_archive"]+=1
            continue
        if r["origin"]=="unmatched" and r["label"]!="front":
            path=Path(r["file"]).with_suffix(".xml")
            xml=ET.fromstring(checked(old.parent/"v3-ro-20261226/raw",path,full[r["sha"]]))
            if any(intersects(bounds(obj.attrib),r["box"]) for obj in xml.findall(".//TrafficSign/Object")):
                skipped["adjacent_or_conflicting"]+=1
                continue
        train.append(r)
    if ({r["sha"] for r in train}&{r["sha"] for r in dev} or
            {r["group"] for r in train}&{r["group"] for r in dev}):
        raise ValueError("old crop leak")
    return train,dev,skipped


def descriptor(x,centers):
    x = features(x)
    if not len(centers):
        return x
    return np.concatenate((x, .45*np.exp(5.*(x@centers.T-1.))), axis=1)


def predict(x,params):
    if str(params["version"])!=FACE:
        raise ValueError("face type")
    matrix=descriptor(x,params["centers"])
    coef=params["coef"]
    if coef.shape!=(matrix.shape[1]+1,) or not np.isfinite(coef).all():
        raise ValueError("wrong verifier shape")
    return expit(matrix@coef[:-1]+coef[-1])


def load(file, pin):
    import hashlib,io
    content=Path(file).read_bytes()
    if hashlib.sha256(content).hexdigest()!=pin:
        raise ValueError("wrong face version")
    with np.load(io.BytesIO(content),allow_pickle=False) as raw:
        params=dict(raw)
    c=params["centers"]
    if (c.ndim!=2 or c.shape[1]!=768 or not np.isfinite(c).all()
            or not 0<=float(params["low"])<=float(params["cut"])<=float(params["high"])<=1):
        raise ValueError("invalid face policy")
    predict(np.ones((1,768),np.float32),params)
    return params


def train_head(x,rows,landmarks):
    if len(rows)!=len(x) or any(r["split"]!="train" or r["country"]=="RO" for r in rows):
        raise ValueError("training scope")
    y=np.array([r["label"]=="front" for r in rows],int)
    if set(y)!={0,1} or set(r["label"] for r in rows)!=set(REGIONS):
        raise ValueError("unverified classes")
    rng=np.random.default_rng(20261227)
    # Dampen repeated detections from one frame and one acquisition group.
    count=Counter(r["sha"] for r in rows)
    group=Counter((r["country"],r["group"],r["label"]) for r in rows)
    weights=np.array([1./(count[r["sha"]]**.45 * group[(r["country"],r["group"],r["label"])]**.30)
                      for r in rows],float)
    weights/=np.bincount(y,weights=weights)[y]
    weights*=len(y)/2
    chosen=[]
    for label in REGIONS:
        ids=[i for i,r in enumerate(rows) if r["label"]==label]
        if landmarks:
            size=min(len(ids),landmarks*(3 if label=="front" else 1))
            chosen.extend(rng.choice(ids,size,replace=False,p=weights[ids]/weights[ids].sum()).tolist())
    centers=features(x)[chosen]
    data=descriptor(x,centers).astype(np.float64)
    def fun(w):
        z=data@w[:-1]+w[-1]
        loss=weights@np.logaddexp(0.,z)-weights@(y*z)+.25*(w[:-1]@w[:-1])
        d=(expit(z)-y)*weights
        return float(loss),np.r_[data.T@d+.5*w[:-1],d.sum()]
    res=minimize(fun,np.zeros(data.shape[1]+1),jac=True,method="L-BFGS-B",
                 options=dict(maxiter=500,ftol=1e-10))
    if not res.success or not np.isfinite(res.x).all():
        raise RuntimeError(res.message)
    return dict(version=np.array(FACE),coef=res.x,centers=centers)


def operating(scores,rows):
    if (len(rows)!=len(scores) or not np.isfinite(scores).all()
            or any(r["split"]!="dev" or r["country"]=="RO" for r in rows)):
        raise ValueError("only unexposed development labels may select thresholds")
    y=np.array([r["label"]=="front" for r in rows])
    if not y.any() or y.all():
        raise ValueError("no development contrast")
    def stats(t):
        ok=scores>=t
        tp=int(np.count_nonzero(ok&y))
        fp=int(np.count_nonzero(ok&~y))
        fn=int(np.count_nonzero(~ok&y))
        return dict(tp=tp,fp=fp,fn=fn,p=tp/(tp+fp) if tp+fp else 0.,r=tp/(tp+fn))
    result=[(float(t),stats(t)) for t in np.unique(scores)]
    cut,m=max(result,key=lambda c:(min(c[1]["p"],c[1]["r"]),c[1]["p"]+c[1]["r"]))
    low=max((t for t,s in result if s["r"]>=.992 and t<=cut),default=0.)
    high=min((t for t,s in result if s["p"]>=.98 and s["tp"]>=30 and t>=cut),default=1.)
    return dict(low=low,cut=cut,high=high),dict(cut=m,low=stats(low),high=stats(high))


def checked_heads(folder, pin):
    from tsr_rc4_tiles import checked
    from tsr_rc8_features import BACKBONE
    decision=json.loads(checked(folder,"frozen.json",pin))
    if decision["backbone"]!=BACKBONE or decision["approved"] or not decision["validation_only"]:
        raise ValueError("verifier release mismatch")
    choice=decision["choice"]
    params=load(folder/(choice+".npz"),decision["trials"][choice]["sha"])
    if "surround" in decision:
        info=decision["surround"]
        if info["margin"]!=.8:
            raise ValueError("wrong surrounding region")
        params["surround"]=load(folder/"surround.npz",info["model"])
    return params


def fit(base, old, corpus, pin, paths, out, context=None):
    from tsr_rc4_tiles import checked
    from tsr_rc8_data import blockers
    from tsr_rc8_features import BACKBONE
    from tsr_rc8_review import REAL
    from tsr_rc8_stage import GT
    from tsr_rc8_gt import VERSION
    source=json.loads(checked(corpus,"ready.json",pin))
    if source["gt"]!=GT:
        raise ValueError("unverified data")
    reviewed={(r["board"],r["index"]):r for r in map(json.loads,checked(corpus,"review.jsonl",
                          source["reviews"]).splitlines())}
    legacy=json.loads(checked(old,"real-training.json",REAL))
    raw_pin="6adbc81bf268505d0074484a18e096d775dcf122915491fffcdecae5b256bfe6"
    if digest(old/"real-features.npy")!=raw_pin:
        raise ValueError("history drift")
    X=np.load(old/"real-features.npy",allow_pickle=False)[:,:768]
    if len(X)!=len(legacy) or X.shape!=(5419,768) or not np.isfinite(X).all():
        raise ValueError("legacy alignment")
    train,dev,skipped=legacy_split(base,old)
    inputs=[X[[r["feature_row"] for r in train]]]
    dx=X[[r["feature_row"] for r in dev]]
    keys={}
    included=set()
    for folder in paths:
        meta=json.loads((folder/"complete.json").read_bytes())
        if (meta["backbone"]!=BACKBONE or meta["gt"]!=GT or not meta["training_only"]
                or meta["version"]!=VERSION or digest(folder/"features.npy")!=meta["features"]
                or meta["source"]!=digest(Path(__file__).with_name("tsr_rc8_features.py"))):
            raise ValueError("feature drift")
        keys[folder.name]=digest(folder/"complete.json")
        all_x=np.load(folder/"features.npy",allow_pickle=False)
        records=list(map(json.loads,checked(folder,"regions.jsonl",meta["ledger"]).splitlines()))
        if len(all_x)!=len(records):
            raise ValueError("region alignment")
        ids=[]
        for i,r in enumerate(records):
            if r["origin"] not in ("face_only","extra_xml"):
                key=r["origin"], r["index"]
                if key not in reviewed:
                    continue
                if key in included or any(r[k]!=reviewed[key][k] for k in ("sha","box","country","path")):
                    raise ValueError("unmatched chip")
                included.add(key)
                r["label"]=reviewed[key]["decision"]
            elif r["label"]!="front":
                raise ValueError("bad GT")
            ids.append(i)
            train.append(r)
        inputs.append(all_x[ids])
    excluded=blockers(old.parent/"v3-ro-20261226",old,base)
    if (set(reviewed)!=included or {r["sha"] for r in train}&excluded
            or {r["group"] for r in train}&{r["group"] for r in dev}):
        raise ValueError("training/validation overlap or incomplete inputs")
    x=np.concatenate(inputs)
    trials={}
    for name,num in (("linear",0),("prototype",64)):
        params=train_head(x,train,num)
        z=predict(dx,params)
        limits,metrics=operating(z,dev)
        np.savez(out/(name+".npz"),**params,**{k:np.array(v) for k,v in limits.items()})
        trials[name]=dict(thresholds=limits,scores=metrics,sha=digest(out/(name+".npz")))
        print(name,metrics,flush=True)
    def rank(n):
        m=trials[n]["scores"]
        return min(m["cut"]["p"],m["cut"]["r"]), m["cut"]["p"]+m["cut"]["r"],-m["low"]["fp"]
    choice=max(trials,key=rank)
    result=dict(face=FACE,archives=keys,code=digest(Path(__file__)),data=pin,backbone=BACKBONE,legacy=REAL,
                legacy_features=raw_pin,legacy_excluded=skipped,train=Counter(r["label"] for r in train),
                country=Counter(r["country"] for r in train),dev=Counter(r["label"] for r in dev),
                sources=Counter(r["origin"] for r in train),trials=trials,choice=choice,
                approved=[],validation_only=True)
    if context is not None:
        meta=json.loads((context/"ready.json").read_bytes())
        if (meta["version"]!=VERSION or meta["data"]!=pin or meta["margin"]!=.80
                or meta["backbone"]!=BACKBONE or meta["legacy_excluded"]!=skipped or meta["approved"]
                or not meta["validation_only"] or meta["legacy_probes"]<150 or meta["legacy_min_cosine"]<.99
                or meta["code"]!=digest(Path(__file__).with_name("tsr_rc8_context.py"))
                or meta["head"] not in (digest(Path(__file__)),WIDE_TRAINER) or meta["dev"]!=result["dev"]
                or sum(meta["train"].values())!=7663):
            raise ValueError("unexpected context verifier")
        variant=meta["choice"]
        ck=meta["trials"][variant]["sha"]
        (out/"surround.npz").write_bytes(checked(context,variant+".npz",ck))
        result["surround"]=dict(model=ck,margin=meta["margin"],trial=variant,
                                manifest=digest(context/"ready.json"),dev=meta["trials"][variant]["scores"])
    (out/"frozen.json").write_text(json.dumps(result,sort_keys=True,indent=2,allow_nan=False))
    print("chosen",choice,digest(out/"frozen.json"))


if __name__=="__main__":
    import argparse
    from tsr_rc8_gt import new_dir,local_root
    p=argparse.ArgumentParser()
    p.add_argument("old",type=Path)
    p.add_argument("dataset",type=Path)
    p.add_argument("pin")
    p.add_argument("out",type=Path)
    p.add_argument("features",type=Path,nargs="+")
    p.add_argument("--context",type=Path)
    a=p.parse_args()
    fit(local_root(Path.cwd()),local_root(a.old),local_root(a.dataset),a.pin,
        list(map(local_root,a.features)),new_dir(a.out),local_root(a.context) if a.context else None)
