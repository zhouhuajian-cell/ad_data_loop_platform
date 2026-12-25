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
    def read(name):
        return json.loads((root/(name+".json")).read_bytes())
    if hashlib.sha256((root/"frozen.json").read_bytes()).hexdigest()!=freeze:
        raise ValueError("Independent set changed")
    samples=read("frozen")
    if len({s["sha"] for s in samples.values()})!=len(samples):
        raise ValueError("Duplicate sources")
    for item in samples.values():
        if (type(item["positive"]) is not bool
                or hashlib.sha256(Path(item["path"]).read_bytes()).hexdigest()!=item["sha"]):
            raise ValueError("Invalid source or annotation")
    gt=read("gt")
    signs,world,dino,extra,legacy=map(read,("tsr","world","dino","extra","legacy"))
    if len(gt)!=300 or len(dino)!=64 or len(legacy)!=32 or set(dino)&set(samples) or set(legacy)&set(samples):
        raise ValueError("Missing data or overlap with tuning set")
    if any(set(artifact)!=set(gt) for artifact in (signs,world)):
        raise ValueError("Mismatch in source coverage")
    combined={**extra,**dino}
    def replay(k):
        primary=tsr.candidates(signs[k],.35)
        if primary:
            return primary
        proposals=tsr.candidates(world[k],.25,False)
        return tsr.supplement(proposals,combined[k],.35) if proposals else []
    mining={k:replay(k) for k in gt}
    truth={k:item["positive"] for k,item in samples.items()}
    frame,clip=read("indcandidate"),read("indnew")
    results=dict(contract=tsr.contract(),freeze=freeze,baseline=previous,
                 full=score({k:bool(v) for k,v in gt.items()},mining),
                 parity={k:bool(v) for k,v in frame.items()}=={k:bool(v) for k,v in clip.items()})
    for name,old in (("development_frame",legacy),("development_clip",dino)):
        results[name]=compare({k:bool(gt[k]) for k in old},old,{k:mining[k] for k in old})
    results["independent_frame"]=compare(truth,read("indframe"),frame)
    results["independent_clip"]=compare(truth,read("indold"),clip)
    results["passed"]=results["parity"] and all(results[k]["passed"] for k in
        ("independent_frame","independent_clip","development_frame","development_clip"))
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
