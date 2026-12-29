"""Frozen RC10M/RC11 panels, local CPU only. See docs/rc11-metrics.md."""
import argparse
import csv
import hashlib
import json
import math
import re
from collections import defaultdict
from itertools import groupby, zip_longest
from pathlib import Path

PANELS = ("native", "external", "site")
MIN_SCORE = .001
PANEL_SHA = "e196099a0bddf4dc3ea5b1a84c87f5b9fa6c1307de25086040b4317c70261e40"
COUNTRY_SHA = "698700efa884dd20d028e126c88d9540934d31c8c2b129b4d384981e57326b30"
REPORT_SHA = "d858354443b585841bac76511cfb24f4411862743ba2ee056f583fb1cfa5f31f"
POLICY_SHA = "acb72cb2299682801dd7c2bb4cdca99b7327ed579dd32b878277e33c0cd7ff2e"
WEIGHT_SHA = "4178ea42ca6b7bb0a6ccbf054671657936e05f974269181a368fe3f059c81bb7"
SCALARS = ("n", "positive", "empty", "empty_fp", "ignored", "ad_areas", "ad_fp",
           "rear_areas", "rear_fp", "fp_frames")
METRICS = ("image", "box", "box75", "box85")


def require(test, message):
    if not test:
        raise ValueError(message)


def checked(path, pin=None):
    raw = path.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    require(pin is None or digest == pin, f"SHA256 mismatch: {path}")
    return raw, digest


def pinned(path, pin):
    return json.loads(checked(path, pin)[0])


def indexed(blob, label):
    items = {}
    for i, line in enumerate(blob.splitlines(), 1):
        row = json.loads(line)
        sha = row.get("sha") if isinstance(row, dict) else None
        require(isinstance(sha, str) and re.fullmatch("[a-f0-9]{64}", sha),
                f"invalid sha: {label}:{i}")
        require(sha not in items, f"duplicate sha: {label}:{i}")
        items[sha] = row
    require(items, f"empty panel: {label}")
    return items


def number(value):
    try:
        return type(value) in (float, int) and math.isfinite(value)
    except OverflowError:
        return False


def valid_box(box):
    return (isinstance(box, list) and len(box) == 4 and all(number(v) for v in box)
            and 0 <= box[0] < box[2] and 0 <= box[1] < box[3])


def iou(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.
    return (w*h) / ((a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - w*h)


def centered(box, areas):
    x, y = (box[0]+box[2])/2, (box[1]+box[3])/2
    return any(l <= x <= r and t <= y <= b for l, t, r, b in areas)


def rank(labels, detections):
    """Stable score order. Keep a potential front match even inside an ignore area."""
    require(isinstance(detections, list), "missing detections (use [] for no detections)")
    for item in detections:
        require(isinstance(item, dict) and valid_box(item.get("box")), "invalid detection box")
        require(number(item.get("score")) and 0 <= item["score"] <= 1, "invalid score")
    rows, ignored = [], []
    for item in sorted(detections, key=lambda h: -h["score"]):
        s, b = item["score"], item["box"]
        if s < MIN_SCORE:
            break
        overlaps = [(iou(b, g), i) for i, g in enumerate(labels["front"])]
        matches = sorted(((v, i) for v, i in overlaps if v >= .5), key=lambda t: -t[0])
        if not matches and centered(b, labels["ignore"]):
            ignored.append(s)
        else:
            rows.append((s, b, matches))
    return rows, ignored


def match(rows, min_iou):
    """One-to-one greedy matching. Recompute assignments independently at each IoU."""
    taken, answer = set(), []
    for _, _, options in rows:
        gt = next((i for overlap, i in options if overlap >= min_iou and i not in taken), None)
        if gt is not None:
            taken.add(gt)
        answer.append(gt)
    return answer


def counts(tp, predicted, actual):
    return dict(tp=tp, fp=predicted-tp, fn=actual-tp,
                p=tp/predicted if predicted else None, r=tp/actual if actual else None)


def group_id(panel, row):
    source = row.get("group")
    if panel == "native" and row.get("source"):
        source = row["source"].replace("\\", "/").rsplit("/", 1)[0]
    return hashlib.sha256(source.encode("utf-8")).hexdigest() if source else None


def short_side(b):
    return min(b[2]-b[0], b[3]-b[1])


def frame(panel, row, detections, cut):
    labels = row["labels"]
    gt = labels["front"]
    ranked, ignores = rank(labels, detections)
    selected = [d for d in ranked if d[0] >= cut]
    assigned = match(ranked, .5)
    used = {i for i in assigned[:len(selected)] if i is not None}
    false = [d[1] for d, g in zip(selected, assigned) if g is None]
    result = dict(panel=panel, sha=row["sha"], country=row["country"], group=group_id(panel, row),
                  n=1, positive=int(bool(gt)), empty=int(not gt), threshold=cut,
                  empty_fp=int(bool(selected) and not gt), fp_frames=int(bool(false)),
                  ignored=sum(s >= cut for s in ignores),
                  image=counts(int(bool(used)), int(bool(selected)), int(bool(gt))),
                  box=counts(len(used), len(selected), len(gt)))
    for key, floor in (("box75", .75), ("box85", .85)):
        tp = sum(i is not None for i in match(selected, floor))
        result[key] = counts(tp, len(selected), len(gt))
    for key in ("ad", "rear"):
        result[key + "_areas"] = len(labels[key])
        result[key + "_fp"] = sum(centered(b, labels[key]) for b in false)
    for size in (16, 24):
        small = {i for i, b in enumerate(gt) if short_side(b) < size}
        tp = len(small & used)
        result["small" + str(size)] = dict(
            n=len(small), tp=tp, fn=len(small)-tp, r=tp/len(small) if small else None,
            predicted=sum(short_side(d[1]) < size for d in selected),
            fp=sum(short_side(b) < size for b in false))
    # A wrong-only image can become correct at a lower cut without another image prediction.
    events = []
    hit = False
    for j, ((s, _, _), i) in enumerate(zip(ranked, assigned)):
        ok = i is not None
        events.append((s, int(ok), int(j == 0), int(ok and not hit)))
        hit = hit or ok
    return result, events


def precision95(events, positives, boxes):
    """Sweep all distinct scores. Equal scores are admitted as one block."""
    pred = matched = selected = hits = 0
    best = dict(image=None, box=None)
    for cut, batch in groupby(sorted(events, reverse=True), key=lambda e: e[0]):
        for _, correct, first, new_hit in batch:
            pred += 1
            matched += correct
            selected += first
            hits += new_hit
        for key, n, tp, actual in (("image", selected, hits, positives),
                                   ("box", pred, matched, boxes)):
            if not n or 20*tp < 19*n:
                continue
            prev = best[key]
            # At fixed total, maximize recalled targets, then precision, then threshold.
            if prev is None or tp > prev["tp"] or (tp == prev["tp"] and n < prev["predicted"]):
                best[key] = dict(threshold=cut, predicted=n, actual=actual, **counts(tp, n, actual))
    return best


def aggregate(rows, events):
    result = {k: sum(r[k] for r in rows) for k in SCALARS}
    cuts = {r["threshold"] for r in rows}
    result["threshold"] = next(iter(cuts)) if len(cuts) == 1 else None
    result["groups"] = len({r["group"] for r in rows if r["group"] is not None}) or None
    for key in METRICS:
        tp, fp, fn = (sum(r[key][k] for r in rows) for k in ("tp", "fp", "fn"))
        result[key] = counts(tp, tp+fp, tp+fn)
    for key in ("small16", "small24"):
        n = sum(r[key]["n"] for r in rows)
        tp = sum(r[key]["tp"] for r in rows)
        result[key] = dict(n=n, tp=tp, fn=n-tp, r=tp/n if n else None,
                           predicted=sum(r[key]["predicted"] for r in rows),
                           fp=sum(r[key]["fp"] for r in rows))
    result["p95"] = precision95(events, result["positive"], result["box"]["tp"]+result["box"]["fn"])
    return result


def macro_average(countries):
    result = dict(countries=len(countries), n=sum(r["n"] for r in countries.values()))
    for key in METRICS:
        result[key] = {}
        for field in ("p", "r"):
            vals = [r[key][field] for r in countries.values() if r[key][field] is not None]
            result[key][field] = sum(vals)/len(vals) if vals else None
            result[key][field + "_countries"] = len(vals)
    return result


def evaluate(panel, labels, predictions, config):
    require(labels.keys() == predictions.keys(),
            f"{panel}: {len(labels.keys()-predictions.keys())} missing and "
            f"{len(predictions.keys()-labels.keys())} unexpected predictions")
    by_cc, events = defaultdict(list), defaultdict(list)
    frames = []
    for sha, row in labels.items():
        pred = predictions[sha]
        cc = row["country"]
        require(row["sha"] == pred["sha"] == sha and pred.get("country", cc) == cc,
                f"{panel}: identity mismatch for {sha}")
        cut = config["thresholds"].get(cc, config["generic"])
        try:
            item, changes = frame(panel, row, pred.get("detections"), cut)
        except ValueError as exc:
            raise ValueError(f"{panel}: {sha}: {exc}") from exc
        frames.append(item)
        by_cc[cc].append(item)
        events[cc].extend(changes)
    countries = {cc: aggregate(items, events[cc]) for cc, items in sorted(by_cc.items())}
    micro = aggregate(frames, [e for changes in events.values() for e in changes])
    return dict(countries=countries, micro=micro, macro=macro_average(countries)), frames


def audit_old(row, old, detections):
    """Validate *before* raising the cut from the historical 0.30 to country thresholds."""
    labels = row["labels"]
    require(all(row[k] == old[k] for k in ("sha", "country", "labels")), "RC10M truth drift")
    ref = old["rc10m"]
    selected, ignored = rank(labels, [d for d in detections if d["score"] >= .30])
    selected_ids = match(selected, .5)
    used = {g for g in selected_ids if g is not None}
    misses = [b for i, b in enumerate(labels["front"]) if i not in used]
    false = [d[1] for d, g in zip(selected, selected_ids) if g is None]
    # libm on Windows and Linux can differ in the last bits of logit/sigmoid.
    gap = max((abs(d[0] - s) for d, s in zip(selected, ref["scores"])), default=0.)
    require(len(selected) == len(ref["scores"]) and gap <= 1e-14
            and [d[1] for d in selected] == ref["boxes"] and len(ignored) == ref["ignored"]
            and len(used) == ref["matched"] and sorted(misses) == sorted(ref["missed"])
            and sorted(false) == sorted(ref["fp"])
            and all(sum(centered(b, labels[k]) for b in false) == ref[k] for k in ("ad", "rear")),
            f"RC10M historical replay mismatch: {row['sha']}")
    return gap


def replay(root, panel, labels, config):
    # Read only pinned snapshots. The independent scorer itself uses no model code.
    if __package__:
        from .rc10_pr_fusion import Policy, confidence
    else:
        from rc10_pr_fusion import Policy, confidence
    report = pinned(root / "comparison/report.json", REPORT_SHA)
    policy = pinned(root / "policy/policy.json", POLICY_SHA)
    params = policy["choice"]["params"]
    require(report["policy"] == POLICY_SHA and report["weight"] == WEIGHT_SHA
            and policy["panels"] == PANEL_SHA and params["cut"] == .30, "RC10M metadata drift")
    frozen = Policy(**{k: params[k] for k in Policy._fields})
    features = pinned(root / "features/ready.json", policy["features"])
    blob, source = checked(root / "features" / (panel+".jsonl"), features["outputs"][panel]["digest"])
    hits = indexed(blob, panel)
    require(hits.keys() == labels.keys(), f"{panel}: RC10M feature drift")
    raw, details = checked(root / "comparison" / (panel+"-paired.jsonl"), report["details"][panel])
    output, max_gap, changed = {}, 0., 0
    for row, line in zip_longest(labels.values(), raw.splitlines()):
        require(row is not None and line, f"{panel}: RC10M length mismatch")
        sha = row["sha"]
        old = json.loads(line)
        detections = []
        for hit in hits[sha]["hits"]:
            if hit.get("decision") in ("back", "reject") or hit.get("simulation_only"):
                continue
            s = confidence(hit, frozen)
            if s >= MIN_SCORE:
                detections.append(dict(box=hit["box"], score=s))
        detections.sort(key=lambda h: -h["score"])
        gap = audit_old(row, old, detections)
        max_gap, changed = max(max_gap, gap), changed + int(gap > 0)
        cut = config["thresholds"].get(row["country"], config["generic"])
        ref = old["rc10m"]
        expected = [b for b, s in zip(ref["boxes"], ref["scores"]) if s >= cut]
        ranked, _ = rank(row["labels"], detections)
        require([b for s, b, _ in ranked if s >= cut] == expected, f"{panel}: country cut drift: {sha}")
        output[sha] = dict(sha=sha, detections=detections)
    audit = dict(weight=WEIGHT_SHA, policy=POLICY_SHA, features=source, historical=details,
                 verified_frames=len(output), max_abs_score_gap=max_gap, score_gap_frames=changed)
    return output, audit


def as_csv(panel, country, group):
    fields = dict(panel=panel, country=country, threshold=group.get("threshold"))
    for k in (*SCALARS, "groups", "countries"):
        fields[k] = group.get(k)
    for key in METRICS:
        for k in ("tp", "fp", "fn", "p", "r", "p_countries", "r_countries"):
            fields[key+"_"+k] = group[key].get(k)
    for key in ("small16", "small24"):
        for k in ("n", "tp", "fn", "r", "predicted", "fp"):
            fields[key+"_"+k] = group.get(key, {}).get(k)
    for key in ("image", "box"):
        best = group.get("p95", {}).get(key)
        for k in ("threshold", "predicted", "actual", "tp", "fp", "fn", "p", "r"):
            fields[f"p95_{key}_{k}"] = best.get(k) if best else None
    return fields


def write_lines(path, rows):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, allow_nan=False, separators=(",", ":")) + "\n")


def run(panels, countries, predictions, out, rc10m=None, selected_panels=None):
    active = PANELS if selected_panels is None else tuple(selected_panels)
    require(active and len(active) == len(set(active)) and set(active) <= set(PANELS), "unknown/duplicate panel")
    require((predictions is None) != (rc10m is None), "choose either predictions or rc10m")
    metadata = pinned(panels / "panels.json", PANEL_SHA)
    config = pinned(countries, COUNTRY_SHA)
    summary = dict(protocol="rc11-pr-v1", validation_only=True, score_floor=MIN_SCORE,
                   manifest_sha256=PANEL_SHA, country_sha256=COUNTRY_SHA, panels={})
    seen, all_frames, table = set(), [], []
    out.mkdir(parents=True, exist_ok=False)
    if rc10m:
        (out / "predictions").mkdir()
    for panel in active:
        data, truth_sha = checked(panels / (panel+".jsonl"), metadata["panels"][panel])
        labels = indexed(data, panel)
        require(not (seen & labels.keys()), f"{panel}: shared sha across panels")
        seen.update(labels)
        if rc10m:
            preds, audit = replay(rc10m, panel, labels, config)
            saved = out / "predictions" / (panel+".jsonl")
            write_lines(saved, preds.values())
            prediction_sha = checked(saved)[1]
        else:
            data, prediction_sha = checked(predictions / (panel+".jsonl"))
            preds, audit = indexed(data, panel), None
        result, frames = evaluate(panel, labels, preds, config)
        result.update(labels_sha256=truth_sha, predictions_sha256=prediction_sha)
        if audit:
            result["baseline_audit"] = audit
        summary["panels"][panel] = result
        all_frames.extend(frames)
        for cc, group in result["countries"].items():
            table.append(as_csv(panel, cc, group))
        for key in ("micro", "macro"):
            table.append(as_csv(panel, key, result[key]))
    write_lines(out / "frames.jsonl", all_frames)
    with (out / "metrics.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(table[0]))
        writer.writeheader()
        writer.writerows(table)
    summary["files"] = {f: checked(out / f)[1] for f in ("frames.jsonl", "metrics.csv")}
    with (out / "summary.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(summary, stream, allow_nan=False, indent=2)
        stream.write("\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panels", type=Path, required=True)
    parser.add_argument("--countries", type=Path, required=True)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--predictions", type=Path)
    source.add_argument("--rc10m", type=Path, help="RC10M features, policy and comparison parent")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--selected-panels", nargs="+", choices=PANELS)
    result = run(**vars(parser.parse_args()))
    for panel, data in result["panels"].items():
        group = data["micro"]
        print(panel, group["n"], "image", group["image"], "box", group["box"])


if __name__ == "__main__":
    main()
