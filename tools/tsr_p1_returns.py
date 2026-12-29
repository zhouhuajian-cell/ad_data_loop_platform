"""Controlled offline TSR returns. Trust boundaries in docs/tsr-p1-returns.md."""
import argparse
import json
from pathlib import Path

if __package__:
    from . import tsr_p0_package as package, tsr_p1_truth_search as search
else:
    import tsr_p0_package as package
    import tsr_p1_truth_search as search


def _hash(row):
    return search.digest(json.dumps(row, sort_keys=True, separators=(",", ":"),
                                    allow_nan=False).encode())


def _index(rows, allowed):
    search.require(isinstance(rows, list))
    result = {}
    for row in rows:
        fid = row["frame_id"]
        search.require(fid in allowed and fid not in result)
        result[fid] = row
    return result


def _source(frame, binding):
    # Only read paths from the operator's independent allowlist.
    path = Path(binding["path"])
    expected = {k: frame[k] for k in ("frame_id", "source_job", "camera",
                                      "timestamp_ms", "width", "height")}
    expected["path_sha256"] = search.digest(frame["path"].encode())
    evidence = dict(binding)
    evidence.pop("path")
    search.require(package._json(expected) == package._json(evidence))
    search.require(path.is_absolute() and str(binding["path"]) == frame["path"]
                   and not path.is_symlink() and path.is_file())
    data = path.read_bytes()
    search.require(search.digest(data) == frame["frame_id"])
    package._decode(data, frame)
    return expected, data


def _verify(record, entry, meta, row, review, confirmed):
    fid = meta["frame_id"]

    search.require(confirmed.get(fid) == _hash(review))
    reviewer = package._string(review["review_id"], "review_id")
    search.require(reviewer.strip().casefold() != row["review_id"].strip().casefold())
    shapes = review["shapes"]
    search.require(isinstance(shapes, list) and len(shapes) == len(row["objects"]))
    replacements = [{k: obj[k] for k in ("target_id", "source_bbox", "bbox",
                                          "class", "shape", "material")}
                    for obj in record["objects"]]
    expected = dict(frame_id=fid, review_id=reviewer, truth_sha256=_hash(row),
                    image_sha256=entry["image_sha256"], json_sha256=entry["json_sha256"],
                    shapes=shapes, replacements=replacements)
    search.require(package._json(expected) == package._json(review))
    originals = [{"class": obj["category"], "bbox": obj["bbox"], "shape": shape}
                 for obj, shape in zip(row["objects"], shapes)]
    truth = dict(sha256=fid, trusted=True, complete=True, objects=originals,
                 source="review:" + _hash(review))
    for obj in record["objects"]:
        obj["semantic_verified"] = True
    # P0 checks exact unique source boxes, shape and final box collisions.
    package._xml(package._merge(record, truth, "formal"))
    return truth


def run(packages, output, sources, returns=None, approved=None, reviews=None, confirmed=None):
    """Process disjoint P0 prelabel packages into a fresh private output directory."""
    entries = {}
    for directory in packages:
        root = Path(directory).absolute()
        manifest = package.readback(root)
        search.require(manifest["mode"] == "prelabel")
        for entry in manifest["frames"]:
            fid = entry["frame_id"]
            search.require(fid not in entries)
            entries[fid] = (root, entry)
    search.require(entries and isinstance(sources, dict))
    rows = _index([] if returns is None else returns, entries)
    checks = _index([] if reviews is None else reviews, entries)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    tasks = output / "tasks"
    tasks.mkdir()
    gaps, pending, groups, truth = [], [], {}, {}
    invalid = (ValueError, KeyError, TypeError, AttributeError, OSError, package.cv2.error, OverflowError)
    for fid, (root, entry) in sorted(entries.items()):
        raw = (root / (fid + ".json")).read_bytes()
        search.require(search.digest(raw) == entry["json_sha256"])
        record = package._load(raw)["record"]
        frame = record["frame"]
        try:
            meta, data = _source(frame, sources[fid])
        except invalid:
            gaps.append(dict(frame_id=fid, reason="unverified_source"))
            continue
        reason = "missing_truth"
        try:
            if fid in rows:
                reason = "invalid_truth"
                search.validate([rows[fid]], {fid: meta}, approved)
                reason = "missing_or_invalid_semantics_or_match"
                truth[fid] = _verify(record, entry, meta, rows[fid],
                                     checks[fid], confirmed)
                record["image"] = str(root / (fid + ".jpg"))
                groups.setdefault((frame["country"], frame["camera"]), []).append(record)
                continue
        except invalid:
            pass
        gaps.append(dict(frame_id=fid, reason=reason))
        pending.append(meta)
        (tasks / (fid + ".image")).write_bytes(data)
    (tasks / "frames.json").write_bytes(package._json(pending))
    (output / "gaps.json").write_bytes(package._json(gaps))
    formal = []
    for records in groups.values():
        dest = package.build_package(records, output / "formal", mode="formal", truth=truth)
        result = package.readback(dest)
        search.require(result["mode"] == "formal" and result["training_eligible"] is True)
        formal.append(dest.name)
    summary = dict(frames=len(entries), gaps=len(gaps), tasks=len(pending),
                   verified=len(truth), formal=formal)
    (output / "summary.json").write_bytes(package._json(summary))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("packages", nargs="+", type=Path)
    for name in ("sources", "returns", "approved", "reviews", "confirmed"):
        parser.add_argument("--" + name, type=Path, required=name == "sources")
    args = vars(parser.parse_args())
    directories = args.pop("packages")
    destination = args.pop("output")
    print(json.dumps(run(directories, destination,
                         **{k: search.read(v) for k, v in args.items() if v})))
