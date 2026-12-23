"""Reconcile frozen, pre-review predictions with decisions in frame cleaning."""
import argparse
import hashlib
import json
from pathlib import Path

DEVELOPMENT = "7292b7baf95d4c4fb9e3e6f545c42337"
HISTORICAL = {97: "d42cfb89da2747a68b91a983089a150c",
              210: "16d4e5e01b3b41fa8e3bde24bbacf5b3"}


def read(path):
    return json.loads(path.read_bytes())


def complete_review(job, keys, yes, no, record):
    """Apply an explicit batch verdict only to the exact reviewed snapshot."""
    digest = hashlib.sha256("\n".join(sorted(keys)).encode()).hexdigest()
    if (record["job"] != job or len(keys) != record["count"]
            or record["sorted_keys_sha256"] != digest or not yes <= keys or not no <= keys):
        raise ValueError("batch verdict does not match the review task")
    approved = set(record["approved"])
    if not approved <= keys or yes - approved or no & approved:
        raise ValueError("batch verdict conflicts with saved decisions")
    return approved, keys - approved


def compare(predictions, baseline, approved, excluded):
    keys = {r["key"] for r in predictions}
    if not keys or len(keys) != len(predictions) or not baseline <= keys:
        raise ValueError("invalid prediction set")
    if approved & excluded or (approved | excluded) - keys:
        raise ValueError("conflicting or foreign reviews")
    selected = {r["key"] for r in predictions if r["hits"]}
    pending = keys - approved - excluded
    report = dict(total=len(keys), selected=len(selected), pending=len(pending),
                  lost_confirmed=sorted((baseline & approved) - selected), passed=False)
    def metrics(hits):
        tp, fp = len(hits & approved), len(hits & excluded)
        return dict(tp=tp, fp=fp, fn=len(approved)-tp,
                    precision=tp/len(hits) if hits else None,
                    recall=tp/len(approved) if approved else None)

    if pending:
        reviewed = approved | excluded
        report["reviewed_only"] = dict(total=len(reviewed), baseline=metrics(baseline & reviewed),
                                       candidate=metrics(selected & reviewed))
        return report
    old, new = metrics(baseline), metrics(selected)
    # On the two historical candidate lists the baseline selected every
    # frame. This measures retention within that list, never corpus recall.
    report.update(baseline=old, candidate=new)
    from perception_validation import compare as compare_pr
    counts = [(m["tp"], m["fp"], m["fn"], len(excluded)-m["fp"]) for m in (old,new)]
    report["non_regression"] = (not report["lost_confirmed"] and new["tp"] >= old["tp"]
                                and new["fp"] <= old["fp"])
    report["issues"] = compare_pr(counts)["issues"]
    report["passed"] = report["non_regression"] and not report["issues"]
    return report


def development_cases(folder):
    import replay_bump_cases as replay
    source = Path(read(folder/"config.json")["source_root"]).parent/"建图"
    manifest = Path(__file__).resolve().parents[1]/"docs/bump_review_20261223.csv"
    return list(replay.cases(manifest, source, folder))


def freeze(root, frozen):
    """Replay the unfiltered source pixels once. No feedback or tag lookup."""
    import bump_stream as stream
    import perception_bump as bump
    import perception_pipeline as core
    import cv2
    import torch
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    frozen.mkdir(mode=0o700, parents=True, exist_ok=False)
    files = {}
    groups = {74: development_cases(root/DEVELOPMENT)}
    for size, job in HISTORICAL.items():
        groups[size] = [(r["path"], r["sha256"], None, False) for r in read(root/job/"rows.json")]
    for size, items in groups.items():
        if len(items) != size or len({r[1] for r in items}) != size:
            raise ValueError("incomplete or duplicate cases")
        predictions = []
        for i in range(0,size,6):
            batch = items[i:i+6]
            images, metadata = [], []
            for path, key, _, _ in batch:
                im, meta = stream.read(path, None, (384,384,3))
                if stream.delivery_digest(im) != key or not hasattr(im, "_bump_route"):
                    raise ValueError("source changed or router missing")
                images.append(im)
                metadata.append(meta)
            hits = bump.detect(images, metadata)
            if len(hits) != len(batch):
                raise ValueError("incomplete inference")
            for (_, key, truth, _), row in zip(batch, hits):
                predictions.append(dict(key=key, truth=truth, hits=row))
        raw = json.dumps(predictions).encode()
        (frozen/f"{size}.json").write_bytes(raw)
        files[str(size)] = hashlib.sha256(raw).hexdigest()
    binding = dict(release=core.release_record("frame-clean"), files=files)
    (frozen/"binding.json").write_text(json.dumps(binding),encoding="utf-8")


def evaluate(root, frozen):
    binding = read(frozen/"binding.json")
    import perception_pipeline as core
    core.check_release(binding["release"])
    reports = {}
    positives, negatives = set(), set()
    for size, job in {74: DEVELOPMENT, **HISTORICAL}.items():
        folder = root/job
        raw = (frozen/f"{size}.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != binding["files"][str(size)]:
            raise ValueError("changed predictions")
        predictions = json.loads(raw)
        if size == 74:
            cases = development_cases(folder)
            keys = {key for _, key, _, _ in cases}
            yes = {key for _, key, truth, _ in cases if truth}
            no = keys - yes
            if len(yes) != 65 or any((r["key"] in yes) != bool(r["truth"]) for r in predictions):
                raise ValueError("development labels changed")
            baseline = yes  # RC1 passed all 74 development cases.
        else:
            keys = {r["sha256"] for r in read(folder/"rows.json")}
            yes = set(read(folder/"approved.json"))
            no = set(read(folder/"excluded.json")) if (folder/"excluded.json").exists() else set()
            if size == 210:
                record = read(Path(__file__).resolve().parents[1]/"docs/bump_review_210.json")
                yes, no = complete_review(job, keys, yes, no, record)
            baseline = keys
        if len(keys) != size or keys != {r["key"] for r in predictions}:
            raise ValueError("review snapshot differs from replay")
        if positives & no or negatives & yes:
            raise ValueError("same frame reviewed differently across batches")
        positives.update(yes)
        negatives.update(no)
        reports[size] = compare(predictions, baseline, yes, no)
    return reports


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("frozen", type=Path)
    parser.add_argument("--freeze", action="store_true", help="run inference into a new directory")
    args = parser.parse_args()
    if args.freeze:
        freeze(args.root, args.frozen)
    results = evaluate(args.root, args.frozen)
    print(json.dumps(results, indent=2))
    raise SystemExit(0 if all(r["passed"] for r in results.values()) else 1)
