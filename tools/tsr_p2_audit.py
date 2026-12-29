"""Reproduce P2 triage without loading weights or using any original annotation as a prediction."""
import argparse
from collections import Counter
import json
from pathlib import Path

if __package__:
    from . import tsr_p2_scene as scene, tsr_p2_source as src
else:
    import tsr_p2_scene as scene
    import tsr_p2_source as src

STAGES = ("clip", "siglip", "mapillary", "delta", "independent")


def evidence(root, ids, observations_sha, judge_sha):
    """Inputs are pinned by the operator's recorded inference receipts, never by uploaded review data."""
    stamp = json.loads(src.checked(root / "complete.json", observations_sha))
    identity = json.loads(src.checked(root / "identity.json", stamp["identity"]))
    src.require(identity["source_manifest"] == src.PIN and identity["task_pin"] == src.TASK_PIN
                and identity["reserved"] == src.RESERVED and identity["count"] == len(ids)
                and identity["smoke"] is False and set(stamp["files"]) == set(STAGES),
                "wrong inference cohort")
    samples = {fid: {} for fid in ids}
    for name in STAGES + ("judge",):
        pin = judge_sha if name == "judge" else stamp["files"][name]
        raw = src.checked(root / (name + ".json"), pin)
        group = src.package._load(raw)
        if name == "judge":
            m = group["identity"]
            src.require(m["source_manifest"] == src.PIN and m["smoke"] is False
                        and m["observer"] == identity["code"]["tsr_p2_observe.py"]
                        and m["source_code"] == identity["code"]["tsr_p2_source.py"],
                        "unbound independent answers")
        else:
            src.require(group["identity"] == stamp["identity"], "unbound observation")
        src.require(group["rows"].keys() == samples.keys(), "incomplete frame evidence")
        for fid, row in group["rows"].items():
            samples[fid][name] = row
    return samples


def summarize(rows):
    return dict(
        frames=len(rows), policy=scene.POLICY, training_eligible=False, source=src.PIN,
        status=Counter(r["status"] for r in rows.values()),
        reasons=Counter(r["reason"] for r in rows.values()),
        scenes=Counter(r["scene"]["label"] for r in rows.values()),
        basis=Counter(r["scene"]["basis"] for r in rows.values()),
        original_sign_vote=Counter(r["sign"] for r in rows.values()),
        original_family=Counter(r["hints"]["family"] for r in rows.values()),
        missing_truth=sum(r["coverage"]["status"] == "missing_truth" for r in rows.values()),
        remaining_frames=sum(bool(r["coverage"]["remaining_targets"]) for r in rows.values()),
        remaining_targets=sum(r["coverage"]["remaining_targets"] for r in rows.values()),
        overlap=sum("candidate_occlusion" in r["coverage"]["issues"] for r in rows.values()),
        delta_frames=sum(bool(r["delta"]["affected"]) for r in rows.values()),
        core_frames=sum(bool(r["delta"]["core"]) for r in rows.values()),
        extra_frames=sum(bool(r["hints"]["extra"]) for r in rows.values()),
        extra=sum(len(r["hints"]["extra"]) for r in rows.values()),
        weak=sum(len(r["hints"]["weak"]) for r in rows.values()))


def run(package, root, observations_sha, judge_sha, *, full=True):
    data = src.records(package, full=full)
    inputs = evidence(root, data, observations_sha, judge_sha)
    rows = {k: scene.classify_record(data[k], inputs[k]) for k in sorted(data)}
    summary = summarize(rows)
    summary.update(observations_sha256=observations_sha, judge_sha256=judge_sha,
                   policy_sha256=src.file_sha(Path(scene.__file__)))
    src.require(len(rows) == sum(summary["status"].values()) == summary["missing_truth"]
                and all(r["training_eligible"] is False for r in rows.values()), "frame totals")
    return dict(summary=summary, rows=rows)


def compare(data, rows, reference):
    """A separate, sample-only cross-check. Never used for ranking or selection."""
    def sample(speeds, stride):
        names = {"speed_limit_" + str(n) for n in speeds}
        return sorted(k for k, r in data.items() if r["objects"][0]["class"] in names)[::stride]
    ids = set(sample([110, 120, 130], 3) + sample([10, 15, 20, 25, 30, 35], 5))
    src.require(len(ids) == len(reference) == 46 and {r["frame_id"] for r in reference} == ids,
                "wrong visual sample")
    table = Counter()
    for ref in reference:
        actual = ref["scene"]
        src.require(actual in ("divided_fast", "built_up", "other", "unclear"), "unknown reference")
        prediction = rows[ref["frame_id"]]["scene"]["label"]
        table[actual, "other" if prediction == "open_road" else prediction] += 1
    scored = {(a, b): n for (a, b), n in table.items() if "unclear" not in (a, b)}
    return dict(frames=len(ids), comparable=sum(scored.values()),
                agreed=sum(n for (a, b), n in scored.items() if a == b),
                matrix={a + "/" + b: n for (a, b), n in sorted(table.items())})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("package", type=Path)
    ap.add_argument("observations", type=Path)
    ap.add_argument("observations_sha")
    ap.add_argument("judge_sha")
    ap.add_argument("--reference", type=Path)
    args = ap.parse_args()
    audit = run(args.package, args.observations, args.observations_sha, args.judge_sha)
    out = args.observations / "audit.json"
    src.put(out, audit)
    print(json.dumps(audit["summary"], sort_keys=True))
    print("audit", src.file_sha(out))
    if args.reference:
        sample = src.read(args.reference)
        print(json.dumps(compare(src.records(args.package, full=False), audit["rows"], sample)))
