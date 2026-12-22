"""Independent evaluation of predicted junctions, not a lane connectivity certificate."""

import json
from pathlib import Path
from itertools import groupby
import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial.distance import cdist
from benchmark_lane_heads import release_metrics
from validate_lane_joint import check

NODES = {
    "diverge": ("左分叉", "右分叉", "分叉点候选"),
    "converge": ("左汇入", "右汇入", "汇入点候选"),
    "transition": ("虚转实", "实转虚", "虚实变化点候选"),
}


def assignment(pts, pred, radius=3):
    # Distances in the heatmap coordinate system (128 x 36 inside the road crop).
    # First maximize valid matches, then minimize distance. Duplicate proposals are FP.
    d = cdist(np.asarray(pts).reshape(-1, 2), np.asarray(pred).reshape(-1, 2))
    rows, cols = linear_sum_assignment(
        np.where(d <= radius, d, (min(d.shape) + 1) * (radius + 1))
    )
    tp = int((d[rows, cols] <= radius).sum())
    return np.array([tp, len(pred) - tp, len(pts) - tp])


def score_nodes(filename, graphs=None):
    from lane_geo_training import Camera
    from train_lane_multitask import targets

    seal = check(filename)
    totals = np.zeros((len(seal["models"]) + int(graphs is not None), 3, 3), int)
    covered = 0
    records = list(map(json.loads, open(filename)))
    if graphs is not None:
        data = list(map(json.loads, open(graphs)))
        if [x[:2] for x in data] != [r[:2] for r in records]:
            raise ValueError("missing or reordered graphs")
        for r, x in zip(records, data):
            h, w = r[1]
            r.append(
                [
                    [
                        k,
                        hit["point"][0] * 128 / w,
                        (hit["point"][1] / h - 0.4) * 72,
                        0,
                        0,
                        0,
                    ]
                    for k, aliases in enumerate(NODES.values(), 8)
                    for hit in x[2]
                    if hit["label"] in aliases
                ]
            )
    for p, group in groupby(records, key=lambda r: Path(r[0]).parent.parent):
        try:
            cam = Camera(p, allow_dated_lidar=True)
            xyz, classes = targets(p)
        except (ValueError, KeyError, StopIteration, OSError) as e:
            print("unscored", p, type(e).__name__)
            continue
        poses = {"%.3f" % r[0]: r for r in cam.pose}
        for path, shape, *runs in group:
            if shape != [cam.h, cam.w] or Path(path).stem not in poses:
                continue
            indices, uv = cam.project(xyz, poses[Path(path).stem])
            if len(indices) < 60:
                continue
            covered += 1
            points = (uv / [cam.w, cam.h] - [0, 0.4]) * [128, 72]
            for k in range(8, 11):
                pts = points[classes[indices] == k]
                for i, hits in enumerate(runs):
                    pred = [
                        (x + w / 2, y + h / 2) for c, x, y, w, h, _ in hits if c == k
                    ]
                    totals[i, k - 8] += assignment(pts, pred)
    reports = [
        {n: v for n, v in release_metrics(dict(zip(NODES, row))).items() if n in NODES}
        for row in totals
    ]
    result = dict(
        frames=seal["frames"],
        scoreable=covered,
        models=list(seal["models"]) + (["geometry"] if graphs else []),
        reports=reports,
        formal_validation=False,
    )
    print(covered, totals.tolist())
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("predictions")
    parser.add_argument("--graphs")
    args = parser.parse_args()
    result = score_nodes(args.predictions, args.graphs)
    Path(args.predictions + ".nodes.json").write_text(json.dumps(result, indent=2))
