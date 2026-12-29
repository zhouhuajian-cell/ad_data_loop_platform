"""RO P1-06. Read metadata only. Never issue a training authorization."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sqlite3
import sys

JOB = "890de4a3a0d44535826c9caf53492da4"
STATE = Path("/data/avsynth/state")
RUNS = Path("/data/models/tsr_sign_global/runs")
ARCHIVE = Path("/mnt/done_data_new/05_tlts/TLTS_overseas/ocr_overseas_label_done")
SOURCE = Path("/opt/ue5_releases/tsr-countries-20261228/ro/sources.json")
REJECT = re.compile(r"pre.?label|predict|model|synthe|simulat|(?:^|[/_-])sim[/_-]|pseudo|auto.?label", re.I)


def require(ok):
    if not ok:
        raise ValueError("invalid or inconsistent evidence")


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs))
    return obj


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(value):
    return isinstance(value, str) and re.fullmatch("[a-f0-9]{64}", value)


def stamp(stem):
    m = re.fullmatch(r"[0-9]+_([0-9]{13})_[0-9]+_[0-9]+", stem)
    if m:
        return int(m[1])
    m = re.fullmatch(r"([0-9]{10})\.?([0-9]{3})", stem)
    if m:
        return int(m[1] + m[2])


def candidates(root, state, source):
    blocked = read(root / "suppress-samples.json")
    require(isinstance(blocked, list) and all(map(sha, blocked)) and len(set(blocked)) == 600)
    blocked = set(blocked)
    trace = read(root / "RO-890de4a3/frame-trace.json")
    ids = {r["frame_id"] for r in trace}
    require(len(ids) == len(trace) == 1948 and all(map(sha, ids)))
    require(len(ids & blocked) == 60)
    task = state / "frame_screen" / JOB
    require(read(task / "status.json")["id"] == JOB)
    paths = read(source)
    require(len(set(paths)) == len(paths) == 24715)
    wanted = ids - blocked
    original = {}
    for row in read(task / "rows.json"):
        key = row["sha256"]
        if key in wanted:
            require(key not in original)
            original[key] = row
    frames = {}
    for part in sorted((root / "scan").glob("part-*.json")):
        for r in read(part):
            key = r.get("sha256")
            if key in blocked or r["state"] != "candidate":
                continue
            require(key in original and key not in frames and r["job"] == JOB)
            require(all(original[key][k] == r[k] for k in ("path", "width", "height")))
            p = PurePosixPath(r["path"])
            require(0 <= r["index"] < len(paths) and paths[r["index"]] == str(p))
            cameras = {x for x in p.parts[:-1] if x.startswith("cam_")}
            ms = stamp(p.stem)
            require(len(cameras) == 1 and ms is not None)
            frames[key] = dict(frame_id=key, camera=cameras.pop(), timestamp_ms=ms,
                               width=r["width"], height=r["height"], source_job=JOB,
                               path_sha256=digest(str(p).encode()))
    require(set(frames) == ids - blocked)
    return frames, blocked


def search(frames, blocked, runs, archive, state):
    counts = Counter()
    hits = {k: set() for k in ("image_sha256", "timestamp_ms", "clip_parent", "clip_timestamp")}
    times = {}
    for k, f in frames.items():
        times.setdefault(f["timestamp_ms"], set()).add(k)

    def compare(key, path):
        if key in blocked:
            return
        require(sha(key))
        if REJECT.search(path):
            counts["rejected"] += 1
            return
        counts["index_rows"] += 1
        if key in frames:
            hits["image_sha256"].add(key)
        ms = stamp(Path(path).stem)
        if ms is not None:
            counts["parseable_time"] += 1
            hits["timestamp_ms"].update(times.get(ms, ()))

    hashes = []
    for file in sorted(runs.glob("*/sources.json")) + sorted(runs.glob("*/copies.jsonl")):
        require(not file.is_symlink() and file.stat().st_size < 100000000)
        data = file.read_bytes()
        hashes.append(digest(data))
        if file.suffix == ".jsonl":
            for line in data.splitlines():
                path, _, key = json.loads(line)
                compare(key, path)
        else:
            obj = json.loads(data, object_pairs_hook=unique)
            for key, entry in obj.get("selected", obj).items():
                compare(key, entry["path"])
    require(len(hashes) >= 3 and counts['index_rows'] > 0)
    batches = [x.name for x in archive.iterdir() if "_overseas_tsr_" in x.name.lower()]
    parents = {}
    for r in read(state / "frame_screen" / JOB / "rows.json"):
        key = r["sha256"]
        if key in frames:
            for part in PurePosixPath(r["path"]).parts[-4:-1]:
                if len(part) >= 12 and not part.startswith("cam_"):
                    parents.setdefault(part, set()).add(key)
    db = state / "clip_flow/clips.db"
    con = sqlite3.connect(db.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        for name, video in con.execute(
                "SELECT name, video FROM clips WHERE active=1 AND lower(video) LIKE '%done_data%'"):
            counts["done_clips"] += 1
            for part in (video.replace(chr(92), "/").split("/") + [name or ""]):
                hits["clip_parent"].update(parents.get(part, ()))
                hits["clip_timestamp"].update(times.get(stamp(Path(part).stem), ()))
    finally:
        con.close()
    require(batches and counts["done_clips"])
    return dict(counts=dict(counts), index_hashes=hashes, batches=len(batches),
                ro_batches=sum(bool(re.search(r"_RO(_|$)", b, re.I)) for b in batches),
                distinct_ms=len(times), matches={k: len(v) for k, v in hits.items()}), hits


def validate(rows, frames, approved):
    require(isinstance(rows, list) and rows and isinstance(approved, dict))
    seen = set()
    for row in rows:
        key = row["frame_id"]
        require(key in frames and key not in seen)
        seen.add(key)
        frame = frames[key]
        require(set(row) == set(frame) | {"origin", "complete", "objects", "review_id"})
        require(all(type(row[k]) is type(v) and row[k] == v for k, v in frame.items()))
        require(row["origin"] == "human_original_tsr" and row["complete"] is True)
        require(isinstance(row["review_id"], str) and row["review_id"].strip())
        raw = json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        require(approved.get(key) == digest(raw))
        boxes = set()
        require(isinstance(row["objects"], list))
        for obj in row["objects"]:
            require(set(obj) == {"bbox", "category"})
            require(isinstance(obj["category"], str) and obj["category"].strip())
            box = obj["bbox"]
            require(isinstance(box, list) and len(box) == 4 and all(type(x) is int for x in box))
            x, y, u, v = box
            require(0 <= x < u <= frame["width"] and 0 <= y < v <= frame["height"])
            require(tuple(box) not in boxes)
            boxes.add(tuple(box))
    return len(seen)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--gaps", action="store_true")
    ap.add_argument("--returns", type=Path)
    ap.add_argument("--approved", type=Path)
    args = ap.parse_args()
    require(bool(args.returns) == bool(args.approved))
    frames, blocked = candidates(args.root, STATE, SOURCE)
    result, hits = search(frames, blocked, RUNS, ARCHIVE, STATE)
    trace = read(args.root / "RO-890de4a3/frame-trace.json")
    result["geometry_unverified"] = sum(r["final"] == "face_geometry_unverified"
                                        for r in trace if r["frame_id"] in frames)
    result.update(candidates=len(frames), suppressed=1948-len(frames),
                  verified_truth=0, training_eligible=False, missing=len(frames))
    if args.returns:
        result["pending_review"] = validate(read(args.returns), frames, read(args.approved))
    if args.gaps:
        result["gaps"] = [dict(frames[k], leads=[n for n in hits if k in hits[n]],
                               reason="no_verified_complete_truth") for k in sorted(frames)]
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("truth search failed: check inputs and bindings")
