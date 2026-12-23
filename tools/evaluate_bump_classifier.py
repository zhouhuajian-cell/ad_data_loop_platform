"""Diagnostic paired results on external frames, never a production permit."""
import argparse
import json
from pathlib import Path
import numpy as np

from train_bump_classifier import metrics


def summarize(training, validation, results, threshold):
    if not training or not validation or not np.isfinite(threshold):
        raise ValueError("empty or invalid experiment")
    for field in ("key", "group"):
        a,b = ({r[field] for r in part} for part in (training, validation))
        if a & b or not all(a | b):
            raise ValueError("missing or overlapping "+field)
    scores = {r["key"]:r for r in results}
    if (len(scores) != len(results) or len(validation) != len(results)
            or set(scores) != {r["key"] for r in validation}):
        raise ValueError("duplicate or incomplete validation results")
    aligned = [scores[r["key"]] for r in validation]
    if any(v["truth"] not in (0,1) or v["truth"] != r["truth"]
           or not np.isfinite(r["score"]) for v,r in zip(validation,aligned)):
        raise ValueError("changed truth or invalid score")
    y = np.array([r["truth"] for r in validation])
    report = dict(groups=len({r["group"] for r in validation}), samples=len(y),
                  reviewed=sum(r.get("label_source")=="human" for r in validation),
                  diagnostic_only=True)
    for stage in ("before","hits"):
        report[stage] = metrics(y,np.array([1 if r[stage] else -1 for r in aligned]))
    routed = np.array([any(h.get("scale")=="local-rubber" for h in r["before"]) for r in aligned])
    report["routed_frames"] = int(routed.sum())
    report["changed_frames"] = sum(bool(r["before"]) != bool(r["hits"]) for r in aligned)
    raw = np.array([r["score"] for r in aligned])-threshold
    report["proposal_only"] = metrics(y,raw)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("training","validation","results","model"):
        parser.add_argument(name,type=Path)
    args = parser.parse_args()
    train,val,out,head = (json.loads(f.read_bytes()) for f in
                          (args.training,args.validation,args.results,args.model))
    print(json.dumps(summarize(train,val,out,head["threshold"]),indent=2))
