"""Frozen, cross-country TSR domain diagnostic. No fitting on the test country.

Usage: tsr32_domain.py reviewed.jsonl geom/sources.jsonl NEW_DIRECTORY [--check-only]
CI is conditional on the trained direction. Matched-pair bootstrap weights share
the same draw for each acquisition group, including groups seen in both roles.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np
from scipy.optimize import linear_sum_assignment
from tsr_sim_qc3 import _local, _decode, _box

COUNTRIES = ("AT", "CZ")
RULES = dict(min_pairs=20, min_groups=5, min_side=24, max_ratio=1.35,
             min_sharpness_ratio=.80, auc_limit=.70, ridge=.1, seed=3201, draws=2000)


def dimensions(box):
    a,b,c,d = box
    if not (np.isfinite(box).all() and 0 <= a < c and 0 <= b < d):
        raise ValueError("invalid box")
    return c-a,d-b


def match_pairs(sims, refs):
    """Maximize eligible pair count first, then minimize log size discrepancy."""
    outputs=[s["output_sha"] for s in sims]
    if len(set(outputs))!=len(outputs) or set(outputs).intersection(s["sha"] for s in sims):
        raise ValueError("reused simulation digest")
    blocked = {v for s in sims for v in (s["sha"],s["output_sha"])}
    groups, digests = {}, {}
    originals = defaultdict(list)
    pool = defaultdict(list)
    for r in refs:
        cc = r["country"]
        if cc not in COUNTRIES:
            continue
        group, key = r["group"], r["sha"]
        if not group or groups.setdefault(group,cc)!=cc or digests.setdefault(key,cc)!=cc:
            raise ValueError("missing group or cross-country split leakage")
        points = np.asarray(r["points"],float).reshape(3,2)
        bounds = np.r_[points.min(0),points.max(0)]
        if not np.isfinite(points).all() or abs(np.linalg.det(points[1:]-points[0]))<1 or max(abs(bounds-r["box"]))>1:
            raise ValueError("stale triangle geometry")
        w,h = dimensions(r["box"])
        if not r.get("clear_front",True) or r.get("orientation","up")!="up":
            continue
        originals[key].append(r)
        if key not in blocked and min(w,h)>=RULES["min_side"]:
            pool[cc,r["code"],r.get("number")].append((r,w,h))

    candidates = defaultdict(dict)
    for s in sorted(sims,key=lambda r:r["output_sha"]):
        cc,key = s["country"],s["sha"]
        if cc not in COUNTRIES:
            continue
        if key==s["output_sha"]:
            raise ValueError("unchanged simulation")
        src = [r for r in originals[key] if r["country"]==cc and
               max(abs(np.asarray(r["box"])-s["src_box"]))<=1]
        if len(src)!=1:
            raise ValueError("expected one corrected source per simulation")
        w,h = dimensions(s["box"])
        x,y,u,v=s["box"]
        l,t,r,b=s["src_box"]
        overlap=max(0,min(r,u)-max(l,x))*max(0,min(b,v)-max(t,y))
        if overlap < .5*(w*h+(r-l)*(b-t)-overlap):
            raise ValueError("unmatched source/simulation geometry")
        if min(w,h)<RULES["min_side"] or s["code"] in (None,"Other","Hard_recog"):
            continue
        group=src[0]["group"]
        for r,rw,rh in pool[cc,s["code"],s.get("number")]:
            if r["group"]==group or max(w/rw,rw/w,h/rh,rh/h)>RULES["max_ratio"]:
                continue
            cost=abs(math.log(w/rw))+abs(math.log(h/rh))
            edge=(key,r["sha"])
            current=candidates[cc].get(edge)
            if current and current["cost"]<=cost:
                continue
            candidates[cc][edge]=dict(country=cc,code=s["code"],group=group,sha=key,
                original=src[0]["path"],src_box=s["src_box"],path=s["path"],
                output_sha=s["output_sha"],box=s["box"],cost=cost,
                real_group=r["group"],real_sha=r["sha"],real_path=r["path"],real_box=r["box"])
    pairs=[]
    for cc in COUNTRIES:
        edges=candidates[cc]
        if not edges:
            continue
        a,b=(sorted({edge[k] for edge in edges}) for k in (0,1))
        left={v:i for i,v in enumerate(a)}
        right={v:i for i,v in enumerate(b)}
        # Every allowable edge costs less than one; unmatched dominates summed costs.
        cost=np.full((len(a),len(b)+len(a)),float(len(a)+1))
        for (x,y),item in edges.items():
            cost[left[x],right[y]]=item["cost"]
        ii,jj=linear_sum_assignment(cost)
        pairs.extend(edges[a[i],b[j]] for i,j in zip(ii,jj) if cost[i,j]<1)
    return pairs


def sufficient(pairs):
    return len(pairs)>=RULES["min_pairs"] and all(
        len({p[k] for p in pairs})>=RULES["min_groups"] for k in ("group","real_group"))


def interval(real,sim,pairs):
    """Two-way clustered resampling, preserving both sides of each pair."""
    real,sim=np.asarray(real),np.asarray(sim)
    if not np.isfinite(real).all() or not np.isfinite(sim).all():
        raise ValueError("non-finite score")
    win=(sim[:,None]>real[None,:]).astype(float)+.5*(sim[:,None]==real[None,:])
    groups=sorted({p[k] for p in pairs for k in ("group","real_group")})
    idx={g:i for i,g in enumerate(groups)}
    n=len(groups)
    rng=np.random.default_rng(RULES["seed"])
    draw=rng.multinomial(n,np.full(n,1/n),size=RULES["draws"])
    weights=draw[:,[idx[p["group"]] for p in pairs]] * draw[:,[idx[p["real_group"]] for p in pairs]]
    weights=weights[weights.sum(1)>0]
    samples=np.sum((weights@win)*weights,axis=1)/weights.sum(1)**2
    lo,hi=np.percentile(samples,[2.5,97.5])
    raw=float(win.mean())
    return dict(raw_auc=raw,auc=max(raw,1-raw),gap=abs(raw-.5),
                ci95=[float(max(.5,lo,1-hi)),float(max(hi,1-lo))],draws=len(samples))


def patch(path,sha,box):
    im=_decode(_local(path),sha)
    x,y,r,b=_box(box,im)
    dx,dy=.12*(r-x),.12*(b-y)
    roi=im[max(0,int(y-dy)):math.ceil(b+dy),max(0,int(x-dx)):math.ceil(r+dx)]
    return cv2.resize(roi,(64,64),interpolation=cv2.INTER_LINEAR)


def sharpness(im):
    # Contrast-normalized high frequencies inside the triangle, excluding the background.
    gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype("f")
    y,x=np.mgrid[:64,:64]
    area=(y>=16)&(y<51)&(abs(x-31.5)<.46*(y-10))
    amplitude=max(float(np.std(gray[area])),8.)
    return float(np.std(cv2.Laplacian(gray,cv2.CV_32F)[area]))/amplitude


def embeddings(imgs):
    from tsr_v3_gap import embed, locked
    from tsr_sem_rc16 import RC16SemanticEngine
    import torch
    with locked(),torch.inference_mode():
        net=RC16SemanticEngine()
        return embed(net,imgs)


def evaluate(pairs,report):
    images=[]
    for p in pairs:
        x=patch(p["real_path"],p["real_sha"],p["real_box"])
        y=patch(p["path"],p["output_sha"],p["box"])
        src=patch(p["original"],p["sha"],p["src_box"])
        if not np.any(src!=y):
            raise ValueError("no image change")
        p.update(sim_sharpness=sharpness(y),real_sharpness=sharpness(x))
        images.append([x,y])
    vectors=embeddings(np.asarray(images).reshape(-1,64,64,3)).reshape(len(pairs),2,-1).astype(float)
    for cc in COUNTRIES:
        test=np.array([p["country"]==cc for p in pairs])
        held=[p for p in pairs if p["country"]==cc]
        train=vectors[~test].reshape(2*sum(~test),-1)
        center=train.mean(0)
        train=train-center
        y=np.tile([-1.,1.],sum(~test))
        w=train.T@np.linalg.solve(train@train.T+RULES["ridge"]*np.eye(len(y)),y)
        scores=(vectors[test]-center)@w
        metrics=interval(scores[:,0],scores[:,1],held)
        ratio=float(np.median([p["sim_sharpness"]/max(.001,p["real_sharpness"]) for p in held]))
        report[cc].update(metrics,sharpness_ratio=ratio)
        report[cc]["passed"]=bool(metrics["ci95"][1]<RULES["auc_limit"] and
                                  ratio>=RULES["min_sharpness_ratio"] and np.ptp(scores)>1e-9)
    report["passed"]=all(report[cc]["passed"] for cc in COUNTRIES)
    report["status"]="evaluated"


def run(reviewed,sources,out,check_only=False):
    sim_bytes=_local(reviewed).read_bytes()
    ref_bytes=_local(sources).read_bytes()
    sims=[json.loads(x) for x in sim_bytes.splitlines() if x.strip()]
    refs=[json.loads(x) for x in ref_bytes.splitlines() if x.strip()]
    pairs=match_pairs(sims,refs)
    report=dict(status="insufficient",passed=False,method="group_bootstrap_conditional_ridge",
                reviewed_sha=hashlib.sha256(sim_bytes).hexdigest(),rules=RULES,
                source_sha=hashlib.sha256(ref_bytes).hexdigest(),reviewed=len(sims),pairs=len(pairs))
    enough=True
    for cc in COUNTRIES:
        subset=[p for p in pairs if p["country"]==cc]
        enough= enough and sufficient(subset)
        report[cc]=dict(n=len(subset),reviewed=sum(s["country"]==cc for s in sims),
                        groups=len({p["group"] for p in subset}),
                        reference_groups=len({p["real_group"] for p in subset}),
                        classes=dict(Counter(p["code"] for p in subset)),sufficient=sufficient(subset),
                        auc=None,ci95=None,gap=None,passed=False)
    out=_local(out)
    out.mkdir()
    if enough:
        report["status"]="check_only"
        if not check_only:
            evaluate(pairs,report)
    (out/"pairs.jsonl").write_text("".join(json.dumps(p,allow_nan=False)+"\n" for p in pairs))
    (out/"domain.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reviewed")
    parser.add_argument("sources")
    parser.add_argument("out")
    parser.add_argument("--check-only",action="store_true")
    cv2.setNumThreads(1)
    print(json.dumps(run(**vars(parser.parse_args())),allow_nan=False))
