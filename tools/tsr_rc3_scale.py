"""Read-only RC3 box recall by apparent size.

python -B tools/tsr_rc3_scale.py V3_RUN RC3_RUN/review/PIN

All assignment is global within an image before counting GT by size. fixed_max
keeps the original detector_box coordinates (including back/reject proposals).
It is an oracle for those exact proposals, not a limit on relocalized boxes or
on a detector with different sampling, filtering or NMS.
"""
import argparse
from bisect import bisect_right
from collections import Counter
import hashlib
import json
import math
from pathlib import Path

from PIL import Image

if __package__:
    from .tsr_acceptance import pairs
    from .tsr_mining import iou
    from .tsr_v3_freeze import COUNTRIES
else:
    from tsr_acceptance import pairs
    from tsr_mining import iou
    from tsr_v3_freeze import COUNTRIES


BINS = ("<8", "8-16", "16-32", ">=32")
STAGES = ("primary", "added", "candidates", "auto_front", "fixed_max", "bucket_max")


def _bin(box, size):
    x, y, right, bottom = box
    projected = min(right - x, bottom - y) * 960 / max(size)
    return BINS[bisect_right((8, 16, 32), projected)]


def _maximum(graph):
    """Indices of GT covered by a maximum-cardinality proposal/GT matching."""
    owner = {}
    for start in range(len(graph)):
        # Follow alternating paths iteratively, avoiding recursion for crowded frames.
        todo = [start]
        via = {start: None}
        while todo:
            left = todo.pop()
            for right in graph[left]:
                if right not in owner:
                    while left != start:
                        owner[right] = left
                        left, right = via[left]
                    owner[right] = start
                    todo.clear()
                    break
                previous = owner[right]
                if previous not in via:
                    via[previous] = left, right
                    todo.append(previous)
    return set(owner)


def _valid_box(box):
    return (len(box) == 4 and all(math.isfinite(x) for x in box)
            and box[0] < box[2] and box[1] < box[3])


def _frame(counts, objects, proposals, size):
    truth = [dict(box=obj["box"], idx=i) for i, obj in enumerate(objects)]
    if any(not _valid_box(g["box"]) for g in truth):
        raise ValueError("invalid GT geometry")
    for h in proposals:
        if (h["decision"] not in ("front", "review", "back", "reject")
                or not 0 <= h["score"] <= 1 or not _valid_box(h["box"])
                or not _valid_box(h["detector_box"])):
            raise ValueError("invalid RC3 proposal")
    bins = [_bin(g["box"], size) for g in truth]
    for key in bins:
        counts[key]["gt"] += 1

    raw = [dict(h, box=h["detector_box"]) for h in proposals]
    auto = [h for h in proposals if h["decision"] == "front"]
    # Preserve the SDK's preference for front over review on equal scores.
    candidates = auto + [h for h in proposals if h["decision"] == "review"]
    for stage, hits in (("primary", [h for h in raw if not h.get("detail")]),
                        ("added", raw), ("candidates", candidates), ("auto_front", auto)):
        for gt, _, _ in pairs(truth, hits, .5):
            counts[bins[gt["idx"]]][stage] += 1

    graph = []
    for h in raw:
        edges = [(iou(g["box"], h["box"]), g["idx"]) for g in truth]
        graph.append([idx for overlap, idx in sorted(edges, reverse=True) if overlap >= .5])
    for idx in _maximum(graph):
        counts[bins[idx]]["fixed_max"] += 1
    # A single proposal can be compatible with GT from different bins. Each
    # standalone maximum below is valid individually, but cannot be summed.
    for key in set(bins):
        subset = [[i for i in edges if bins[i] == key] for edges in graph]
        counts[key]["bucket_max"] += len(_maximum(subset))


def _summary(counts):
    gt = counts["gt"]
    required = 9 * gt // 10 + 1 if gt else 0
    out = dict(gt=gt, target_tp_90=required)
    for stage in STAGES:
        tp = counts[stage]
        out[stage] = dict(tp=tp, fn=gt-tp, r=tp/gt if gt else None,
                          missing_to_90=max(0, required-tp),
                          gap_pp_90=max(0, 90-100*tp/gt) if gt else None)
    return out


def _country(counts):
    total = sum(counts.values(), Counter())
    total["bucket_max"] = total["fixed_max"]
    return dict(total=_summary(total), **{b: _summary(counts[b]) for b in BINS})


def analyze(v3_dir, review_pin_dir):
    """Return a JSON-compatible dict without modifying the input directories."""
    root = Path(v3_dir) / "holdout-all"
    review = Path(review_pin_dir)
    manifest = (root / "test.json").read_bytes()
    pin = hashlib.sha256(manifest).hexdigest()
    frozen = json.loads(manifest)
    if set(frozen) != set(COUNTRIES):
        raise ValueError("expected eight overseas countries and a separate RO group")
    scores = None
    if (review / "scores.json").is_file():
        scores = json.loads((review / "scores.json").read_bytes())
        if scores["test"] != pin or scores["release"] != review.name:
            raise ValueError("replay/test pin mismatch")
    seen = set()
    countries = {}
    overseas = {key: Counter() for key in BINS}
    for cc in COUNTRIES:
        rows = frozen[cc]
        proposals = json.loads((review / (cc + ".json")).read_bytes())
        if not rows or set(proposals) != {row["sha"] for row in rows}:
            raise ValueError("incomplete prediction coverage for " + cc)
        counts = {key: Counter() for key in BINS}
        for row in rows:
            sha = row["sha"]
            if sha in seen or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
                raise ValueError("duplicate or invalid frame identity")
            seen.add(sha)
            path = root / (sha + ".jpg")
            if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
                raise ValueError("holdout image changed: " + sha)
            with Image.open(path) as im:
                _frame(counts, row["objects"], proposals[sha], im.size)
        countries[cc] = _country(counts)
        if scores is not None:
            for label, stage in (("countries", "candidates"), ("automatic", "auto_front")):
                check = scores[label][cc]["iou50"]
                if any(countries[cc]["total"][stage][k] != check[k] for k in ("tp", "fn")):
                    raise ValueError("SDK count mismatch for " + cc + "/" + stage)
        if cc != "RO":
            for key in BINS:
                overseas[key].update(counts[key])
    countries["INT8"] = _country(overseas)
    return dict(test=pin, release=review.name, iou=.5, target=.9, long_edge=960,
                diagnostic_only=True, countries=countries, notes=[
                    "Size is min(GT width, height) * 960 / max(image width, height). "
                    "Bins include the lower edge and exclude the upper edge.",
                    "primary and added use detector_box before refinement and filtering. "
                    "candidates includes review. auto_front excludes review.",
                    "fixed_max is an oracle only for the exact unfiltered detector_box set. "
                    "It does not bound recall after geometry or proposal changes.",
                    "fixed_max buckets count a single global assignment. bucket_max optimizes "
                    "each size separately and is not additive. INT8 excludes RO.",
                ])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("v3_dir", type=Path)
    parser.add_argument("review_pin_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(analyze(args.v3_dir, args.review_pin_dir), indent=2, allow_nan=False))
