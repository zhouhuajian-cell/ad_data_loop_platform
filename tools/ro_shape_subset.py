"""Reproduce the RO shape audit groups and withhold entire blind-linked groups."""
import json
import argparse
from pathlib import Path
from collections import defaultdict
from datetime import datetime
from ro_sim_audit import audit, iou, stage


def subset(inventory, items, blind):
    expected = audit(inventory, items)["rejected"]["shape"]
    times = defaultdict(list)
    frames = []
    for row in inventory:
        key = row["id"]
        item = items[key]
        source = (row["camera"], Path(row["path"]).parent, item["width"], item["height"])
        t = datetime.fromisoformat(row["captured_at"].replace("Z", "+00:00")).timestamp()
        best = max(map(stage, item["boxes"]))
        if best == 3:
            times[source].append(t)
        if best == 2:
            boxes = [b["box"] for b in item["boxes"] if stage(b) == 2]
            frames.append((t, key, source, boxes, row))
    groups = []
    anchors = defaultdict(list)
    for t, key, source, boxes, row in sorted(frames):
        if any(abs(t - ts) <= 1 for ts in times[source]):
            continue
        active = anchors[source] = [a for a in anchors[source] if t-a[0] <= 1]
        group = next((g for _, focus, g in active
                      if any(iou(a,b) >= .3 for a in boxes for b in focus)), None)
        if group is None:
            group = len(groups)
            active.append((t, boxes, group))
            groups.append([])
        groups[group].append(dict(group=group, sha=row["image_sha256"], path=row["path"],
                                  boxes=boxes, all_boxes=[b["box"] for b in items[key]["boxes"]]))
    if (len(groups), sum(map(len, groups))) != (expected["none_groups"], expected["none"]):
        raise ValueError("Audit grouping mismatch")
    return [g for g in groups if all(r["sha"] not in blind for r in g)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("snapshot", "check", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    check = json.loads(args.check.read_bytes())
    blind = {a["sha"] for a in check.values() if a["cache_verified"] is True}
    if len(blind) != 600:
        raise ValueError("Incomplete blind manifest")
    groups = subset(json.loads((args.snapshot / "inventory.json").read_bytes()),
                    json.loads((args.snapshot / "ro-evidence.json").read_bytes())["items"], blind)
    rows = [r for g in groups for r in g]
    with args.output.open("x", encoding="utf8") as f:
        json.dump(rows, f)
    print(len(groups), len(rows), sum(len(r["boxes"]) for r in rows))
