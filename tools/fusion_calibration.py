"""Class-specific frame and patch verification. Labels are image-level multiple-instance bags."""
from pathlib import Path
import hashlib
import json
import os
import re
import math

import numpy as np

VERSION="scene-verifier-1"
DIM=(1152,257,384)


def unit(x):
    x=np.asarray(x,dtype=np.float32)
    norm=np.linalg.norm(x,axis=-1,keepdims=True)
    if not np.isfinite(x).all() or np.any(norm<1e-7):
        raise ValueError("invalid visual features")
    return x/norm


def fit_ridge(x,y):
    y=np.asarray(y,dtype=np.float64)
    if len(x)!=len(y) or not np.isin(y,[0,1]).all() or min(y.sum(),len(y)-y.sum())<4:
        raise ValueError("insufficient binary training support")
    a=x.astype(np.float64)
    k=a@a.T+1.
    k.flat[::len(x)+1]+=.25
    inv=np.linalg.inv(k)
    alpha=inv@y
    loo=y-alpha/inv.diagonal()
    return np.r_[a.T@alpha,alpha.sum()].astype(np.float32),loo


def select_cut(scores,truth):
    s=np.asarray(scores,dtype=float)
    y=np.asarray(truth)
    if (s.ndim!=1 or s.shape!=y.shape or not np.isfinite(s).all()
            or not np.isin(y,[0,1]).all() or min(sum(y),len(y)-sum(y))<2):
        raise ValueError("missing calibration support")
    order=np.argsort(-s,kind="stable")
    tp=np.cumsum(y[order])
    precision=tp/np.arange(1,len(s)+1)
    recall=tp/y.sum()
    ends=np.flatnonzero(np.r_[s[order][1:]!=s[order][:-1],True])
    # Include all tied scores or none. A class without discrimination cannot add hits.
    best=max(ends,key=lambda i:(min(precision[i],recall[i]),precision[i]+recall[i],precision[i]))
    return float(s[order[best]]),float(precision[best]),float(recall[best])


def cells(box,size):
    w,h=size
    x,y,r,b=box
    if not (0<=x<r<=w and 0<=y<b<=h):
        raise ValueError("invalid region")
    return np.s_[int(16*y/h):math.ceil(16*b/h),int(16*x/w):math.ceil(16*r/w)]


def local_head(patches,truth,anchor):
    """Start with a positive bag or an explicit train-only region, then mine the strongest negative patches."""
    y=np.asarray(truth,dtype=bool)
    if anchor is None:
        anchor=patches[y].mean((0,1))-patches[~y].mean((0,1))
    ref=unit(anchor)
    for _ in range(2):
        feature=[]
        for p in patches:
            best=np.argpartition(p@ref,-4)[-4:]
            feature.append(p[best].mean(0))
        observed=unit(feature)
        coef,_=fit_ridge(observed,y)
        ref=unit(.5*ref+.5*unit(coef[:-1]))
    return ref


def fit_class(x,tokens,y,dev_x,dev_tokens,dev_y,anchor=None):
    if tokens.shape!=(len(y),257,384) or dev_tokens.shape!=(len(dev_y),257,384):
        raise ValueError("unexpected patch grid")
    x,dev_x=unit(x),unit(dev_x)
    if x.shape[1]!=1152 or dev_x.shape[1]!=1152:
        raise ValueError("unexpected visual encoder")
    coef,loo=fit_ridge(x,y)
    patch=local_head(tokens[:,1:],y,anchor)
    dev_scores=dev_x@coef[:-1]+coef[-1]
    dev_cut,p,r=select_cut(dev_scores,dev_y)
    train_cut,_,_=select_cut(loo,y)
    # Shrink noisy calibration estimates towards leave-one-out scores for rare categories.
    support=int(np.sum(dev_y))
    fraction=support/(support+8.)
    cut=fraction*dev_cut+(1-fraction)*train_cut
    positive=dev_scores[np.asarray(dev_y,dtype=bool)]
    negative=dev_scores[~np.asarray(dev_y,dtype=bool)]
    if np.median(positive)<=np.median(negative) or p<=np.mean(dev_y) or cut<=0:
        raise ValueError("non-discriminating calibration")
    # A detector supplies location. Local support can veto a weak box but can never create one.
    response=(dev_tokens[:,1:]@patch).max(axis=1)
    local_cut=float(np.quantile(response[~np.asarray(dev_y,dtype=bool)],.50))
    dev_tp=np.sum((dev_scores>=cut)&(dev_y==1))
    dev_n=np.sum(dev_scores>=cut)
    if not dev_tp:
        raise ValueError("no verified positive development predictions")
    return dict(weights=coef,patch=patch,cut=float(cut),local_cut=local_cut,
                negative=float(np.quantile(negative,.75)),strong=float(max(cut,np.median(positive))),
                train_positive=int(np.sum(y)),dev_positive=support,dev_precision=float(dev_tp/dev_n),
                dev_recall=float(dev_tp/support),loo_cut=train_cut,development_cut=dev_cut)


def identity():
    pin=os.getenv("PERCEPTION_FUSION_CALIBRATION_SHA256","")
    if pin and not re.fullmatch("[a-f0-9]{64}",pin):
        raise ValueError("invalid calibration digest")
    return pin


def load(path,pin):
    raw=Path(path).read_bytes()
    if not pin or hashlib.sha256(raw).hexdigest()!=pin:
        raise ValueError("calibration identity changed")
    d=json.loads(raw)
    if (d["version"]!=VERSION or not d["classes"] or d["mode"]!="shadow"
            or d["code"]!=hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n",b"\n")).hexdigest()):
        raise ValueError("incompatible calibration")
    for m in d["classes"].values():
        for key,n in (("weights",1153),("patch",384)):
            x=np.asarray(m[key],dtype=np.float32)
            if x.shape!=(n,) or not np.isfinite(x).all():
                raise ValueError("bad class model")
            m[key]=x
        if not (m["train_positive"]>=4 and m["dev_positive"]>=2 and 0<m["cut"]<=m["strong"]
                and all(math.isfinite(m[k]) for k in ("cut","negative","strong","local_cut"))):
            raise ValueError("unsafe class operating point")
    return d


class Verifier:
    def __init__(self,bundle,extract):
        self.models=bundle["classes"]
        self.extract=extract

    def classify(self,image,hits,descriptor=None):
        relevant={p["label"] for p in hits if p["label"] in self.models}
        if not relevant:
            return [None]*len(hits)
        x,tokens=self.extract(image) if descriptor is None else descriptor
        x,tokens=unit(x),unit(tokens)
        if x.shape!=(1152,) or tokens.shape!=(257,384):
            raise ValueError("expected a single frame")
        maps={}
        for label in relevant:
            m=self.models[label]
            maps[label]=(float(x@m["weights"][:-1]+m["weights"][-1]),
                         (tokens[1:]@m["patch"]).reshape(16,16))
        decisions=[]
        for p in hits:
            label=p["label"]
            if label not in maps:
                decisions.append(None)
                continue
            m=self.models[label]
            score,saliency=maps[label]
            peak=float(saliency[cells(p["box"],image.size)].max())
            # All decisions are shadow decisions. A poor frame score alone must not delete a primary box.
            strong=score>=m["strong"]
            verified=(score>=m["cut"] and (peak>=m["local_cut"] or strong or p.get("corroborated",False)))
            suspect=score<min(m["negative"],m["cut"]) and peak<m["local_cut"]
            decisions.append(dict(state="support" if verified else "conflict" if suspect else "uncertain",
                                  score=score,threshold=m["cut"],local=peak,local_threshold=m["local_cut"],
                                  version=VERSION))
        return decisions
