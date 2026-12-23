"""Read-only regression of reviewed video frames. No task or tag writes."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

import bump_stream
import perception_bump
import source_frames


def cases(manifest, directory, job):
    reader = source_frames.reader()
    sources = {reader.source_id(str(p)): str(p) for p in directory.glob("*.mp4")}
    with manifest.open(encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            name = row["frame"]
            key, index = Path(name).stem.rsplit("_", 1)
            video = sources[key]
            ref = reader.video_ref(video, reader.version(video), int(index), name)
            yield ref, row["sha256"], int(row["user_confirmed_speed_bump"]), False
    decisions = {}
    for name, answer in (("approved", 1), ("excluded", 0)):
        for digest in json.loads((job / (name+".json")).read_bytes()):
            if digest in decisions:
                raise ValueError("conflicting decisions")
            decisions[digest] = answer
    for row in json.loads((job / "rows.json").read_bytes()):
        digest = row["sha256"]
        if digest in decisions:
            yield row["path"], digest, decisions.pop(digest), True
    if decisions:
        raise ValueError("missing reviewed frames")


def replay(items, saved=None):
    import cv2
    import torch
    cv2.setNumThreads(1)
    torch.set_num_threads(3)
    if not items or len({row[1] for row in items}) != len(items):
        raise ValueError("empty or duplicate regression cases")
    cached = {}
    if saved:
        cached = {row["sha256"]: row for row in json.loads(saved.read_bytes())}
        if set(cached) != {key for _, key, _, prior in items if prior}:
            raise ValueError("specialist snapshot and review set differ")
    counts = Counter()
    def record(key, expected, hits):
        counts[("TP" if hits else "FN") if expected else ("FP" if hits else "TN")] += 1
        if bool(expected) != bool(hits):
            print("mismatch", key, flush=True)
    fresh = [row for row in items if row[1] not in cached]
    for start in range(0, len(fresh), 6):
        batch = fresh[start:start+6]
        images, meta = [], []
        for path, key, _, _ in batch:
            im, info = bump_stream.read(path, None, (384, 384, 3))
            if bump_stream.delivery_digest(im) != key:
                raise ValueError("frame content changed")
            images.append(im)
            meta.append(info)
        hits = perception_bump.detect(images, meta)
        for (_, key, expected, _), row in zip(batch, hits):
            record(key, expected, row)
    for path, key, expected, _ in items:
        if key not in cached:
            continue
        row = cached[key]
        if path != row["path"] or not row["hits"]:
            raise ValueError("invalid cached specialist hit")
        im = bump_stream.raw_rgb(path)
        if bump_stream.delivery_digest(im) != key:
            raise ValueError("frame content changed")
        perception_bump.fuse(perception_bump._encoder(), [im], [row["hits"]], [True])
        record(key, expected, row["hits"])
    print(json.dumps(dict(version=perception_bump.VERSION, full=len(fresh),
                          cached=len(cached), counts=counts)))
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--review-job", type=Path, required=True)
    parser.add_argument("--saved-specialist", type=Path, help="Optional pre-fusion hits for the review job")
    args = parser.parse_args()
    results = replay(list(cases(args.manifest, args.directory, args.review_job)), args.saved_specialist)
    raise SystemExit(int(bool(results["FN"] or results["FP"])))
