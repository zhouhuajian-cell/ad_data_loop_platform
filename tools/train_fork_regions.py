"""RC58 development only. Additional hand-reviewed Maxieye regions at 960x540.
These rectangles identify a visible pattern, not the actual point of contact.
"""

from pathlib import Path
import hashlib
import json
import cv2
import numpy as np
from lane_fork_verifier import features, fit, margin

# Key by package, not by user.json ordering.
REGIONS = {
    "1794572788.741": (
        "right",
        [
            (338, 481, 286, 593, 324),
            (343, 428, 288, 548, 349),
            (347, 388, 289, 521, 377),
        ],
    ),
    "1796355229.688": (
        "left",
        [(71, 535, 290, 604, 341), (76, 533, 294, 608, 353), (80, 531, 295, 624, 375)],
    ),
    "1796373144.587": (
        "left",
        [
            (158, 525, 285, 598, 328),
            (163, 522, 285, 610, 341),
            (167, 523, 286, 627, 372),
            (171, 519, 286, 657, 405),
        ],
    ),
}


def reviewed(user):
    for i, group in enumerate(json.load(open(user))):
        name = Path(group[0]).parts[-3]
        if name not in REGIONS:
            continue
        side, boxes = REGIONS[name]
        for j, *box in boxes:
            path = Path(group[j])
            if path.parts[-3] != name or path.parent.name != "img_ori":
                raise ValueError("invalid image manifest")
            raw = path.read_bytes()
            im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
            if im.shape != (1080, 1920):
                raise ValueError("unexpected image scale")
            yield [
                str(path),
                hashlib.sha256(raw).hexdigest(),
                [2 * a for a in box],
                side,
                1,
                "review-" + name,
                True,
            ]


def augment(im, box, side):
    x, y, r, b = box
    for sx, sy, scale in [
        (0, 0, 1),
        (-0.08, 0, 1),
        (0.08, 0, 1),
        (0, 0.08, 1.1),
        (0, -0.08, 0.9),
    ]:
        xs = (x + r) / 2 + (r - x) * (np.array([-0.5, 0.5]) * scale + sx)
        ys = (y + b) / 2 + (b - y) * (np.array([-0.5, 0.5]) * scale + sy)
        yield features(im, dict(box=[xs[0], ys[0], xs[1], ys[1]], direction=side))


def train(base, user, output):
    cv2.setNumThreads(1)
    original = list(map(json.loads, open(base)))
    rows = [r for r in original if not r[5].startswith("legacy")] + list(reviewed(user))
    if len({r[1] for r in rows}) != len(rows):
        raise ValueError("duplicate")
    data = []
    with open(output + ".frames", "x") as f:
        for row in rows:
            path, digest, box, side, y, key, _ = row
            raw = Path(path).read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("frame changed")
            im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
            data.append((list(augment(im, box, side)), y, key))
            print(json.dumps(row[:6] + [True]), file=f)
    for size in [1, 5]:
        samples = [(v, y, k) for parts, y, k in data for v in parts[:size]]
        for mode in range(3):
            counts = {}
            for key in sorted({k for _, _, k in data}):
                weights = fit([r for r in samples if r[2] != key], mode)
                keep = [
                    margin(z[0], weights, mode) >= 0 for z, y, k in data if key == k
                ]
                counts[key] = [sum(keep), len(keep)]
            print(size, mode, json.dumps(counts))
            with open(output + str(size) + "-" + str(mode) + ".npy", "xb") as f:
                np.save(f, fit(samples, mode))


if __name__ == "__main__":
    import sys

    train(*sys.argv[1:])
