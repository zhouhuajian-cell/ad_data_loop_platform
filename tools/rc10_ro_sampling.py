"""Sample RO replay paths for blind full-frame annotation.

Share only blind.json. Keep design.json private until labels are frozen.
No row can also mean a duplicate, unreadable or skipped image. Reconcile
processing status before scoring. Apply frame weights to matched TP, FP and
FN totals before taking ratios. Never treat missing annotations as negatives.
"""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path


def sample(sources, rows, per_cell=30, seed=20261229):
    """Select without replacement by seeded hash rank within each stratum."""
    if not isinstance(per_cell, int) or per_cell < 1:
        raise ValueError("positive per-cell quota required")
    if not sources or len(set(sources)) != len(sources):
        raise ValueError("expected unique source paths")
    paths = set(sources)
    candidates = set()
    for row in rows:
        path = row["path"]
        if path not in paths or path in candidates:
            raise ValueError("unknown or duplicate candidate")
        if not isinstance(row["hits"], list) or not row["hits"]:
            raise ValueError("expected hit-only replay rows")
        candidates.add(path)

    groups = defaultdict(list)
    excluded = 0
    for path in paths:
        if "/无用数据/" in path:
            excluded += 1
            continue
        match = re.search(r"/RO/20260916/Vin_device_2M/(0916-(?:[1-9]|10))/", path)
        if not match:
            raise ValueError(f"unexpected RO batch in {path}")
        groups[match[1], path in candidates].append(path)
    if not groups or not candidates or candidates == paths:
        raise ValueError("check replay coverage")
    if len({hit for _, hit in groups}) != 2:
        raise ValueError("need both eligible candidates and non-candidates")

    def rank(domain, path):
        return hashlib.sha256(f"{domain}|{seed}|{path}".encode()).hexdigest()

    strata, blind, key = [], [], {}
    for (batch, candidate), pool in sorted(groups.items()):
        size = len(pool)
        n = min(size, per_cell)
        cell = dict(batch=batch, candidate=candidate, population=size, sampled=n,
                    probability=n / size, weight=size / n)
        strata.append(cell)
        for path in sorted(pool, key=lambda p: rank("draw", p))[:n]:
            uid = rank("blind", path)
            blind.append(dict(id=uid, path=path))
            key[uid] = cell
    blind.sort(key=lambda item: item["id"])
    return blind, dict(seed=seed, per_cell=per_cell, excluded=excluded,
                       strata=strata, by_id=key)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("sources", "rows", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--seed", type=int, default=20261229)
    parser.add_argument("--per-cell", type=int, default=30)
    args = parser.parse_args()
    blind, design = sample(*(json.loads(p.read_bytes()) for p in (args.sources, args.rows)),
                           per_cell=args.per_cell, seed=args.seed)
    args.output.mkdir(parents=True, exist_ok=False)
    for name, data in (("blind", blind), ("design", design)):
        (args.output / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
