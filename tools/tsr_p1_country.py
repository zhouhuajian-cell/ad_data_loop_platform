"""Offline country calibration. See docs/tsr_p1_country.md for the JSON contract."""
import argparse
import hashlib
import json
import math
import sys
from collections import defaultdict


def token(value):
    if not isinstance(value, str) or not value.strip() or value.strip() != value:
        raise ValueError("expected nonempty trimmed identifier")
    return value


def probability(value):
    if type(value) not in (int, float) or not 0 <= value <= 1:
        raise ValueError("expected finite probability in [0,1]")
    return value


def lower(hits, n):
    """Lower endpoint of a two-sided 95% Wilson interval."""
    if not hits:
        return 0.0
    p, z = hits / n, 1.96
    return (p + z*z/(2*n) - z*math.sqrt((p*(1-p) + z*z/(4*n))/n)) / (1 + z*z/n)


def metrics(rows, threshold, quality):
    counts = dict(tp=0, fp=0, tn=0, fn=0)
    for row in rows:
        predicted = row["score"] >= threshold and row["quality"] >= quality
        actual = row["label"]
        counts[("t" if predicted == actual else "f") + ("p" if predicted else "n")] += 1
    tp, tn = counts["tp"], counts["tn"]
    pos, neg = tp + counts["fn"], tn + counts["fp"]
    return dict(counts, positives=pos, negatives=neg, recall_lower=lower(tp, pos),
                specificity_lower=lower(tn, neg), precision_lower=lower(tp, tp + counts["fp"]))


def floor_score(m):
    return min(m["recall_lower"], m["specificity_lower"], m["precision_lower"])


def evaluate(data):
    if not isinstance(data, dict):
        raise ValueError("expected object")
    country = token(data["country"])
    if len(country) != 2 or not country.isascii() or not country.isalpha() or not country.isupper():
        raise ValueError("expected uppercase two-letter country")
    version = token(data["version"])
    if type(data["existing"]) is not bool or not isinstance(data["withdrawn"], list):
        raise ValueError("invalid existing or withdrawn")
    result = dict(country=country, version=version, existing=data["existing"],
                  auto_release=False, auto_update=False, recommendation=None)
    if version in {token(v) for v in data["withdrawn"]}:
        return dict(result, status="withdrawn")
    quota = data.get("per_stratum", 5)
    seed = token(data.get("seed", "default"))
    if type(quota) is not int or quota < 1 or not isinstance(data["rows"], list):
        raise ValueError("invalid quota or rows")
    strata = defaultdict(list)
    splits = {"dev": [], "accept": [], "audit": []}
    seen = set()
    for row in data["rows"]:
        if not isinstance(row, dict) or row["country"] != country or row["version"] != version:
            raise ValueError("mixed country or version")
        for key in ("id", "digest", "group"):
            identity = key, token(row[key]).casefold()
            if identity in seen:
                raise ValueError("duplicate or leakage: " + key)
            seen.add(identity)
        split = token(row["split"])
        if split not in splits and split != "pool":
            raise ValueError("unknown split")
        score, quality = probability(row["score"]), probability(row["quality"])
        label = row.get("label")
        if label is not None:
            if (split == "pool" or type(label) is not bool or row.get("source") != "human"
                    or row.get("independent") is not True):
                raise ValueError("requires independent human boolean truth outside pool")
            token(row.get("reviewer"))
            splits[split].append(row)
        key = (split, token(row["stratum"]), min(3, int(score*4)), quality >= .75, label is None)
        rank = hashlib.sha256(json.dumps([seed, row["id"]]).encode()).hexdigest()
        strata[key].append((rank, row["id"]))
    result["samples"] = [
        dict(split=k[0], stratum=k[1], score_bin=k[2], high_quality=k[3], unlabeled=k[4],
             population=len(items), ids=[i for _, i in sorted(items)[:quota]])
        for k, items in sorted(strata.items())]
    result["support"] = {
        name: dict(positive=sum(r["label"] for r in rows),
                   negative=sum(not r["label"] for r in rows))
        for name, rows in splits.items()}
    if any(min(result["support"][s].values()) < 20 for s in ("dev", "accept")):
        return dict(result, status="insufficient_truth")
    grid = [(s/20, q/4) for s in range(1, 21) for q in range(5)]
    dev = splits["dev"]
    score, quality = max(grid, key=lambda pair: (
        floor_score(metrics(dev, *pair)), pair[0], pair[1]))
    evidence = result["evidence"] = {
        name: metrics(rows, score, quality) for name, rows in splits.items()}
    for name in ("dev", "accept", "audit"):
        if name == "audit" and min(result["support"][name].values()) < 20:
            return dict(result, status="audit_pending")
        if floor_score(evidence[name]) < .8:
            return dict(result, status=name + "_failed")
    return dict(result, status="manual_review",
                recommendation=dict(min_score=score, min_quality=quality))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="UTF-8 JSON file or - for stdin")
    args = parser.parse_args()
    try:
        if args.input == "-":
            data = json.load(sys.stdin.buffer)
        else:
            with open(args.input, encoding="utf-8") as stream:
                data = json.load(stream)
        print(json.dumps(evaluate(data), allow_nan=False, sort_keys=True))
    except (KeyError, ValueError, TypeError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
