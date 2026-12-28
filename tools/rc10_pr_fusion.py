"""Read-only RC10M replay. Pipe to CPU Python -B on the frozen run host."""
import json
import math
from itertools import product
from pathlib import Path
from typing import NamedTuple

ROOT = Path("/data/models/tsr_sign_global/runs")
ARM = ROOT / "rc10_1228/serial1/rc10m"
ANN = ROOT / "tsr-recovery-rc8-20261227"
# dashboard/static/tsr-loop/countries.json at fd371ed
COUNTRY = dict(BR=.85, DE=.85, AT=.92, CZ=.90, RU=.47, SK=.74, TH=.92)


class Policy(NamedTuple):
    support: float = .4
    face: float = .5
    surround: float = 0.
    isolated_tile: float = 0.
    cut: float = .89


def logit(x):
    x = min(.9999, max(.0001, x))
    return math.log(x / (1 - x))


def confidence(hit, p):
    views = hit["scores"]
    if hit["detection"] != max(views.values()):
        raise ValueError("inconsistent detection")
    z = logit(hit["detection"]) + p.support * (len(views) - 1)
    z += p.face * min(3.5, max(-4., logit(hit["face_score"])))
    if p.surround:
        z += p.surround * min(3.5, max(-4., logit(hit["surround_score"])))
    if views.keys() == {"tile"}:
        z -= p.isolated_tile
    return 1 / (1 + math.exp(-min(30., max(-30., z))))


def iou(a, b):
    x, y, r, s = a
    l, t, u, v = b
    inter = max(0, min(r, u) - max(x, l)) * max(0, min(s, v) - max(y, t))
    return inter / ((r-x)*(s-y) + (u-l)*(v-t) - inter) if inter else 0.


def prepare(row, hits):
    labels = row["labels"]
    valid = []
    for h in hits:
        if h.get("decision") in ("back", "reject") or h.get("simulation_only"):
            continue
        box = h["box"]
        matches = sorted(((iou(box, g), j) for j, g in enumerate(labels["front"])),
                         reverse=True)
        matches = [j for overlap, j in matches if overlap >= .5]
        x, y, u, v = box
        if not matches and any(l <= (x+u)/2 <= r and t <= (y+v)/2 <= b
                               for l, t, r, b in labels["ignore"]):
            continue
        valid.append((h, matches))
    return row["country"], len(labels["front"]), valid


def indexed(path):
    result = {}
    with path.open() as stream:
        for line in stream:
            row = json.loads(line)
            if row["sha"] in result:
                raise ValueError(f"duplicate sha in {path}")
            result[row["sha"]] = row
    return result


def load(name):
    labels = indexed(ANN / "negcal1/negative.jsonl" if name == "background"
                     else ANN / "panels1" / (name + ".jsonl"))
    features = indexed(ARM / "features" / (name + ".jsonl"))
    if features.keys() != labels.keys():
        raise ValueError(f"unpaired {name}")
    return {k: prepare(row, features[k]["hits"]) for k, row in labels.items()}


def counts(tp, predicted, actual):
    return dict(tp=tp, fp=predicted-tp, fn=actual-tp,
                p=tp/predicted if predicted else None, r=tp/actual if actual else None)


def rank(rows, policy):
    for code, n, hits in rows:
        yield code, n, sorted(((confidence(h, policy), ids) for h, ids in hits),
                              key=lambda pair: -pair[0])


def evaluate(rows, policy, country=False):
    return measure(rank(rows, policy), policy.cut, country)


def measure(rows, threshold, country=False):
    images = positives = selected = correct = truth = predictions = matched = 0
    for code, n, ranked in rows:
        images += 1
        positives += n > 0
        truth += n
        cut = COUNTRY.get(code, .89) if country else threshold
        used = set()
        accepted = False
        for score, ids in ranked:
            if score < cut:
                break
            accepted = True
            predictions += 1
            for j in ids:
                if j not in used:
                    used.add(j)
                    break
        matched += len(used)
        selected += accepted
        correct += bool(used)  # Wrong-only positive images contribute both FP and FN.
    return dict(n=images, image=counts(correct, selected, positives),
                box=counts(matched, predictions, truth))


def fit(calibration, background):
    rows = list(calibration) + list(background)
    best = None
    for weights in product((0., .4, .8), (0., .25, .5, .75, 1.),
                           (0., .2, .4), (0., .5, 1.)):
        ranked = list(rank(rows, Policy(*weights)))
        for cut in range(98, 29, -1):
            p = Policy(*weights, cut/100)
            metrics = measure(ranked, p.cut)
            image, box = metrics["image"], metrics["box"]
            if min(image["p"] or 0, box["p"] or 0) < .95:
                continue
            key = image["r"], image["p"], box["r"], box["p"]
            if best is None or key > best[0]:
                best = key, p
    if best is None:
        raise ValueError("no feasible calibration policy")
    return best[1]


def main():
    cal, bg = load("calibration"), load("background")
    if cal.keys() & bg.keys():
        raise ValueError("overlapping development panels")
    check = Policy(cut=.30)
    measured = evaluate(list(cal.values()) + list(bg.values()), check)["box"]
    empty = evaluate(bg.values(), check)["image"]
    print("check", measured, empty, flush=True)
    if (measured["tp"], measured["fp"], measured["fn"], empty["fp"]) != (2286, 446, 453, 12):
        raise ValueError("frozen replay mismatch")
    candidate = fit(cal.values(), bg.values())
    print("fixed", candidate, flush=True)
    for name in ("calibration", "background", "native", "external", "site"):
        data = cal if name == "calibration" else bg if name == "background" else load(name)
        if name in ("native", "external", "site") and (data.keys() & (cal.keys() | bg.keys())):
            raise ValueError("development leakage")
        if name == "calibration":
            print("combined", evaluate(list(cal.values()) + list(bg.values()), candidate))
        for suffix, rows in [("", list(data.values())),
                             ("-RO", [r for r in data.values() if r[0] == "RO"])]:
            for mode, p in [("default", Policy()), ("country", Policy()), ("fusion", candidate)]:
                print(name+suffix, mode, json.dumps(evaluate(rows, p, mode == "country")))


if __name__ == "__main__":
    main()
