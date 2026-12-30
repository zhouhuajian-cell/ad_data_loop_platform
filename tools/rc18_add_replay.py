"""CPU-only fixed-box RC18 ablation. Reads archived scores, never images or labels outside the archive."""
import argparse
import csv
import sys
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from rc11_metrics import iou, match, rank, short_side


def select(primary, proposals, threshold, rescue):
    small = [(b, s) for b, s in primary if short_side(b) < 24]
    return small + [(b, s) for b, s, eligible in proposals
                    if s >= (.30 if eligible >= rescue else threshold)
                    and all(iou(b, c) < .48 for c, _ in small)]


def augment(primary, candidates, existing_only=False):
    # Scores are on different scales. Preserve primary priority for matching.
    result = list(primary)
    if existing_only and not any(short_side(b) >= 24 for b, _ in primary):
        return result
    for box, score in sorted(candidates, key=lambda d: -d[1]):
        if short_side(box) >= 24 and all(iou(box, other) < .48 for other, _ in result):
            result.append((box, score * .1))
    return result


def stats(labels, det):
    ranked, _ = rank(labels, [dict(box=b, score=s) for b, s in det])
    indices = match(ranked, .5)
    targets = {i for i, b in enumerate(labels["front"]) if short_side(b) >= 24}
    guesses = [(g, box) for (_, box, _), g in zip(ranked, indices) if short_side(box) >= 24]
    # G2 uses separate size masks for box P and R. Strict image hit requires a matched >=24 pair.
    return Counter(n=1, gt=len(targets), pred=len(guesses),
                   tp_gt=len(targets.intersection(indices)),
                   tp_pred=sum(g is not None for g, _ in guesses),
                   actual_img=int(bool(targets)), pred_img=int(bool(guesses)),
                   hit_img=int(any(g in targets for g, _ in guesses)),
                   ef=int(not targets), eh=int(not targets and bool(guesses)))


def pct(num, den):
    return round(100 * num / den, 4) if den else None


def summary(c):
    return dict(c, box_p=pct(c["tp_pred"], c["pred"]), box_r=pct(c["tp_gt"], c["gt"]),
                img_p=pct(c["hit_img"], c["pred_img"]), img_r=pct(c["hit_img"], c["actual_img"]))


def nearest(b, detections):
    overlap, score = 0., 0.
    for other, confidence, *_ in detections:
        ratio = iou(b, other)
        if ratio > overlap:
            overlap, score = ratio, confidence
    return np.float32(overlap), np.float32(score)


class Archive:
    def __init__(self, root):
        self.root = root.resolve()
        if self.root == Path("/mnt") or Path("/mnt") in self.root.parents:
            raise ValueError("expected server-local frozen archive")
        self.old = self.root / "rc15-20261229"
        self.new = self.root / "rc18_20261230"
        self.pins = {}

    def pin(self, path):
        self.pins[str(path.relative_to(self.root))] = hashlib.sha256(path.read_bytes()).hexdigest()
        return path

    def read(self, path):
        return json.loads(self.pin(path).read_bytes())

    def index(self, split):
        data = self.new if split in ("unseen_atcz", "train_rc18") else self.old
        return self.read(data / "cache" / split / "index.json")

    def load(self, split):
        data = self.new if split == "unseen_atcz" else self.old
        rows = self.index(split)
        if split == "road":
            truth = self.read(data / "code/road-review.json")
        elif split == "fresh":
            truth = self.read(data / "locked/fresh.inputs")
        else:
            truth = self.read(data / "locked" / (split + ".json"))
        gold = {t["sha"]: t for t in truth}
        if len(rows) != len(gold) or len(gold) != len(truth) or set(gold) != {r["sha"] for r in rows}:
            raise ValueError("mismatched IDs: " + split)
        v2 = self.read(data / "pred/unseen_atcz/v2.json" if split == "unseen_atcz"
                       else self.root / "v2_eval_20261230" / (split + "_v2.json"))
        scores = [np.load(self.pin(self.new / "rc18_reranker" / f"{split}-{kind}.npy"),
                          allow_pickle=False) for kind in ("scores", "kernel20k")]
        n = sum(len(r["pool"]) for r in rows)
        if any(s.shape != (n,) or not np.isfinite(s).all() or s.min() < 0 or s.max() > 1 for s in scores):
            raise ValueError("score alignment or range: " + split)
        off = 0
        for r in rows:
            t = gold[r["sha"]]
            r["labels"] = dict(front=t.get("front", [g[0] for g in t.get("gt", [])]),
                               ignore=t.get("ignore", []))
            r["cc"] = t.get("subset", r["country"])
            if any(not .1 < score <= 1 for _, score in r["M"]):
                raise ValueError("primary score order assumption violated")
            r["off"] = off
            r["candidate"] = []
            for b, *_ in r["pool"]:
                mo, ms = nearest(b, r["M"])
                vo, vs = nearest(b, v2.get(r["sha"], []))
                support = vs if mo >= .45 and ms >= .85 and vo >= .45 else -1
                r["candidate"].append((b, support))
            off += len(r["pool"])
        return rows, scores


def predictions(row, scores, threshold, rescue):
    return select(row["M"], [(b, float(scores[i]), support)
                              for i, (b, support) in enumerate(row["candidate"], row["off"])],
                  threshold, rescue)


def calibrate(cal):
    rows, (mlp, kernel) = cal
    choices = []
    for weight in (0., .35, .50, .65, .80, 1.):
        scores = weight * kernel + (1 - weight) * mlp
        for threshold in (.50, .54, .58, .62, .66, .70, .74, .78, .82, .86, .90):
            for rescue in (.65, 1.):
                totals = defaultdict(Counter)
                for r in rows:
                    totals[r["cc"]].update(stats(r["labels"], predictions(r, scores, threshold, rescue)))
                total = sum(totals.values(), Counter())
                def metric(c):
                    return min(c["tp_pred"] / c["pred"] / .95, c["tp_gt"] / c["gt"] / .90)
                score = .75 * metric(total) + .25 * min(map(metric, totals.values()))
                choices.append((score, total["tp_pred"] / total["pred"], (weight, threshold, rescue)))
    choices.sort(key=lambda x: -x[0])
    return {"Bal": choices[0][2], "HiP": next(c[2] for c in choices if c[1] >= .958)}


def run(root):
    archive = Archive(root)
    dev = archive.load("cal")
    chosen = calibrate(dev)
    prior = {r["sha"] for s in ("site", "transfer", "train_rc18") for r in archive.index(s)}
    report = {"choices": chosen, "panels": {}, "overlap": {}, "pins": archive.pins}
    for split in ("cal", "hold", "auxiliary", "road", "extended", "fresh", "unseen_atcz"):
        rows, (mlp, kernel) = dev if split == "cal" else archive.load(split)
        totals = defaultdict(lambda: defaultdict(Counter))
        scores = {k: w * kernel + (1 - w) * mlp for k, (w, _, _) in chosen.items()}
        for r in rows:
            primary = r["M"]
            variants = {"M": primary}
            for k, (_, threshold, rescue) in chosen.items():
                cand = predictions(r, scores[k], threshold, rescue)
                variants[k] = cand
                variants["M+" + k] = augment(primary, cand)
                variants["M+" + k + "-existing"] = augment(primary, cand, True)
            groups = ["all", r["cc"]]
            if r["sha"] not in prior:
                groups += ["disjoint", "disjoint-" + r["cc"]]
            for name, det in variants.items():
                counts = stats(r["labels"], det)
                for group in groups:
                    totals[group][name].update(counts)
        report["panels"][split] = {k: {n: summary(c) for n, c in values.items()}
                                   for k, values in totals.items()}
        current = {r["sha"] for r in rows}
        report["overlap"][split] = len(current & prior)
        prior.update(current)
    return report


def export_csv(report, stream):
    fields = ["panel", "group", "variant", "n", "actual_img", "pred_img", "hit_img", "img_p", "img_r",
              "gt", "pred", "tp_gt", "tp_pred", "box_p", "box_r", "ef", "eh"]
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for name, panel in sorted(report["panels"].items()):
        for group, variants in sorted(panel.items()):
            if group.startswith("disjoint") and name != "unseen_atcz":
                continue
            for variant, counts in sorted(variants.items()):
                record = dict(counts)
                if name == "fresh":
                    # No verified labels. Only report how many predictions were emitted.
                    record = {k: counts[k] for k in ("n", "pred_img", "pred")}
                writer.writerow(dict(panel=name, group=group, variant=variant, **record))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Local tsr_sign_global/runs archive")
    parser.add_argument("--csv", action="store_true", help="Print aggregate metrics instead of JSON")
    args = parser.parse_args()
    result = run(args.root)
    if args.csv:
        export_csv(result, sys.stdout)
    else:
        print(json.dumps(result, sort_keys=True, allow_nan=False))
