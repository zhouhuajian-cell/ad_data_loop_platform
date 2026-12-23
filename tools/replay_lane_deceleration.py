"""CPU-only image replay. No access to survey or segmentation labels."""

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import torch

from lane_net import model, preprocess


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_net(weights):
    net = model(1)
    net.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    return net.eval()


@torch.inference_mode()
def predict(net, raw):
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
    x = torch.from_numpy(preprocess(im))[None]
    z = net(x).sigmoid()[0, 0].numpy()
    # Require a connected patch, not a single high response.
    n, ids, stats, _ = cv2.connectedComponentsWithStats((z >= 0.65).astype(np.uint8))
    points = []
    for i in range(1, n):
        if stats[i, 4] >= 6:
            y, x = np.where(ids == i)
            points.extend(zip(x.tolist(), y.tolist()))
    return im.shape, points


def overlaps(points, box, shape):
    h, w = shape
    x, y, r, b = box
    return (
        sum(
            x <= (u + 0.5) * w / 128 < r and y <= (0.4 + (v + 0.5) / 72) * h < b
            for u, v in points
        )
        >= 3
    )


def replay(weights, roots, out, step):
    manifest = weights + ".frames"
    train = [json.loads(s) for s in open(manifest)]
    blocked = {Path(p).parts[-4:] for p, _ in train}
    dates = {p[0] for p in blocked}
    seen = {sha for _, sha in train}
    net = load_net(weights)
    count = 0
    if step < 1 or not roots:
        raise ValueError("empty validation or invalid stride")
    with open(out, "x") as f:
        for root in map(Path, roots):
            if root.parent.name in dates or root.resolve() != root:
                raise ValueError("overlapping drive or alias")
            frames = sorted((root / "img_ori").glob("*.jpg"))[::step]
            if not frames:
                raise ValueError("empty validation")
            for path in frames:
                if path.resolve() != path:
                    raise ValueError("aliased frame")
                raw = path.read_bytes()
                sha = hashlib.sha256(raw).hexdigest()
                if sha in seen:
                    raise ValueError("duplicate image")
                seen.add(sha)
                shape, pts = predict(net, raw)
                print(json.dumps([str(path), sha, shape, pts]), file=f)
                count += 1
            print(root.name, count)
    with open(out + ".sealed", "x") as f:
        json.dump(
            dict(
                predictions=digest(out),
                weights=digest(weights),
                training=digest(manifest),
                frames=count,
                stride=step,
                roots=roots,
            ),
            f,
        )


if __name__ == "__main__":
    import sys

    cv2.setNumThreads(1)
    torch.set_num_threads(1)
    replay(sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3], int(sys.argv[4]))
