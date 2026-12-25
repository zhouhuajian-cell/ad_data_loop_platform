"""Offline paired frame-level gate for TSR mining. Never modifies ground truth or deployment."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import tsr_mining as tsr


def score(truth, detections):
    if set(truth) != set(detections) or any(type(v) is not list for v in detections.values()):
        raise ValueError("Incomplete or invalid frame predictions")
    tp = sum(bool(v) and truth[k] for k,v in detections.items())
    fp = sum(bool(v) and not truth[k] for k,v in detections.items())
    fn = sum(truth.values())-tp
    if not tp+fn or not tp+fp or len(truth)==tp+fn:
        raise ValueError("Both classes and nonempty predictions are required")
    return dict(tp=tp, fp=fp, fn=fn, tn=len(truth)-tp-fp-fn,
                precision=Fraction(tp,tp+fp), recall=Fraction(tp,tp+fn))


def compare(truth, old, new):
    before, after = score(truth,old), score(truth,new)
    passed = all(after[m]>=before[m] for m in ("precision","recall"))
    return dict(before=before, after=after, passed=passed,
                added_false_positives=[k for k in truth if not truth[k] and new[k] and not old[k]],
                lost_positives=[k for k in truth if truth[k] and old[k] and not new[k]])


def evaluate(root, freeze, previous):
    """Use the first freeze as a regression set only after RC2 failed its gate."""
    batch = root/"third"
    if hashlib.sha256((batch/"frozen.json").read_bytes()).hexdigest()!=freeze:
        raise ValueError("Independent set changed")
    def checked(name):
        items=json.loads((name/"frozen.json").read_bytes())
        keys=set()
        for item in items.values():
            if (type(item["positive"]) is not bool or item["sha"] in keys
                    or hashlib.sha256(Path(item["path"]).read_bytes()).hexdigest()!=item["sha"]):
                raise ValueError("Invalid source or annotation")
            keys.add(item["sha"])
        if len(items)!=24:
            raise ValueError("Incomplete evaluation set")
        return {k:v["positive"] for k,v in items.items()},keys
    truth,ids=checked(batch)
    first,used=checked(root)
    if ids & used or set(truth)&set(first):
        raise ValueError("Evaluation sets overlap")
    def read(name):
        return json.loads((root/(name+".json")).read_bytes())
    if hashlib.sha256((root/"frozen.json").read_bytes()).hexdigest()!=read("gate_rc2")["freeze"]:
        raise ValueError("First freeze changed")
    gt,dino,legacy=read("gt"),read("dino"),read("legacy")
    if len(gt)!=300 or len(dino)!=64 or len(legacy)!=32 or (set(dino)|set(legacy)) & (set(first)|set(truth)):
        raise ValueError("Missing data or overlap with development set")
    signs,world=read("tsr"),read("world")
    def dual(k):
        primary=tsr.candidates(signs[k],.35)
        return primary or tsr.supplement(tsr.candidates(world[k],.25,False),dino[k],.35)
    old_proposals={k:dual(k) for k in dino}
    old_proposals.update(read("indnew"))
    expanded={k for k,h in old_proposals.items() if h and h[0]["expanded"]}
    frame,clip=read("third/frame"),read("third/scene")
    if set(frame)!=set(clip) or set(frame)!=set(truth)|expanded:
        raise ValueError("Incomplete two-route replay")
    for hits in (frame,clip):
        if any(h.get("expanded") and "scene_support" not in h for row in hits.values() for h in row):
            raise ValueError("Unverified supplemental hit")
    audit=read("dedup")
    if (hashlib.sha256((root/"dedup.json").read_bytes()).hexdigest()!=
            "5b827a559a6aa76bc38fd3074bc439e54512d7e56a71ca7453c0628e0ec6d4b0"
            or set(audit["bad"]) & used):
        raise ValueError("Training overlap audit changed")
    excluded={k for k,item in read("third/frozen").items() if item["sha"] in audit["bad"]}
    for key in excluded:
        del truth[key]
    if len(truth)!=22 or sum(truth.values())!=12:
        raise ValueError("Incomplete independent annotations")
    results=dict(contract=tsr.contract(),freeze=freeze,baseline=previous,
                 excluded=sorted(excluded),training_sources=audit["train"],
                 parity=all(bool(frame[k])==bool(clip[k]) for k in frame))
    for key,source,labels,observed in (
            ("development_frame","legacy",{k:bool(gt[k]) for k in legacy},frame),
            ("development_clip","dino",{k:bool(gt[k]) for k in dino},clip),
            ("prior_frame","indframe",first,frame),("prior_clip","indold",first,clip),
            ("independent_frame","third/indframe",truth,frame),
            ("independent_clip","third/indold",truth,clip)):
        new={k:observed[k] if k in observed else old_proposals[k] for k in labels}
        baseline=read(source)
        if key.startswith("independent"):
            if set(baseline)!=set(truth)|excluded:
                raise ValueError("Incomplete baseline")
            baseline={k:baseline[k] for k in truth}
        results[key]=compare(labels,baseline,new)
    results["passed"]=results["parity"] and all(r["passed"] for r in results.values()
                                              if isinstance(r,dict) and "passed" in r)
    return results


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("--freeze",required=True)
    parser.add_argument("--baseline",required=True)
    args=parser.parse_args()
    report=evaluate(args.root,args.freeze,args.baseline)
    print(json.dumps(report,default=float,indent=2))
    sys.exit(0 if report["passed"] else 1)
