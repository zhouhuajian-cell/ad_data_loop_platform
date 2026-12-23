"""Blind evaluation of one isolated native delta. Never deploy from this process."""
import argparse
import os
from pathlib import Path

from incremental_training import checkpoint, example, fingerprint
from perception_learning import atomic
from perception_validation import read_json, score, digest, audit


def assess(folder, root, inputs, baseline, truth, policy, out):
    """Take truth separately and open it only after predictions have been sealed."""
    import incremental_models as models
    info=read_json(folder/"summary.json")
    identity=read_json(folder/"identity.json")
    profile=identity["profile"]
    if folder.name!=info["id"] or digest(identity)!=info["scope"] or identity!=fingerprint(profile):
        raise ValueError("unmatched training build")
    if info["artifact_id"]!=digest([info["scope"],info["id"],info["checkpoint_sha256"]]):
        raise ValueError("unmatched artifact")
    history=read_json(folder/"inventory.json")
    if digest(history)!=info["inventory_sha256"]:
        raise ValueError("modified training inventory")
    temporal=profile["family"]=="temporal"
    if temporal and profile.get("sensors"):
        temporal="sensors"
    unit="event" if temporal else "box"
    label=profile["label"]
    if policy["classes"]!=[label] or policy["unit"]!=unit:
        raise ValueError("unmatched evaluation unit")
    if digest(inputs)!=policy["inputs_sha256"] or digest(baseline)!=policy["baseline_sha256"]:
        raise ValueError("evaluation inputs or baseline changed")
    if not inputs or any("truth" in r or "baseline" in r or r["split"]!="test" for r in inputs):
        raise ValueError("holdout must contain only unlabelled references")
    placeholder=[] if unit=="box" else 0
    audit(history+[dict(r,truth={label:placeholder}) for r in inputs],unit)
    if {r["sha256"] for r in inputs}!=set(baseline):
        raise ValueError("incomplete reference")
    model=models.create(profile,"cpu")
    checkpoint(model,folder,info)
    out.mkdir(parents=True,exist_ok=False)
    predicted={r["sha256"]:{label:models.predict(model,example(r,root,temporal),profile)} for r in inputs}
    sealed=dict(build=info["artifact_id"],contract=policy["contract"],predictions=predicted,
                sha256=digest(predicted))
    atomic(out/"candidate.json",sealed)
    expected=read_json(truth)
    if set(expected)!=set(predicted) or digest(expected)!=policy["truth_sha256"]:
        raise ValueError("holdout truth changed")
    rows=history+[dict(r,truth=expected[r["sha256"]]) for r in inputs]
    result=score(rows,baseline,predicted,policy)
    result["artifact_id"]=info["artifact_id"]
    result["development_status"]=info["status"]
    if info["status"]!="awaiting_acceptance":
        result["blocked"].append("prior_regression_not_passed")
        result["eligible"]=False
    result["production_authorized"]=False
    atomic(out/"report.json",result)
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for arg in ("folder","root","inputs","baseline","truth","policy","out"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    if os.getenv("PERCEPTION_CHANNEL")=="production" or os.getenv("PERCEPTION_SOCKET"):
        p.error("requires an isolated evaluation process")
    result=assess(a.folder,a.root,read_json(a.inputs),read_json(a.baseline),a.truth,read_json(a.policy),a.out)
    print(result["artifact_id"],result["blocked"])
    raise SystemExit(0 if result["eligible"] else 2)
