"""Score source-frame candidates after all geometric checks, before gallery sampling."""

import json
from pathlib import Path
from itertools import groupby
import numpy as np
from benchmark_lane_heads import release_metrics
from validate_lane_joint import check
from lane_multitask import LABELS


def channels(label):
    special = {
        "人行横道线": 4,
        "停止线": 5,
        "纵向减速标线（鱼骨线）": 6,
        "导流区边界": 7,
        "左分叉": 8,
        "右分叉": 8,
        "左汇入": 9,
        "右汇入": 9,
        "虚转实": 10,
        "实转虚": 10,
    }
    special.update({"分叉点候选": 8, "汇入点候选": 9, "虚实变化点候选": 10})
    if label in special:
        return {special[label]}
    if not label.startswith(("白色", "黄色")):
        return set()
    # Evaluate presence of a color and style, not the count of stripes.
    return {
        2 * int(label.startswith("黄色")) + i
        for i, k in enumerate(("实", "虚"))
        if k in label
    }


def score_candidates(filename, graphs):
    from lane_geo_training import Camera
    from train_lane_multitask import targets

    seal = check(filename)
    raw = list(map(json.loads, open(filename)))
    rows = list(map(json.loads, open(graphs)))
    if [r[:2] for r in rows] != [r[:2] for r in raw] or len(raw) != seal["frames"]:
        raise ValueError("misaligned predictions")
    if [r[3] for r in rows] != Path(filename + ".sha").read_text().splitlines():
        raise ValueError("images changed")
    totals = np.zeros((len(LABELS), 3), np.int64)
    valid = 0
    for p, group in groupby(rows, key=lambda r: Path(r[0]).parent.parent):
        cam = Camera(p, allow_dated_lidar=True)
        xyz, t = targets(p)
        poses = {"%.3f" % r[0]: r for r in cam.pose}
        for path, shape, hits, _ in group:
            if shape != [cam.h, cam.w] or Path(path).stem not in poses:
                continue
            ix, uv = cam.project(xyz, poses[Path(path).stem])
            if len(ix) < 60:
                continue
            valid += 1
            tol = 2 * np.array([cam.w / 128, cam.h / 72])
            for k in range(len(LABELS)):
                pts = uv[t[ix] == k]
                if k < 8 and 0 < len(pts) < 8:
                    continue
                pred = [h for h in hits if k in channels(h["label"])]
                matched = False
                for h in pred:
                    box = np.asarray(h["box"]).reshape(2, 2)
                    if k >= 8:
                        box = np.array([h["point"]] * 2)
                    if np.any(((pts >= box[0] - tol) & (pts <= box[1] + tol)).all(1)):
                        matched = True
                        break
                totals[k] += [
                    int(matched),
                    int(bool(pred) and not matched),
                    int(len(pts) > 0 and not matched),
                ]
    result = dict(
        frames=len(rows),
        scoreable=valid,
        scoring="candidate-frame-presence",
        formal_validation=False,
        reports=[release_metrics(dict(zip(LABELS, totals)))],
    )
    print(valid, totals.tolist(), flush=True)
    return result


if __name__ == "__main__":
    import sys

    result = score_candidates(sys.argv[1], sys.argv[2])
    Path(sys.argv[1] + ".candidates.json").write_text(json.dumps(result, indent=2))
