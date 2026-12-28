"""Offline RO scoring. See docs/ro-blind-eval.md."""
import argparse
import json
import math
import random
import re
import sys
from collections import defaultdict
from pathlib import Path


def require(condition):
    if not condition:
        raise ValueError("invalid input")


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def digest(value):
    require(re.fullmatch("[0-9a-f]{64}", value))
    return value


def integer(value):
    require(type(value) is int and value >= 0)
    return value


def rectangle(box):
    x, y, r, b = map(integer, box)
    require(isinstance(box, list) and x < r <= 1920 and y < b <= 1080)
    return box


def validate(state):
    require(state["frozen"] is True)
    integer(state["revision"])
    ids = state["ids"]
    records = state["annotations"]
    require(isinstance(ids, list) and len(ids) == len(set(ids)) == 600)
    require(set(ids) == records.keys())
    for key, row in records.items():
        digest(key)
        require(isinstance(row["boxes"], list) and isinstance(row["ignore"], list))
        require(row["status"] == ("positive" if row["boxes"] else "empty"))
        for box in row["boxes"] + row["ignore"]:
            rectangle(box)


def iou(a, b):
    w, h = (max(0, min(a[i+2], b[i+2]) - max(a[i], b[i])) for i in (0, 1))
    union = sum((r-x)*(t-y) for x, y, r, t in (a, b)) - w*h
    return w*h / union


def counts(row, predictions):
    truth = row["boxes"]
    used = set()
    fp = 0
    for pred in sorted(predictions, key=lambda p: -p["score"]):
        box = pred["box"]
        matches = sorted(((iou(box, g), j) for j, g in enumerate(truth)),
                         reverse=True)
        eligible = [j for overlap, j in matches if overlap >= .5]
        x, y, r, b = box
        if not eligible and any(l <= (x+r)/2 <= u and t <= (y+b)/2 <= v
                                for l, t, u, v in row["ignore"]):
            continue
        for j in eligible:
            if j not in used:
                used.add(j)
                break
        else:
            fp += 1
    tp = len(used)
    return (int(bool(tp)), int(not tp and fp > 0), int(not tp and bool(truth)),
            tp, fp, len(truth)-tp)


def predictions(evidence, task, model):
    summary = evidence["summary"]
    require(task and model and summary["task_id"] == task and summary["model"] == model)
    require(summary["cut"] == .89 and summary["state"] == "review")
    require(integer(summary["planned"]) == integer(summary["scanned"]) == 24715)
    require(integer(summary["matched"]) == 10091 and integer(summary["excluded"]) == 1904)
    require(integer(summary["available"]) == len(evidence["items"]) == 8187)
    result = {}
    for item in evidence["items"].values():
        sha = digest(item["image_sha256"])
        require(sha not in result and (item["width"], item["height"]) == (1920, 1080))
        boxes = item["boxes"]
        require(isinstance(boxes, list) and boxes)
        for pred in boxes:
            rectangle(pred["box"])
            score = pred["score"]
            require(type(score) in (float, int) and .89 <= score <= 1)
        require(item["score"] == max(p["score"] for p in boxes))
        result[sha] = boxes
    require(sum(map(len, result.values())) == 19456)
    return result


def cell(s):
    require(isinstance(s["batch"], str) and s["batch"] and type(s["candidate"]) is bool)
    n = integer(s["population"])
    require(n >= 30 and integer(s["sampled"]) == 30)
    require(s["weight"] == n/30 and s["probability"] == 30/n)
    return s["batch"], s["candidate"]


def groups(state, design, check, evidence, task, model):
    validate(state)
    ids = state["ids"]
    require(set(ids) == design["by_id"].keys() == check.keys())
    require(design["per_cell"] == 30 and design["excluded"] == 3773)
    strata = {cell(s): s for s in design["strata"]}
    require(len(strata) == len(design["strata"]) == 20)
    require(len({batch for batch, hit in strata}) == 10)
    require(sum(s["population"] for s in strata.values()) == 20942)
    require(sum(s["population"] for (batch, hit), s in strata.items() if hit) == 8187)
    index = predictions(evidence, task, model)
    seen = set()
    rows = defaultdict(list)
    for key in sorted(ids):
        s = design["by_id"][key]
        group = cell(s)
        require(strata[group] == s)
        info = check[key]
        sha = digest(info["sha"])
        require(sha not in seen and info["cache_verified"] is True)
        seen.add(sha)
        require(info["hit"] is s["candidate"] is (sha in index))
        rows[group].append(counts(state["annotations"][key], index.get(sha, [])))
    require(all(len(rows[k]) == 30 for k in strata))
    return [(strata[k]["population"]/30, rows[k]) for k in sorted(strata)]


def totals(data, rng=None):
    sums = [0.] * 6
    for weight, rows in data:
        sample = rows if rng is None else rng.choices(rows, k=len(rows))
        for i, column in enumerate(zip(*sample)):
            sums[i] += weight * sum(column)
    return sums


def ratio(tp, errors):
    return tp/(tp+errors) if tp+errors else None


def report(data, repeats, seed):
    require(repeats >= 100)
    point = totals(data)
    rng = random.Random(seed)
    draws = [totals(data, rng) for _ in range(repeats)]
    result = dict(seed=seed, repeats=repeats)
    for name, i in (("image", 0), ("box", 3)):
        result[name] = dict(zip(("tp", "fp", "fn"), point[i:i+3]))
        for label, j in (("precision", i+1), ("recall", i+2)):
            values = sorted(ratio(d[i], d[j]) for d in draws if d[i]+d[j])
            n = len(values)
            interval = ([values[math.ceil(p*n)-1] for p in (.025, .975)]
                        if n == repeats else None)
            result[name][label] = dict(value=ratio(point[i], point[j]), ci95=interval, valid=n)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("frozen", "design", "check", "evidence", "task", "model"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--repeats", type=int, default=2000)
    args = parser.parse_args()
    try:
        state = read(args.frozen)
        validate(state)  # Never open private files for an unfinished review.
        data = groups(state, read(args.design), read(args.check), read(args.evidence),
                      args.task, args.model)
        output = report(data, args.repeats, args.seed)
        output["revision"] = state["revision"]
        print(json.dumps(output, allow_nan=False))
    except (ValueError, TypeError, KeyError, AttributeError, OSError, OverflowError, RecursionError):
        sys.exit("评分失败，请检查冻结状态、文件完整性、任务与模型绑定及抽样参数。")


if __name__ == "__main__":
    main()
