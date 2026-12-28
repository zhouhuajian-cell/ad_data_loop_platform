"""Join RO shape and offline pixel checks. No model or delivery claims."""
from collections import Counter
import json
from pathlib import Path
import sys

SHAPES = {"square", "circle", "triangle"}


def join(rows, fits, trials):
    keys = {(r["sha"], tuple(b)): r["group"] for r in rows for b in r["boxes"]}
    if len(keys) != sum(len(r["boxes"]) for r in rows):
        raise ValueError("duplicate manifest key")
    lookup = {k: {} for k in keys}
    for r in trials:
        k = r["sha"], tuple(r["box"])
        if k not in keys or r["shape"] in lookup[k] or r["shape"] not in SHAPES:
            raise ValueError("unexpected trial")
        if r["stage"] not in {"source", "render", "protected", "pixel"}:
            raise ValueError("invalid stage")
        if r["stage"] == "pixel" and (r["status"], r["reason"]) != ("unchecked", "model_unavailable"):
            raise ValueError("unexpected QC contract")
        lookup[k][r["shape"]] = r
    if any(t.keys() != SHAPES for t in lookup.values()):
        raise ValueError("missing trials")
    seen = set()
    out = {}
    for mode in ("shape", "loose"):
        buckets = {s: [] for s in ("screen", "rendered", "protected", "pixel", "unique")}
        failures = Counter()
        seen.clear()
        for r in fits:
            k = r["sha"], tuple(r["box"])
            if k in seen or keys[k] != r["group"] or r["std_shape"] != "unknown":
                raise ValueError("unexpected fit")
            seen.add(k)
            shape = r[mode]
            if shape == "unknown":
                continue
            tr = lookup[k][shape]
            buckets["screen"].append(k)
            if tr["stage"] != "source":
                buckets["rendered"].append(k)
            if tr["stage"] in ("protected", "pixel"):
                buckets["protected"].append(k)
            if tr["stage"] == "pixel":
                buckets["pixel"].append(k)
                if sum(x["stage"] == "pixel" for x in lookup[k].values()) == 1:
                    buckets["unique"].append(k)
            else:
                failures[tr["reason"]] += 1
        if seen != keys.keys():
            raise ValueError("missing fits")
        out[mode] = {s: dict(boxes=len(ks), frames=len({k[0] for k in ks}),
                             groups=len({keys[k] for k in ks})) for s, ks in buckets.items()}
        out[mode]["failed_boxes"] = failures
    return out


if __name__ == "__main__":
    root = Path(sys.argv[1])
    print(json.dumps(join(*(json.loads((root / (name + ".json")).read_bytes())
                            for name in ("subset", "fit", "render"))), indent=2))
