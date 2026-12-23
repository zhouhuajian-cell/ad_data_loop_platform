"""Score sealed speed-marking predictions separately from fork regression."""

from itertools import groupby
from pathlib import Path
from collections import Counter
import json
import numpy as np
import cv2
import torch

from replay_lane_deceleration import digest, load_net, predict, overlaps


def metrics(counts):
    tp = counts["tp"]
    predicted = tp + counts["fp"]
    positive = tp + counts["fn"]
    return dict(
        precision=tp / predicted if predicted else None,
        recall=tp / positive if positive else None,
    )


def route_distances(manifest, roots):
    """Post-replay check. Requires projected XY poses in the same coordinate system."""
    from scipy.spatial import cKDTree

    def xy(p):
        files = list((p / "pose_opt").glob("*.txt"))
        if len(files) != 1:
            raise ValueError(f"ambiguous or missing pose: {p}")
        return np.loadtxt(files[0], delimiter=",")[:, 1:3]

    packs = {
        Path(json.loads(s)[0]).parent.parent
        for s in open(manifest)
        if "bev_gnd_Bytetree/" in s
    }
    tree = cKDTree(np.concatenate([xy(p) for p in sorted(packs)]))
    for p in map(Path, roots):
        dist, _ = tree.query(xy(p))
        print(
            p.name,
            "nearest XY",
            float(dist.min()),
            "poses under 30 m",
            int((dist < 30).sum()),
        )


def score(out):
    from lane_geo_training import Camera, records

    seal = json.load(open(out + ".sealed"))
    if digest(out) != seal["predictions"]:
        raise ValueError("unsealed predictions")
    rows = list(map(json.loads, open(out)))
    if len(rows) != seal["frames"]:
        raise ValueError("incomplete replay")
    total = Counter()
    for p, group in groupby(rows, key=lambda r: Path(r[0]).parent.parent):
        cam = Camera.for_scoring(p)
        poses = {"%.3f" % row[0]: row for row in cam.pose}
        curves = records(p)
        xyz = np.concatenate([v for _, _, v in curves])
        strip = np.concatenate(
            [
                np.full(len(v), n in ("纵向减速标线（左）", "纵向减速标线（右）"))
                for _, n, v in curves
            ]
        )
        counts = Counter()
        for path, sha, shape, points in group:
            pose = poses.get(Path(path).stem)
            if pose is None or shape != [cam.h, cam.w]:
                counts["unscored"] += 1
                continue
            ix, uv = cam.project(xyz, pose)
            if len(ix) < 60:
                counts["unscored"] += 1
                continue
            truth = uv[strip[ix]] / [cam.w, cam.h] * [128, 72] - [0, 28.8]
            # Frame-level localized presence. Mislocalization counts both ways.
            match = False
            if len(truth) and points:
                from scipy.spatial import cKDTree

                dist, _ = cKDTree(truth).query(np.asarray(points) + 0.5)
                match = int((dist <= 2).sum()) >= 3
            counts["tp"] += int(match)
            counts["fp"] += int(bool(points) and not match)
            counts["fn"] += int(bool(len(truth)) and not match)
            counts["valid"] += 1
        print(p.name, dict(counts))
        total.update(counts)
    print("total", dict(total), metrics(total))


def regression(weights, logs):
    net = load_net(weights)
    train = {
        Path(json.loads(s)[0]).parent.parent.name for s in open(weights + ".frames")
    }
    counts = Counter()
    for log in logs:
        truth = None
        if Path(log).stem.startswith("reg44_"):
            truth = json.load(
                open(
                    Path(log).with_name(
                        "truth" + Path(log).stem.split("_")[-1] + ".json"
                    )
                )
            )
        for row in map(json.loads, open(log)):
            if "hits" not in row:
                continue
            path = Path(row["path"])
            if path.parent.parent.name in train:
                raise ValueError("training package overlap")
            shape, pts = predict(net, path.read_bytes())
            for hit in row["hits"]:
                k = hit["verification"]
                if truth is not None:
                    correct = any(
                        w == row["window"]
                        and a <= row["frame"] <= b
                        and side == hit["direction"]
                        for w, a, b, side in truth
                    )
                    k = "frame_side_match" if correct else "frame_side_error"
                counts[k] += 1
                if overlaps(pts, hit["box"], shape):
                    counts[k + " veto"] += 1
    print(dict(counts))


if __name__ == "__main__":
    import sys

    cv2.setNumThreads(1)
    torch.set_num_threads(1)
    if sys.argv[1] == "score":
        score(sys.argv[2])
    elif sys.argv[1] == "routes":
        route_distances(sys.argv[2], json.load(open(sys.argv[3])))
    else:
        regression(sys.argv[1], sys.argv[2:])
