"""Compare two isolated frame_screen replays, before and after deduplication."""

import argparse
import json
from pathlib import Path


def replay(folder):
    def read(file):
        return json.loads((folder / file).read_text(encoding="utf-8"))

    status = read("result.json")
    frames = read("frames.json")
    rows = read("rows.json")
    selected = {r["path"]: r["sha256"] for r in rows}
    if (
        status["unreadable"]
        or not frames
        or status["scanned"] != len(frames)
        or status["matched"] != len(rows)
        or len(selected) != len(rows)
        or not all(selected.values())
        or not all(frames[k] for k in selected)
        or status["fps"] <= 0
    ):
        raise ValueError(f"Incomplete replay: {folder}")
    return status, frames, selected


def compare(old, new):
    a, x, left = replay(old)
    b, y, right = replay(new)
    if list(x) != list(y):
        raise ValueError("Frame references or order changed")
    for key in (
        "labels",
        "mode",
        "stride",
        "per_second",
        "expand",
        "confidence",
        "similarity",
        "road_evidence",
        "reuse_tags",
        "inference_service",
    ):
        if a["config"].get(key) != b["config"].get(key):
            raise ValueError(f"Condition changed: {key}")
    indices = {p: i for i, p in enumerate(x)}

    def delta(l, r):
        return sorted(indices[k] for k in l.keys() - r.keys())

    prev = {k: v for k, v in x.items() if v}
    curr = {k: v for k, v in y.items() if v}
    return dict(
        frames=len(x),
        before_fps=a["fps"],
        after_fps=b["fps"],
        speed_change_pct=round((b["fps"] / a["fps"] - 1) * 100, 2),
        lost=delta(prev, curr),
        added=delta(curr, prev),
        changed_boxes=[
            indices[p]
            for p in x
            if x[p] and y[p] and [h["box"] for h in x[p]] != [h["box"] for h in y[p]]
        ],
        before_count=len(left),
        after_count=len(right),
        dropped_rows=delta(left, right),
        added_rows=delta(right, left),
        changed_hashes=sorted(
            indices[k] for k in left.keys() & right.keys() if left[k] != right[k]
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.baseline, args.candidate), indent=2))
