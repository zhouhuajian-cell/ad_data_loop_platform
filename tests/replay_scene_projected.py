"""Read-only track-presence comparison against a sealed projected reference.
Metrics measure agreement with 3D annotation centers, not human Clip review.
"""
import json
from pathlib import Path
import sys
from contextlib import closing
import sqlite3
import subprocess
import argparse
import os

QUERIES={"行人":"person","货车":"truck","小车":"car","公交车":"bus","骑行者":"rider"}


def metrics(truth,pred):
    tp=len(truth&pred)
    return dict(tp=tp,fp=len(pred-truth),fn=len(truth-pred),
                p=round(tp/len(pred),6) if pred else None,r=round(tp/len(truth),6) if truth else None)


def main():
    p=argparse.ArgumentParser()
    for a in ("tools","source","reference","seal"):
        p.add_argument(a)
    p.add_argument("--baseline")
    p.add_argument("--fresh",type=Path,help="complete raw-only predictions, never used to choose thresholds")
    args=p.parse_args()
    sys.path.insert(0,str(Path(args.tools).resolve()))
    import scene_mining as m
    import scene_language as lang
    from perception_validation import digest
    refs=json.loads(Path(args.reference).read_bytes())["items"]
    if not refs or digest(refs)!=args.seal or len({r["uid"] for r in refs})!=len(refs):
        raise ValueError("unsealed reference")
    if args.baseline:
        import scene_quality
        cmd=[sys.executable,"-B",__file__,args.baseline,args.source,args.reference,args.seal]
        before=json.loads(subprocess.check_output(cmd))
    plans={q:lang.plan_scene(q) for q in QUERIES}
    results={q:{} for q in QUERIES}
    with closing(sqlite3.connect(Path(args.source).resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        for ref in refs:
            uid=ref["uid"]
            row=db.execute("""SELECT c.id,c.video,c.project,c.src_hash,d.payload,e.evidence,e.confirmed,e.policy,e.context
                 FROM clips c JOIN detail d USING(id) JOIN evidence_records e USING(id)
                 WHERE c.active=1 AND c.src_hash=e.source_hash AND c.id=?""",(uid,)).fetchone()
            clip=m._record(row)
            if digest(clip["group"])!=ref["video"] or digest([f["source_sha256"] for f in clip["frames"]])!=ref["frames"]:
                raise ValueError("source mismatch")
            for q,plan in plans.items():
                ev=lang.language_events(clip,plan)
                if not ev:
                    continue
                if args.baseline:
                    best=scene_quality.choose(clip,ev,plan)
                    focus=best["focus"]
                    key=focus.get("frame",best["keyframe"])
                    if key not in {i for event in ev for i in event["observed_frames"]}:
                        raise ValueError("unobserved keyframe")
                    priority=focus["priority"]
                else:
                    key=m.select_events(ev,1)[0]["keyframe"]
                    priority=False
                results[q][uid]=[key,priority]
    if not args.baseline:
        print(json.dumps(results))
        return
    summary=dict(cohort_sha256=args.seal,clips=len(refs),reference="projected LiDAR centers; not human image labels",
                 release_eligible=False,scenes={})
    fresh={}
    if args.fresh:
        import scene_raw
        models=set()
        frames=0
        for ref in refs:
            inputs={k:ref[k] for k in ("uid","video","frames")}
            r=json.loads((args.fresh/(digest(inputs)+".json")).read_bytes())
            if (r["uid"]!=ref["uid"] or r["version"]!=scene_quality.VERSION or r["counts"]["raw_clips"]!=1
                    or r["raw_version"]!=scene_raw.VERSION):
                raise ValueError("inconsistent inference version or inputs")
            models.add(r["model"])
            frames+=r["counts"]["detected_frames"]
            fresh[r["uid"]]=r["answers"]
        if len(models)!=1 or not frames:
            raise ValueError("mixed models or no detections")
        summary.update(raw_model=models.pop(),raw_frames=frames)
    for q,k in QUERIES.items():
        truth={r["uid"] for r in refs if k in r["visible"]}
        original=set(before[q])
        current=set(results[q])
        top={uid for uid,(_,priority) in results[q].items() if priority}
        def aligned(rows):
            return sum(r["uid"] in rows and rows[r["uid"]][0] in r["visible"].get(k,[]) for r in refs)
        summary["scenes"][q]=dict(baseline=metrics(truth,original),current=metrics(truth,current),
            priority_only=metrics(truth,top),changed=len(original^current),
            original_keyframe_matches=aligned(before[q]),new_keyframe_matches=aligned(results[q]))
        if original!=current:
            raise ValueError("unapproved candidate drift: "+q)
        if fresh:
            predictions={uid:[hits[q]["frame"],hits[q]["grade"]=="priority"]
                         for uid,hits in fresh.items() if q in hits}
            prior=summary["scenes"][q]["baseline"]
            after=metrics(truth,set(predictions))
            issues=[metric for metric in ("p","r") if prior[metric] is None or after[metric] is None or
                    after[metric]<prior[metric]]
            summary["scenes"][q].update(raw=metrics(truth,set(predictions)),
                      raw_regression_or_missing=issues,raw_changed=len(original^set(predictions)),
                      raw_priority_only=metrics(truth,{uid for uid,x in predictions.items() if x[1]}),
                      raw_keyframe_matches=aligned(predictions))
    summary["candidate_parity"]=all(v["changed"]==0 for v in summary["scenes"].values())
    summary["raw_pr_non_regression"]=bool(fresh) and not any(
        v["raw_regression_or_missing"] for v in summary["scenes"].values())
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
