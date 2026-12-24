"""Calibrate on explicitly reviewed clips only. Never use the test shard for tuning."""
import argparse
import csv
import math
from pathlib import Path

from perception_validation import compare, digest, metrics, read_json


def inventory(manifest,expected):
    if digest(manifest)!=expected:
        raise ValueError("frozen inventory changed")
    known=set()
    sessions={}
    for row in manifest["rows"]:
        if row["split"] not in ("calibration","test") or not row["frames"] or not row["session"]:
            raise ValueError("invalid partition")
        if sessions.setdefault(row["session"],row["split"])!=row["split"]:
            raise ValueError("session leakage")
        for key in [row["uid"],row["video"],*row["frames"]]:
            if not key or key in known:
                raise ValueError("duplicate frame, clip or video")
            known.add(key)


def labels(rows,file):
    reference={r["uid"]:r for r in rows}
    answers={}
    with file.open(encoding="utf-8-sig",newline="") as f:
        for data in csv.DictReader(f):
            if data["scene"]!=rows[0]["scene"]:
                continue
            uid=data["uid"]
            if uid not in reference or uid in answers:
                raise ValueError("foreign or duplicate clip")
            if data["truth"] not in ("0","1") or not data["reviewer"].strip():
                raise ValueError("missing human review")
            y=int(data["truth"])
            if y and not 0<=int(data["start_frame"])<=int(data["end_frame"])<len(reference[uid]["frames"]):
                raise ValueError("invalid event boundaries")
            answers[uid]=y
    if set(answers)!=set(reference) or set(answers.values())!={0,1}:
        raise ValueError("need full review including both classes")
    return answers


def counts(y,pred):
    if set(y)!=set(pred):
        raise ValueError("missing predictions")
    return [sum(y[k]==a and pred[k]==b for k in y) for a,b in ((1,1),(0,1),(1,0),(0,0))]


def scores(rows,bundle):
    records=bundle["clips"]
    if set(records)!={r["uid"] for r in rows}:
        raise ValueError("every clip needs a result, including explicit empty detections")
    out={}
    for row in rows:
        uid=row["uid"]
        item=records[uid]
        if item["source_hash"]!=row["source_hash"] or item["frames_sha256"]!=digest(row["frames"]):
            raise ValueError("stale clip")
        if type(item["baseline"])!=int or item["baseline"] not in (0,1):
            raise ValueError("invalid baseline")
        values=[]
        for vote in item["votes"]:
            if (not math.isfinite(vote["log_odds"]) or type(vote["order_agreement"])!=bool
                    or vote.get("model")!=bundle["model"] or vote.get("uid")!=uid
                    or vote.get("source_hash")!=row["source_hash"] or len(vote["votes"])!=3
                    or not all(0<=v<=1 for v in vote["votes"])
                    or not math.isclose(sum(vote["votes"]),1.,abs_tol=1e-5)):
                raise ValueError("invalid score")
            if vote["order_agreement"] and vote["votes"][2]<max(vote["votes"][:2]):
                values.append(vote["log_odds"])
        out[uid]=max(values,default=None)
    return out


def curve(y,values):
    if set(y)!=set(values) or set(y.values())!={0,1}:
        raise ValueError("unaligned or single-class calibration")
    points=[]
    for t in sorted({v for v in values.values() if v is not None},reverse=True):
        score=metrics(counts(y,{k:int(v is not None and v>=t) for k,v in values.items()}))
        points.append(dict(score,threshold=t,fpr=score["fp"]/(score["fp"]+score["tn"])))
    eligible=[p for p in points if min(p["p"],p["r"])>=.85]
    best=max(eligible,key=lambda p:(p["r"],p["p"]),default=None)
    return dict(points=points,threshold=best["threshold"] if best else None)


def evaluate(manifest,expected,scene,split,reviews,bundle,calibration=None):
    inventory(manifest,expected)
    rows=[r for r in manifest["rows"] if r["scene"]==scene and r["split"]==split]
    if len(rows)<(50 if split=="calibration" else 100):
        raise ValueError("insufficient sample size")
    if bundle["scene"]!=scene or not bundle["model"] or not bundle["policy"]:
        raise ValueError("wrong scene or model")
    values=scores(rows,bundle)
    identity=dict(scene=scene,model=bundle["model"],policy=bundle["policy"],manifest=expected)
    result=dict(identity=identity,predictions_sha256=digest(bundle),reviews_sha256=digest(reviews.read_text(encoding="utf8")),
                samples=len(rows),review_only=True,missing_score=sum(v is None for v in values.values()))
    if split=="calibration":
        truth=labels(rows,reviews)
        operating=curve(truth,values)
        if min(sum(truth.values()),len(rows)-sum(truth.values()))<10:
            operating.update(threshold=None,blocked="insufficient_class_support")
        return dict(result,positives=sum(truth.values()),**operating)
    if split!="test" or not calibration or calibration["identity"]!=identity or calibration["threshold"] is None:
        raise ValueError("no matching calibrated operating point")
    threshold=calibration["threshold"]
    predicted={k:int(v is not None and v>=threshold) for k,v in values.items()}
    baseline={k:r["baseline"] for k,r in bundle["clips"].items()}
    truth=labels(rows,reviews)
    comparison=compare([counts(truth,baseline),counts(truth,predicted)])
    if min(sum(truth.values()),len(rows)-sum(truth.values()))<10:
        comparison["issues"].append("insufficient_class_support")
    hours=sum(r["duration"] for r in rows)/3600
    if not math.isfinite(hours) or hours<=0:
        raise ValueError("invalid exposure")
    return dict(result,threshold=threshold,calibration_sha256=digest(calibration),
                sampled_hours=hours,false_positive_clips_per_hour=comparison["candidate"]["fp"]/hours,
                comparison=comparison)


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("split",choices=["calibration","test"])
    cli.add_argument("scene")
    cli.add_argument("expected")
    for opt in ("manifest","reviews","bundle","output"):
        cli.add_argument(opt,type=Path)
    cli.add_argument("--calibration",type=Path)
    cli.add_argument("--calibration-sha256")
    args=cli.parse_args()
    frozen=read_json(args.calibration) if args.calibration else None
    if args.split=="test" and (not frozen or digest(frozen)!=args.calibration_sha256):
        raise ValueError("missing or changed frozen threshold")
    result=evaluate(read_json(args.manifest),args.expected,args.scene,args.split,args.reviews,
                    read_json(args.bundle),frozen)
    import json
    with args.output.open("x",encoding="utf8") as f:
        json.dump(result,f,allow_nan=False,indent=2)
    print("report",digest(result))
    raise SystemExit(int(result["threshold"] is None or bool(result.get("comparison",{}).get("issues"))))

