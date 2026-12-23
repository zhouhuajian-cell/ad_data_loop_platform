"""Grouped development validation. One full positive event and negative pack per fold."""

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from lane_fork_verifier import features, fit, patch, margin
from fork_arms import evidence


def variants(tile, parts):
    point, values, angles = evidence(tile)
    return (
        [
            parts,
            [values, parts[1], parts[2]],
            [np.r_[parts[0], values], parts[1], parts[2]],
        ],
        point,
        angles,
    )


def evaluate(manifest, prefix):
    cv2.setNumThreads(1)
    samples = []
    with open(prefix + ".contacts", "x") as log:
        for row in map(json.loads, open(manifest)):
            path, digest, box, side, y, key, _ = row
            if key.startswith("legacy"):
                continue
            raw = Path(path).read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("changed frame")
            im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
            tile = patch(im, box, side)
            allparts, point, angles = variants(
                tile, features(im, dict(box=box, direction=side))
            )
            samples.append((allparts, y, key))
            print(json.dumps([path, point, angles]), file=log)
    for i, mode in [(0, 2), (1, 0), (1, 2), (2, 2)]:
        data = [(parts[i], y, key) for parts, y, key in samples]
        counts = {}
        for k in sorted({key for _, _, key in data}):
            model = fit([r for r in data if r[2] != k], mode)
            pred = [margin(z, model, mode) >= 0 for z, y, key in data if key == k]
            counts[k] = [sum(pred), len(pred)]
        print(i, mode, json.dumps(counts))
        with open(f"{prefix}-{i}-{mode}.npy", "xb") as f:
            np.save(f, fit(data, mode))


if __name__ == "__main__":
    import sys

    evaluate(*sys.argv[1:])
