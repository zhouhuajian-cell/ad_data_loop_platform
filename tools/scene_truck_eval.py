"""Score complete frozen truck cohorts, including clips with no proposals."""
import argparse
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3

import perception_engine as engine
import perception_pipeline as core
from clip_calibration import FROZEN, cohort
from scene_calibration import inventory, labels, counts, metrics, evaluate
from scene_mining import _record, mine_events
from scene_truck import VERSION, QUESTION
from perception_validation import digest,read_json


class Snapshot:
    def get(self,uid):
        if self.clip["uid"]!=uid:
            raise ValueError("wrong clip")
        return self.clip


def run(source,manifest,reviews,model,split,out,calibration=None,diagnostic=False):
    inventory(manifest,FROZEN)
    _,size,members=cohort("truck50" if split=="calibration" else "truck100")
    rows=[r for r in manifest["rows"] if r["scene"]=="back_truck" and r["split"]==split]
    if len(rows)!=size or digest(rows)!=members:
        raise ValueError("frozen cohort mismatch")
    if split=="test" and not calibration:
        raise ValueError("freeze calibration before testing")
    review_hash=digest(reviews.read_text(encoding="utf8"))
    truth=labels(rows,reviews)
    out.mkdir(exist_ok=False,parents=True)
    index=Snapshot()
    judge=engine.MultiFrameJudge(model)
    policy=VERSION+":"+digest(QUESTION)
    if split=="test":
        expected=dict(scene="back_truck",model=judge.identity,policy=policy,manifest=FROZEN)
        if calibration["identity"]!=expected or calibration["build"]!=core.release_id():
            raise ValueError("model or configuration differs from frozen calibration")
        if calibration["threshold"] is None and not diagnostic:
            raise ValueError("no eligible threshold; formal test blocked")
    bundle=dict(scene="back_truck",model=judge.identity,policy=policy,clips={})
    stages={k:{} for k in ("legacy","proposals","support")}
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        for i,r in enumerate(rows,1):
            uid=r["uid"]
            item=db.execute("""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
                FROM clips c JOIN evidence_records e USING(id) JOIN detail d USING(id)
                WHERE c.id=? AND c.active=1 AND c.src_hash=e.source_hash""",(uid,)).fetchone()
            if not item or item["src_hash"]!=r["source_hash"] or digest(item["video"])!=r["video"]:
                raise ValueError("changed video")
            index.clip=clip=_record(item)
            if [x.get("source_sha256") for x in clip["frames"]]!=r["frames"]:
                raise ValueError("changed frames")
            baseline=int(any(h["code"]=="back_truck" for h in clip["presets"]))
            events=mine_events(clip,dict(code="back_truck"))
            if baseline and not events:
                raise ValueError("lost original proposal")
            votes=[engine.review_event(index,event,judge,QUESTION) for event in events]
            stages["legacy"][uid]=baseline
            stages["proposals"][uid]=int(bool(events))
            stages["support"][uid]=int(any(v["vote"]=="support" for v in votes))
            bundle["clips"][uid]=dict(source_hash=r["source_hash"],frames_sha256=digest(r["frames"]),
                                        baseline=baseline,votes=votes)
            if i%10==0:
                print("processed",i,flush=True)
    if digest(reviews.read_text(encoding="utf8"))!=review_hash:
        raise ValueError("review revision changed")
    raw=json.dumps(bundle,allow_nan=False)
    (out/"predictions.json").write_text(raw)
    bundle=json.loads(raw)  # Normalize integer frame keys before sealing.
    if diagnostic:
        if split!="test":
            raise ValueError("diagnostic comparison is for held-out data only")
        # Score the pre-existing double-Yes decision exactly once, without
        # fitting, ranking, selecting a threshold or allowing release.
        report=dict(identity=expected,calibration_sha256=digest(calibration),
                    predictions_sha256=digest(bundle),reviews_sha256=review_hash,
                    samples=len(rows),threshold=None,decision="double_yes",review_only=True,
                    eligible=False,issues=["diagnostic_only"])
    else:
        report=evaluate(manifest,FROZEN,"back_truck",split,reviews,bundle,calibration)
    report.update(build=core.release_id(),stages={name:metrics(counts(truth,x)) for name,x in stages.items()},
                  votes=dict(Counter(v["vote"] for r in bundle["clips"].values() for v in r["votes"])))
    (out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print(report["stages"],report["votes"],report["threshold"],digest(report))


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("split",choices=["calibration","test"])
    for name in ("source","manifest","reviews","model","out"):
        cli.add_argument(name,type=Path)
    cli.add_argument("--calibration",type=Path)
    cli.add_argument("--calibration-digest")
    cli.add_argument("--diagnostic",action="store_true",help="fixed double-Yes scores; never a release permit")
    args=cli.parse_args()
    sealed=read_json(args.calibration) if args.calibration else None
    if args.split=="test" and (not sealed or digest(sealed)!=args.calibration_digest):
        raise ValueError("test requires matching sealed calibration")
    if args.diagnostic and args.split!="test":
        cli.error("diagnostic requires test")
    run(args.source,read_json(args.manifest),args.reviews,args.model,args.split,args.out,sealed,args.diagnostic)

