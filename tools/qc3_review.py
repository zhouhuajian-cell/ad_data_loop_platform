"""Build a private, review-only queue from paired RC10M square replays."""
from collections import Counter
import json
from pathlib import Path
import sys

BASE = "4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd"
CANDIDATE = "5361405b54d2d0026fc24a72c344a93d120d1f0aeab819ac5c65f25103099bc9"


def compare(before, after):
    fields = ("index","attempt","asset","sha","box","bbox","jpeg_sha","rc10m","pixel")
    seen, queue = set(), []
    for a,b in zip(before,after,strict=True):
        key = (a["index"],a["attempt"])
        if key in seen or any(a[k]!=b[k] for k in fields):
            raise ValueError("unpaired input")
        seen.add(key)
        if (a["model"]["sha256"],b["model"]["sha256"]) != (BASE,CANDIDATE):
            raise ValueError("wrong model pair")
        if a["square_qc"]["defects"] != b["square_qc"]["defects"]:
            raise ValueError("defect evidence changed")
        def state(r):
            loc = r["square_qc"]["location"]
            if type(r["pixel"]) is not bool or type(r["rc10m"]) is not bool:
                raise ValueError("invalid gate")
            if (loc=="original") != (r["status"]=="passed"):
                raise ValueError("inconsistent status")
            if not r["pixel"] or not r["rc10m"]:
                return "none"
            return loc if loc in ("wide","original") else "none"
        old, new = state(a),state(b)
        if not a["pixel"]:
            route = "blocked"
        elif a["square_qc"]["defects"]:
            route = "defect_review"
        elif old=="original":
            route = "retain_original"
        elif new=="original":
            route = "candidate_review"
        elif "wide" in (old,new):
            route = "wide_review"
        else:
            route = "unconfirmed"
        score = b["square_qc"].get("confidence")
        priority = (route=="candidate_review" and type(score) in (int,float)
                    and .75 <= score <= 1.0)
        queue.append(dict(**{k:a[k] for k in fields},baseline=old,candidate=new,
                          candidate_score=score,priority_review=priority,
                          old_class=a["square_qc"]["class_id"],new_class=b["square_qc"]["class_id"],
                          defects=a["square_qc"]["defects"],route=route,
                          semantic="unverified",training_eligible=False))
    return queue


def summary(queue):
    out = {"routes":Counter(r["route"] for r in queue), "priority_review":sum(r["priority_review"] for r in queue)}
    for arm in ("baseline","candidate"):
        for wide in (False,True):
            selected = [r for r in queue if r[arm] in (("original","wide") if wide else ("original",))]
            out[arm+("_with_wide" if wide else "_direct")] = dict(
                pairs=len(selected), targets=len({r["index"] for r in selected}),
                frames=len({r["sha"] for r in selected}))
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1])
    queue = compare(*(json.loads((root/f"qc3-{n}.json").read_bytes()) for n in ("base","replay")))
    if len(queue)!=250 or len({r["index"] for r in queue})!=50 or {r["attempt"] for r in queue}!=set(range(5)):
        raise ValueError("incomplete cohort")
    with (root/"qc3-review-ranked.json").open("x",encoding="utf8") as f:
        json.dump(sorted(queue,key=lambda r:not r["priority_review"]),f,allow_nan=False)
    print(json.dumps(summary(queue),indent=2))
