"""Fit and calibrate one CPU sign re-ranker on acquisition-disjoint development groups.

Input features are ordered by frame and then by hit, with local and wider DINO
vectors of length 768 each. Scores are ranking values, not calibrated probabilities.
Training uses no filesystem, GPU, country-specific threshold or evaluation data.
"""
import hashlib
import json
import math

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

if __package__:
    from .tsr_acceptance import metric, pairs
    from .tsr_mining import CLASSES, iou
else:
    from tsr_acceptance import metric, pairs
    from tsr_mining import CLASSES, iou


VERSION = "tsr-rc4-rerank-1"
PRIMARY = .35


def _holdout(rows):
    groups = set()
    seen = set()
    for r in rows:
        cc = r["cc"].strip().upper()
        group = r["group"].strip()
        if (not group or not cc or not r["sha"] or r["sha"] in seen or cc == "RO"
                or r.get("split", "train") != "train" or r.get("external")):
            raise ValueError("duplicate frame, evaluation row, or missing acquisition identity")
        groups.add(group)
        seen.add(r["sha"])
    if len(groups)<2:
        raise ValueError("at least two acquisition groups required")
    ordered=sorted(groups,key=lambda g:hashlib.sha256(("rc4-dev/"+g).encode()).digest())
    dev=set(ordered[:max(1,round(.20*len(groups)))])
    return groups-dev,dev


def _check_box(box):
    if not (len(box)==4 and all(math.isfinite(z) for z in box)
            and box[0]<box[2] and box[1]<box[3]):
        raise ValueError("invalid box")


def _features(rows,features):
    n=sum(len(r["hits"]) for r in rows)
    x=np.asarray(features,dtype=np.float64)
    if x.shape!=(n,1536) or not np.isfinite(x).all():
        raise ValueError("need one finite local+context vector per proposal")
    def normalize(m):
        return m / np.maximum(1e-8,np.linalg.norm(m,axis=1,keepdims=True))
    local=normalize(x[:,:768])
    wider=normalize(x[:,768:])
    meta=[]
    for r in rows:
        w,h=r["width"],r["height"]
        if not (w>0 and h>0 and math.isfinite(w) and math.isfinite(h)):
            raise ValueError("invalid source dimensions")
        for hit in r["hits"]:
            _check_box(hit["box"])
            x0,y0,x1,y1=hit["box"]
            bw,bh=x1-x0,y1-y0
            conf=float(hit["score"])
            other=float(hit.get("other_score",0))
            overlap=float(hit.get("other_iou",0))
            gap=float(hit.get("face_gap",0))
            if not (0<=conf<=1 and 0<=overlap<=1 and 0<=other<=1 and math.isfinite(gap)):
                raise ValueError("non-finite or invalid proposal score")
            projected=960*min(bw,bh)/max(w,h)
            meta.append([conf, conf*conf, other*.5, overlap*.5, other*overlap,
                         .5*math.tanh(gap), .2*("face_gap" in hit),
                         .35*bool(hit["primary"]), .35*bool(hit["detail"]),
                         .2*(x0+x1)/w, .2*(y0+y1)/h, .18*min(abs(math.log(bw/bh)),3),
                         .12*math.log1p(projected), .2*(projected<8), .2*(projected<16),
                         .2*(min(x0,y0,w-x1,h-y1)<2),
                         *[.15*(hit["tsr_class"]==name) for name in CLASSES]])
    context_dot=(local*wider).sum(1)
    aux=np.asarray(meta,dtype=np.float64).reshape(n,16+len(CLASSES))
    return np.column_stack((.8*local,.6*wider,.35*context_dot,aux))


def _fit(x,y,weight):
    if not len(y) or len(np.unique(y))<2:
        raise ValueError("need matched and unmatched training proposals")
    # Center only on fit rows, never the held-out rows.
    center=np.average(x,axis=0,weights=weight)
    design=np.column_stack((x-center,np.ones(len(y))))
    def objective(coef):
        logit=design@coef
        loss=weight @ (np.logaddexp(0.,logit)-y*logit)
        grad=design.T @ (weight*(expit(logit)-y))
        grad[:-1]+=.5*coef[:-1]
        return loss+.25*np.dot(coef[:-1],coef[:-1]),grad
    fit=minimize(objective,np.zeros(design.shape[1]),method="L-BFGS-B",jac=True,
                 options={"maxiter":350,"ftol":1e-10})
    if not fit.success or not np.isfinite(fit.x).all():
        raise ValueError("failed proposal fit: "+str(fit.message))
    coef=fit.x[:-1]
    return np.r_[coef,fit.x[-1]-center@coef]


def _rank(rows,x,coef,protect):
    if coef.shape!=(x.shape[1]+1,) or not np.isfinite(coef).all():
        raise ValueError("invalid re-ranker weights")
    values=expit(x@coef[:-1]+coef[-1])
    if protect:
        # Above the .5 boundary keep the old primary ordering exactly, so a
        # weaker duplicate cannot displace its higher-ranked original match.
        values*=.5
        i=0
        for r in rows:
            for h in r["hits"]:
                if h["primary"] and h["score"]>=PRIMARY:
                    values[i]=.5+.5*h["score"]
                i+=1
    # Keep equality at the calibration cutoff stable for batch and single-frame calls.
    return np.round(values,10)


def _counts(rows):
    tp=fp=fn=ft=ff=miss=0
    for gt,hits in rows:
        n=sum(1 for _ in pairs(gt,hits,.5))
        tp+=n
        fp+=len(hits)-n
        fn+=len(gt)-n
        ft+=bool(gt and hits)
        ff+=bool(hits and not gt)
        miss+=bool(gt and not hits)
    return dict(box=metric(tp,fp,fn),frame=metric(ft,ff,miss))


def _curve(dev,protect):
    """Exact threshold sweep. Greedy IoU matches are invariant to dropping a score suffix."""
    total=sum(len(g) for g,_ in dev)
    frames=sum(bool(g) for g,_ in dev)
    events={}
    for gt,hits in dev:
        positive={id(h) for _,h,_ in pairs(gt,hits,.5)}
        for i,h in enumerate(sorted(hits,key=lambda a:-a["score"])):
            event=events.setdefault(h["score"],[0,0,0,0])
            event[0]+=id(h) in positive
            event[1]+=1
            if not i:
                event[2]+=bool(gt)
                event[3]+=1
    if protect:
        events.setdefault(.5,[0,0,0,0])
    tp=pred=ft=active=0
    for threshold in sorted(events,reverse=True):
        a,b,c,d=events[threshold]
        tp+=a
        pred+=b
        ft+=c
        active+=d
        if protect and threshold>.5:
            continue
        yield threshold,dict(box=metric(tp,pred-tp,total-tp),
                             frame=metric(ft,active-ft,frames-ft))


def _slices(rows):
    index=0
    for r in rows:
        n=len(r["hits"])
        yield r,slice(index,index+n)
        index+=n


def _scored(rows,scores):
    for r,sl in _slices(rows):
        yield [dict(h,score=float(s),detector_score=float(h["score"]))
               for h,s in zip(r["hits"],scores[sl])]


def train(rows,features):
    """Return numeric/string arrays suitable for np.savez; no refit on calibration data."""
    rows=list(rows)
    fit_groups,dev_groups=_holdout(rows)
    x=_features(rows,features)
    fit_rows=[]
    dev_rows=[]
    fit_idx=[]
    dev_idx=[]
    y=[]
    weights=[]
    for r,sl in _slices(rows):
        for gt in r["gt"]:
            _check_box(gt["box"])
        if r["group"].strip() in dev_groups:
            dev_rows.append(r)
            dev_idx.extend(range(sl.start,sl.stop))
            continue
        fit_rows.append(r)
        fit_idx.extend(range(sl.start,sl.stop))
        for h in r["hits"]:
            best=max((iou(h["box"],gt["box"]) for gt in r["gt"]),default=0.)
            y.append(float(best>=.5))
            # A miss can reflect incomplete annotations or an imprecise true
            # proposal. Reduce their influence, particularly borderline overlaps.
            trust=1. if best>=.5 else .08 if best>=.25 else .30 if r["gt"] else .12
            weights.append(trust / math.sqrt(max(1.,len(r["hits"])/6)))
    coef=_fit(x[fit_idx],np.asarray(y),np.asarray(weights))
    baseline=_counts((r["gt"],[h for h in r["hits"] if h["primary"] and h["score"]>=PRIMARY])
                     for r in dev_rows)
    best=None
    for protect in (False,True):
        scores=_rank(dev_rows,x[dev_idx],coef,protect)
        candidates=[(r["gt"],h) for r,h in zip(dev_rows,_scored(dev_rows,scores))]
        for threshold,m in _curve(candidates,protect):
            if not m["box"]["tp"]:
                continue
            if any(m[k]["r"] < baseline[k]["r"] for k in ("box","frame")):
                continue
            p,r,fp,fr=[m[k][n] for k in ("box","frame") for n in ("p","r")]
            objective=(min(p,r,fp,fr),2*p*r/(p+r),min(fp,fr),p+r,protect)
            if best is None or objective>best[0]:
                best=objective,threshold,protect
    if best is None:
        raise ValueError("no matched development proposals")
    objective,threshold,protect=best
    params=dict(version=np.asarray(VERSION),coef=coef,threshold=np.asarray(threshold),
                protect_primary=np.asarray(protect),train_groups=np.asarray(sorted(fit_groups)),
                dev_groups=np.asarray(sorted(dev_groups)),minimum_pr=np.asarray(objective[0]))
    for name,split,idx in (("train",fit_rows,fit_idx),("dev",dev_rows,dev_idx)):
        auto,review=_split(split,x[idx],params)
        report=dict(frames=len(split),groups=len(params[name+"_groups"]),
                    proposals=len(idx),review=sum(map(len,review)))
        report["primary35"]=_counts((r["gt"],[h for h in r["hits"] if h["primary"] and h["score"]>=PRIMARY])
                                    for r in split)
        report["all10"]=_counts((r["gt"],r["hits"]) for r in split)
        report["selected"]=_counts((r["gt"],h) for r,h in zip(split,auto))
        report["regressions"]=[k+"_"+n for k in ("box","frame") for n in ("p","r")
            if report["primary35"][k][n] is not None and (report["selected"][k][n] is None
                or report["selected"][k][n] < report["primary35"][k][n])]
        params[name+"_metrics"]=np.asarray(json.dumps(report,sort_keys=True,allow_nan=False))
    return params


def _split(rows,x,params):
    if str(params["version"])!=VERSION:
        raise ValueError("re-ranker version mismatch")
    threshold=float(params["threshold"])
    protect=bool(params["protect_primary"])
    if not 0<=threshold<=(.5 if protect else 1.):
        raise ValueError("invalid calibration threshold")
    values=_rank(rows,x,params["coef"],protect)
    auto=[];review=[]
    for hits in _scored(rows,values):
        accepted=[];pending=[]
        for hit in sorted(hits,key=lambda h:-h["score"]):
            accepted_here=hit["score"]>=threshold
            hit.update(decision="front" if accepted_here else "review",priority=accepted_here,
                       needs_review=not accepted_here,rerank_version=VERSION)
            (accepted if accepted_here else pending).append(hit)
        auto.append(accepted)
        review.append(pending)
    return auto,review


def split_rows(rows,features,params):
    """Return per-frame (automatic hits, review hits), never using inference-time GT."""
    rows=list(rows)
    return _split(rows,_features(rows,features),params)


def score_rows(rows,features,params):
    return split_rows(rows,features,params)[0]


def review_rows(rows,features,params):
    return split_rows(rows,features,params)[1]
