"""Compare two isolated frame_screen replays, before and after deduplication."""

import argparse
import json
import math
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
        or not math.isfinite(status["fps"])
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


def router_gate(report, status, minimum_fps=10.0):
    """Conservative paired regression guard, not an absolute accuracy metric."""
    stats = status.get("schedule_stats", {})
    if stats.get("router_frames") != report["frames"] or not status["config"].get(
        "router_sha256"
    ):
        raise ValueError("Not every frame reached the candidate router")
    if any(
        report[k]
        for k in (
            "lost",
            "added",
            "changed_boxes",
            "dropped_rows",
            "added_rows",
            "changed_hashes",
        )
    ):
        raise ValueError("Paired results changed; independent review required")
    if not math.isfinite(report["after_fps"]) or report["after_fps"] < minimum_fps:
        raise ValueError("Insufficient throughput")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--require-router", action="store_true")
    args = parser.parse_args()
    report = compare(args.baseline, args.candidate)
    print(json.dumps(report, indent=2))
    if args.require_router:
        router_gate(report, replay(args.candidate)[0])
