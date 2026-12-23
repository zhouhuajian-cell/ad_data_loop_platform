"""Measure contact localization on development sequences with projected points."""

from collections import defaultdict
import json
import cv2
import numpy as np


def unpatch(uv, hit):
    u, v = uv
    if hit["direction"] == "right":
        u = 95 - u
    x, y, r, b = hit["box"]
    return np.array(
        [x + (1.5 * u / 95 - 0.25) * (r - x), y + (1.8 * v / 63 - 0.35) * (b - y)]
    )


def transport(a, b, point):
    options = dict(winSize=(31, 31), maxLevel=3)
    start = np.array(point, np.float32).reshape(1, 1, 2)
    end, ok, _ = cv2.calcOpticalFlowPyrLK(a, b, start, None, **options)
    if not ok.item():
        return None
    back, ok, _ = cv2.calcOpticalFlowPyrLK(b, a, end, None, **options)
    if not ok.item() or np.linalg.norm(start - back) > 1.5:
        return None
    return end.ravel()


def stabilize(images, points, frames):
    votes = [[p] for p in points]
    for i, p in enumerate(points):
        for step in (-1, 1):
            q = p
            for j in range(i + step, len(images) if step > 0 else -1, step):
                if abs(frames[j] - frames[j - step]) > 2:
                    break
                q = transport(images[j - step], images[j], q)
                if q is None:
                    break
                votes[j].append(q)
    return votes


def evaluate(filename, contacts):
    cv2.setNumThreads(1)
    xy = {p: q for p, q, _ in map(json.loads, open(contacts))}
    groups = defaultdict(list)
    for r in map(json.loads, open(filename)):
        if r["path"] in xy:
            groups[r["window"]].append(r)
    all_errors = []
    for k, rows in groups.items():
        images = [cv2.imread(r["path"], 0) for r in rows]
        points = [unpatch(xy[r["path"]], r["hits"][0]) for r in rows]
        frames = [r["frame"] for r in rows]
        votes = stabilize(images, points, frames)
        smooth = [np.median(v, axis=0) for v in votes]
        truth = np.array([r["uv"] for r in rows])
        errors = np.linalg.norm(np.stack([points, smooth]) - truth, axis=2)
        print(k, errors.round(1).tolist())
        all_errors.append(errors)
    err = np.concatenate(all_errors, axis=1)
    print(
        "median",
        np.median(err, axis=1),
        "mean",
        err.mean(1),
        "within 30px",
        (err <= 30).sum(1),
    )


if __name__ == "__main__":
    import sys

    evaluate(*sys.argv[1:])
