"""Paired, fail-closed evaluation. Neither missing labels nor empty ratios are zeros."""
import hashlib
import json
from collections import defaultdict
from pathlib import Path

VERSION = "paired-evaluation-1"
AXES = ("region", "vehicle", "weather", "time", "distance")


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def _boxes(value):
    import math
    return isinstance(value,list) and all(
        isinstance(b,list) and len(b)==4 and
        all(type(x) in (int,float) and math.isfinite(x) for x in b)
        and 0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1 for b in value)


def audit(rows,unit="frame"):
    if unit not in ("frame","box","event"):
        raise ValueError("unknown evaluation unit")
    seen = {}
    for row in rows:
        split = row["split"]
        if split not in ("train", "dev", "regression", "test"):
            raise ValueError("invalid split")
        for key in ("sha256", "group", "route", "event", "near_duplicate", "video"):
            value = row.get(key)
            if not value:
                if key in ("sha256", "group"):
                    raise ValueError("missing "+key)
                continue
            old = seen.setdefault((key, value), split)
            if old != split:
                raise ValueError("cross-split overlap: "+key)
        if not row["truth"] or any(not _boxes(v) if unit=="box" else
                type(v) is not int or v not in (0,1) for v in row["truth"].values()):
            raise ValueError("explicit ground truth required")
    if len({r["sha256"] for r in rows}) != len(rows):
        raise ValueError("duplicate frame")
    if unit=="event" and len({r["event"] for r in rows})!=len(rows):
        raise ValueError("duplicate event")


def box_counts(truth, detected, threshold):
    """Maximum cardinality one-to-one matching, then highest total IoU."""
    import numpy as np
    from scipy.optimize import linear_sum_assignment
    if not .5<=threshold<=1 or not _boxes(detected):
        raise ValueError("invalid detection or IoU threshold")
    iou=np.zeros((len(truth),len(detected)))
    for i,(x,y,u,v) in enumerate(truth):
        for j,(l,t,r,b) in enumerate(detected):
            area=max(0,min(r,u)-max(l,x))*max(0,min(b,v)-max(t,y))
            iou[i,j]=area/((u-x)*(v-y)+(r-l)*(b-t)-area)
    ok=iou>=threshold
    match=linear_sum_assignment(-ok.astype(float)*(min(iou.shape)+1+iou))
    tp=int(ok[match].sum())
    return tp,len(detected)-tp,len(truth)-tp,int(not detected and not truth)


def metrics(counts):
    tp,fp,fn,tn = counts
    return dict(tp=tp, fp=fp, fn=fn, tn=tn, p=tp/(tp+fp) if tp+fp else None,
                r=tp/(tp+fn) if tp+fn else None)


def compare(counts, floor=0.85):
    previous, current = map(metrics, counts)
    issues = []
    for name, error in (("p","fp"), ("r","fn")):
        if previous[name] is None or current[name] is None:
            issues.append(name+"_undefined")
            continue
        # Compare exact fractions before reporting floating-point metrics.
        if current["tp"] * previous[error] < previous["tp"] * current[error]:
            issues.append(name+"_regression")
        if current[name] < floor:
            issues.append(name+"_below_floor")
    return dict(baseline=previous, candidate=current, issues=issues)


def score(rows, baseline, candidate, policy, split="test"):
    """Score all observed slices, including ones not anticipated by the policy."""
    unit=policy.get("unit","frame")
    audit(rows,unit)
    targets = [r for r in rows if r["split"] == split]
    keys = {r["sha256"] for r in targets}
    if set(baseline) != keys or set(candidate) != keys:
        raise ValueError("unaligned or missing predictions")
    classes = set(policy["classes"])
    if not classes or split not in ("test", "regression", "dev"):
        raise ValueError("invalid policy or evaluation split")
    floor = policy.get("floor", .85)
    if not .85 <= floor <= 1:
        raise ValueError("invalid acceptance floor")
    buckets = defaultdict(lambda: [[0]*4, [0]*4])
    groups = defaultdict(set)
    hard = []
    blocked = set()
    if not targets:
        blocked.add("empty_split")
    if split != "test":
        blocked.add("diagnostic_only")
    axes = policy.get("slices", {})
    if set(axes) != set(AXES) or any(not axes.get(k) for k in AXES):
        blocked.add("incomplete_domain_policy")
    if (any(len(set(axes.get(k,())))<2 for k in AXES)
            or not {"白天","夜晚"} <= set(axes.get("time",()))
            or "雪天" not in axes.get("weather",())):
        blocked.add("insufficient_domain_diversity")
    if not policy.get("independence_review") or not policy.get("ground_truth_review"):
        blocked.add("unverified_provenance")
    if not any(r["split"]=="train" for r in rows):
        blocked.add("missing_training_inventory")
    if any(not r.get("route") or not r.get("event") or not r.get("near_duplicate") for r in rows):
        blocked.add("unknown_training_or_test_route")
    for label in classes:
        buckets[label,"all"]
        for field,values in axes.items():
            for val in values:
                buckets[label,field+"="+val]
    for r in targets:
        key = r["sha256"]
        if not r.get("route") or not r.get("event") or not r.get("reviewer"):
            blocked.add("missing_route_event_or_reviewer")
        for field in AXES:
            if r.get(field) in (None,"","unknown","未知"):
                blocked.add("unknown_"+field)
        for predictions in (baseline[key], candidate[key]):
            if not isinstance(predictions,dict) or set(predictions)!=set(r["truth"]):
                raise ValueError("missing class prediction")
            if any(not _boxes(v) if unit=="box" else type(v) is not int or v not in (0,1)
                   for v in predictions.values()):
                raise ValueError("invalid prediction")
        for label,y in r["truth"].items():
            if label not in classes:
                raise ValueError("label not registered in policy")
            before, after = baseline[key][label],candidate[key][label]
            counts_pair=[box_counts(y,p,policy.get("iou",.5)) if unit=="box" else
                         (int(y and p),int(p and not y),int(y and not p),int(not y and not p))
                         for p in (before,after)]
            if any(c[1]+c[2] for c in counts_pair):
                hard.append(dict(sha256=key,label=label,truth=y,baseline=before,candidate=after,
                                 split=split,training_allowed=False))
            for tag in ["all"]+[k+"="+str(r.get(k) or "unknown") for k in AXES]:
                bucket=(label,tag)
                groups[bucket].add(r["group"])
                for counts,delta in zip(buckets[bucket],counts_pair):
                    for i,n in enumerate(delta):
                        counts[i]+=n
    by_label = defaultdict(dict)
    for (label,tag),counts in sorted(buckets.items()):
        result=compare(counts,floor)
        result["groups"]=len(groups[label,tag])
        if result["groups"] < max(2,policy.get("min_groups",2)):
            result["issues"].append("insufficient_groups")
        if sum(counts[0]) < max(1,policy.get("min_samples",1)):
            result["issues"].append("insufficient_samples")
        if not (counts[0][1]+counts[0][3]):
            result["issues"].append("no_negative")
        by_label[label][tag]=result
        if result["issues"]:
            blocked.add(label+"/"+tag)
    return dict(version=VERSION, split=split, unit=unit, samples=len(targets), by_label=dict(by_label),
                blocked=sorted(blocked), eligible=not blocked, errors=hard,
                data_sha256=digest(rows), policy_sha256=digest(policy),
                baseline_sha256=digest(baseline), candidate_sha256=digest(candidate))


def read_json(path):
    def unique(pairs):
        result = {}
        for key,value in pairs:
            if key in result:
                raise ValueError("duplicate key in artifact")
            result[key]=value
        return result
    return json.loads(Path(path).read_bytes(),object_pairs_hook=unique)
