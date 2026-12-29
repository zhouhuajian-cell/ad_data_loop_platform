"""Rank a single trusted P0 country catalog. No rendering or QC decisions."""
import hashlib
import math
import re
from collections import Counter


def _band(side):
    if side is None:
        return "unknown"
    return "small" if side < 48 else "medium" if side < 96 else "large"


def _counts():
    return dict(attempts=0, rendered=0, passed=0)


def history(results):
    """Aggregate target attempts. Attach items.frame as result['frame'] for full strata."""
    stats = {}
    countries = set()
    for result in results:
        frame = result.get("frame") or result.get("record", {}).get("frame", {})
        if frame.get("country"):
            countries.add(frame["country"])
        targets = {t["target_id"]: t for t in frame.get("targets", [])}
        for attempt in result["attempts"]:
            objects = {(o["target_id"], o["material"]): o
                       for o in attempt.get("objects", [])}
            for entry in attempt["targets"]:
                name = entry["material"]
                tid = entry["target_id"]
                obj = objects.get((tid, name))
                target = targets.get(tid, {})
                shape = target.get("shape") or (obj or {}).get("shape", "unknown")
                box = target.get("box") or (obj or {}).get("source_bbox")
                side = min(box[2]-box[0], box[3]-box[1]) if box else None
                row = stats.setdefault(name, dict(_counts(), strata={}))
                sha = entry.get("material_sha256")
                if sha and row.setdefault("sha256", sha) != sha:
                    raise ValueError("mixed material revisions")
                cell = row["strata"].setdefault(shape, {}).setdefault(_band(side), _counts())
                for counts in (row, cell):
                    counts["attempts"] += 1
                    counts["rendered"] += int(obj is not None)
                    counts["passed"] += int(obj is not None and attempt["passed"])
    if len(countries) > 1:
        raise ValueError("mixed country history")
    return stats


def gaps(quota, used):
    """Positive remaining slots only. An empty quota permits nothing."""
    remaining = {}
    for name, goal in (quota or {}).items():
        if type(goal) is not int or goal < 0:
            raise ValueError("expected nonnegative integer quota")
        left = goal - used.get(name, 0)
        if left > 0:
            remaining[name] = left
    return remaining


def _rate(row, shape, side):
    # Smooth whole-plan acceptance conditional on rendering. Geometry failures
    # often affect every material on the same frame.
    rate = (row.get("passed", 0) + 1) / (row.get("rendered", 0) + 10)
    cells = row.get("strata", {}).get(shape, {})
    if side is not None:
        cell = cells.get(_band(side), {})
        rate = (cell.get("passed", 0) + 10 * rate) / (cell.get("rendered", 0) + 10)
    return rate


def rank(pools, shape, seed, history, used, quota=None, limit=8, *, short_side=None):
    """Return original catalog entries. Caller accounts for concurrent reservations."""
    remaining = gaps(quota, used)
    if limit <= 0:
        return []
    scored = []
    for item in pools.get(shape, []):
        name = item["material"]
        if item.get("shape", shape) != shape or (quota is not None and name not in remaining):
            continue
        if re.search(r"(?<!\d)(?:18|19)\d{2}(?!\d)", name):
            continue
        sha = item["sha256"]
        row = history.get(name, {})
        if row.get("sha256", sha) != sha:
            row = {}
        rate = _rate(row, shape, short_side)
        deficit = remaining.get(name, 0)
        weight = rate * (1 + math.log1p(deficit)) / (1 + used.get(name, 0))
        # Deterministic exponential race gives unseen assets a chance.
        digest = hashlib.sha256((str(seed) + ":" + sha).encode()).digest()
        u = (int.from_bytes(digest[:6], "big") + 1) / (2**48 + 1)
        scored.append((-math.log(u) / weight, name, item))
    selected = []
    seen = set()
    for _, _, item in sorted(scored, key=lambda x: x[:2]):
        if item["sha256"] not in seen:
            selected.append(item)
            seen.add(item["sha256"])
            if len(selected) == limit:
                break
    return selected
