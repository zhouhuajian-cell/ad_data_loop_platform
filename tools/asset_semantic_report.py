"""Join revision-level review votes back to every file, retaining unresolved semantics."""
import argparse,json
from collections import Counter
from pathlib import Path

FAMILIES={"speed":"maximum_speed_limit","mandatory":"mandatory_direction",
          "warning":"warning","prohibition":"prohibition","parking":"parking","stop":"stop"}


def classify(row,vote,numeric):
    if row["status"]=="blocked":return "blocked"
    if row["status"]=="verified_material":return "verified_material"
    if not vote or not vote.get("votes"):return "missing_votes"
    label=vote.get("consensus")
    if not label or label.startswith("unrelated"):return "review_disagreement"
    path=Path(row["path"])
    if row["kind"]=="obj":expected=row.get("category")
    elif row["kind"]=="gnd":expected=path.parent.name
    else:expected=FAMILIES.get(path.stem.split("_")[0])
    if not expected:return "review_unknown_claim"
    if expected!=label:return "review_mismatch"
    if row.get("claimed_speed") is not None:
        if not numeric or not numeric["agreement"] or numeric["claimed_speed"]!=row["claimed_speed"]:
            return "review_digits"
    if row["issues"]:return "review_structure"
    return "machine_supported"


def report(source,votes,speeds,out):
    lookup={(r["kind"],r["sha256"]):r for r in map(json.loads,votes.open())}
    numbers={(r["path"],r["sha256"]):r for r in map(json.loads,speeds.open())}
    counts=Counter()
    with out.open("x") as f:
        for row in map(json.loads,source.open()):
            key=row.get("sha256")
            vote=lookup.get((row["kind"],key))
            result=classify(row,vote,numbers.get((row["path"],key)))
            counts[(row["kind"],result)]+=1
            print(json.dumps(dict(row,review=result,consensus=(vote or {}).get("consensus"))),file=f)
    return {k:dict((r,n) for (kind,r),n in counts.items() if k==kind) for k in ("tsr","obj","gnd")}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("source","votes","speeds","out"):parser.add_argument(name,type=Path)
    print(json.dumps(report(**vars(parser.parse_args())),indent=2))
