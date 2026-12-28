"""Compare three offline single-edit policies on the same frame denominator."""
from pathlib import Path
import json
import sys


def paired(rows, plans, results):
    index = {r["index"]: r for r in rows}
    expected = set()
    if len(index) != len(rows) or len(rows) != len(plans):
        raise ValueError("manifest mismatch")
    fixed, selected, seen = set(), set(), set()
    for row, plan in zip(rows, plans, strict=True):
        i = row["index"]
        if any(row[k] != plan[k] for k in ("index","sha","box","shape")) or plans[i] != plan:
            raise ValueError("misaligned plan")
        if plan["attempts"][0]["stage"] == "pixel":
            fixed.add(i)
        if plan["best"] is not None:
            selected.add(i)
            expected.add((i, plan["best"]))
        if row["primary"] and row["shape"] == "square":
            expected.update((i, j) for j in range(5))
    expected.update((i, 0) for i in fixed)
    baseline, best, squares = set(), set(), set()
    for r in results:
        i, j = key = r["index"], r["attempt"]
        if key in seen or key not in expected:
            raise ValueError("invalid attempt")
        seen.add(key)
        plan = plans[i]
        if (any(r[k] != index[i][k] for k in ("sha","box","shape"))
                or r["asset"] != plan["attempts"][j]["asset"]
                or r["best"] != (j == plan["best"])
                or r["joint"] != bool(r["pixel"] and r["rc10m"] and r["status"] == "passed")):
            raise ValueError("trial mismatch")
        if r["joint"]:
            if j == 0 and i in fixed:
                baseline.add(i)
            if r["best"]:
                best.add(i)
            if index[i]["primary"] and r["shape"] == "square":
                squares.add(i)
    if expected != seen:
        raise ValueError("incomplete comparison")
    def frames(ids):
        return {index[i]["sha"] for i in ids}
    def count(ids):
        return len(ids), len(frames(ids))
    out = {}
    for label, scope in (("all",set(index)),("primary",{i for i,r in index.items() if r["primary"]}),
                         *((s,{i for i,r in index.items() if r["shape"] == s})
                           for s in ("circle","square","triangle"))):
        a, b = scope & baseline, scope & best
        out[label] = dict(total=count(scope), fixed_pixel=count(scope & fixed),
                          best_pixel=count(scope & selected), fixed=count(a), best=count(b),
                          fallback=count(a | b), new_frames=len(frames(b)-frames(a)),
                          lost_frames=len(frames(a)-frames(b)))
    out["primary_square_any"] = count(squares)
    return out


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    def load(name):
        return json.loads((folder / (name + ".json")).read_bytes())
    print(json.dumps(paired(load("replay570"), load("multi"),
                            load("multi-platform") + load("paired-fixed")), indent=2))
