"""Offline, aggregate-only audit of RO candidate evidence."""
import argparse
import json
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path, PurePosixPath

STAGES = ("small", "aspect", "shape", "usable")


def stage(b):
    x, y, right, bottom = b["box"]
    w, h = right - x, bottom - y
    if not (w > 0 and h > 0) or type(b["usable"]) is not bool:
        raise ValueError("Invalid box or usability")
    if min(w, h) < 24:
        return 0
    if not .85 <= w / h <= 1.18:
        return 1
    return 3 if b["usable"] else 2


def iou(a, b):
    x, y, r, s = a
    u, v, w, h = b
    area = max(0, min(r, w) - max(x, u)) * max(0, min(s, h) - max(y, v))
    return area / ((r-x)*(s-y) + (w-u)*(h-v) - area)


def audit(inventory, items, seconds=1, threshold=.3):
    if len(inventory) != len(items) or {r["id"] for r in inventory} != items.keys():
        raise ValueError("Inventory and evidence must be one-to-one")
    passed = defaultdict(list)
    rejected = []
    totals = Counter()
    for row in inventory:
        key = row["id"]
        item = items[key]
        path = PurePosixPath(row["path"])
        stamp = datetime.fromisoformat(row["captured_at"].replace("Z", "+00:00"))
        if (not row["camera"] or not path.is_absolute() or stamp.tzinfo is None
                or not row["image_sha256"] or row["image_sha256"] != item["image_sha256"]):
            raise ValueError("Invalid source, time or image identity")
        source = (row["camera"], path.parent, item["width"], item["height"])
        boxes = item["boxes"]
        levels = [stage(b) for b in boxes]
        if any(b["usable"] != (n == 3) for b, n in zip(boxes, levels)):
            raise ValueError("Usability contradicts size or aspect gate")
        best = max(levels)
        focus = [b["box"] for b, n in zip(boxes, levels) if n == best]
        totals["boxes"] += len(boxes)
        totals[STAGES[best]] += 1
        t = stamp.timestamp()
        if best == 3:
            passed[source].append((t, key, focus))
            totals["usable_boxes"] += len(focus)
        else:
            rejected.append((t, key, source, STAGES[best], focus))

    times = {}
    for source, frames in passed.items():
        frames.sort()
        times[source] = [f[0] for f in frames]

    counts = {name: Counter() for name in (*STAGES[:3], "all")}
    targets = defaultdict(set)
    anchors = defaultdict(list)
    for t, _, source, reason, focus in sorted(rejected):
        dates = times.get(source, [])
        lo = bisect_left(dates, t - seconds)
        hi = bisect_right(dates, t + seconds)
        nearby = passed[source][lo:hi]
        matches = {key for _, key, boxes in nearby
                   if any(iou(a, b) >= threshold for a in focus for b in boxes)}
        category = "matched" if matches else "time_only" if nearby else "none"
        # Fixed first-frame anchors prevent long chains of weak associations.
        new_group = False
        if not matches:
            group = anchors[source, reason, category]
            group[:] = [(date, boxes) for date, boxes in group if t - date <= seconds]
            if not any(iou(a, b) >= threshold for _, boxes in group for a in focus for b in boxes):
                group.append((t, focus))
                new_group = True
        for name in (reason, "all"):
            counts[name][category] += 1
            targets[name].update(matches)
            if new_group:
                counts[name][category + "_groups"] += 1
    for name, count in counts.items():
        count["distinct_targets"] = len(targets[name])
    return dict(seconds=seconds, iou=threshold, totals=totals, rejected=counts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    root = parser.parse_args().directory
    inventory = json.loads((root / "inventory.json").read_bytes())
    items = json.loads((root / "ro-evidence.json").read_bytes())["items"]
    for window, cut in [(1, .3), (.5, .3), (1.1, .3), (2, .3), (1, .1), (1, .5)]:
        print(json.dumps(audit(inventory, items, window, cut)))
