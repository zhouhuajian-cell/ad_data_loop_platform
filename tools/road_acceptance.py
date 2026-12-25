"""Review-only diagnostics and paired release gate for the three road classes."""
from perception_validation import audit, digest, score, read_json
from road_feedback import LABELS, VERSION


def paired(rows, baseline, candidate, policy):
    """Require the same independent full-frame census for both units."""
    if set(policy["classes"])!=set(LABELS):
        raise ValueError("all three road classes are required")
    audit(rows)
    tests=[r for r in rows if r["split"]=="test"]
    if not tests:
        raise ValueError("empty independent split")
    keys={r["sha256"] for r in tests}
    for predictions in (baseline,candidate):
        if set(predictions)!=keys or any(set(p)!=set(LABELS) for p in predictions.values()):
            raise ValueError("each frame requires three complete prediction lists")
    issues=set()
    for row in tests:
        if row.get("origin")!="human" or row.get("complete") is not True or set(row["truth"])!=set(LABELS):
            issues.add("incomplete_frame_census")
        if row.get("sampling")!="independent":
            issues.add("candidate_biased_sample")
        boxes=row.get("boxes")
        if boxes is None or set(boxes)!=set(LABELS) or row.get("boxes_complete") is not True:
            issues.add("missing_dense_boxes")
        elif {k:int(bool(v)) for k,v in boxes.items()}!=row["truth"]:
            raise ValueError("box and frame truth disagree")
    # Do not turn unknown classes into false negatives or true negatives.
    def presence(pred):
        return {r["sha256"]:{l:int(bool(pred[r["sha256"]][l])) for l in r["truth"]} for r in tests}
    frame=score(rows,presence(baseline),presence(candidate),dict(policy,unit="frame"))
    box=None
    if "missing_dense_boxes" not in issues:
        # Train/dev frame labels may have no boxes; audit(rows) above already
        # checks those frames and their groups against the independent split.
        annotated=[dict(r,truth=r["boxes"]) for r in rows if r.get("boxes_complete") and r.get("boxes")]
        box=score(annotated,baseline,candidate,dict(policy,unit="box"))
    for unit,report in (("frame",frame),("box",box)):
        if report:
            issues.update(unit+":"+item for item in report["blocked"])
    return dict(version=VERSION,frame=frame,box=box,eligible=not issues,
                blocked=sorted(issues),inputs=digest(rows),
                baseline=digest(baseline),candidate=digest(candidate))


if __name__=="__main__":
    import argparse
    import json
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("inventory","baseline","candidate","policy","output"):
        parser.add_argument(arg,type=Path)
    args=parser.parse_args()
    report=paired(*[read_json(p) for p in (args.inventory,args.baseline,args.candidate,args.policy)])
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    raise SystemExit(0 if report["eligible"] else 1)
