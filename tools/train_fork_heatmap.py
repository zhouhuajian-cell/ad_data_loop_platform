"""Train a directed contact heatmap using measured points and local negative boxes."""

import hashlib
import json
from pathlib import Path
import cv2
import numpy as np
import torch
from lane_net import model, preprocess


def targets(shape, box=None, side=None, uv=None):
    h, w = shape
    v, u = np.mgrid[:36, :128]
    x = (u + 0.5) * w / 128
    y = ((v + 0.5) / 72 + 0.4) * h
    truth = np.zeros((2, 36, 128), np.float32)
    weight = np.zeros_like(truth)
    if box is not None:
        l, t, r, b = box
        weight[:, (x >= l) & (x <= r) & (y >= t) & (y <= b)] = 1
    else:
        dist = ((x - uv[0]) * 128 / w) ** 2 + ((y - uv[1]) * 72 / h) ** 2
        # Supervise a local neighborhood, leaving other regions unlabeled.
        weight[:, dist < 24**2] = 1
        truth[int(side == "right"), dist <= 2.25**2] = 1
    return truth, weight


def samples(data):
    for row in map(json.loads, open(data / "bt.jsonl")):
        if row["window"] in (2, 3, 4, 5):
            yield row["path"], dict(uv=row["uv"], side=row["side"]), None
    for path, digest, box, _, label, *_ in map(
        json.loads, open(data / "regions.frames")
    ):
        if label == -1:
            yield path, dict(box=box), digest


def train(data, bundle, prefix):
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    torch.manual_seed(61)
    items = []
    seen = set()
    with open(prefix + ".frames", "x") as f:
        for path, target, expected in samples(data):
            raw = Path(path).read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest in seen or expected and digest != expected:
                raise ValueError("duplicate or changed source")
            seen.add(digest)
            gray = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
            y, w = targets(gray.shape, **target)
            if not w.any():
                continue
            items.append((preprocess(gray), y, w))
            print(json.dumps([path, digest, target]), file=f)
    x, y, w = [torch.from_numpy(np.stack(a)) for a in zip(*items)]
    print("images", len(x), "positive", int(y.amax((1, 2, 3)).sum()))
    for init in ("scratch", "transfer"):
        net = model(2)
        if init == "transfer":
            lanes = torch.load(bundle, map_location="cpu", weights_only=True)["lanes"]
            net.load_state_dict(
                {k: v for k, v in lanes.items() if not k.startswith("7.")}, strict=False
            )
        optim = torch.optim.AdamW(net.parameters(), lr=0.0015)
        for epoch in range(18):
            for ids in torch.randperm(len(x)).split(12):
                a, b, c = x[ids], y[ids], w[ids]
                if torch.rand(()) < 0.5:
                    a, b, c = a.flip(3), b.flip((1, 3)), c.flip((1, 3))
                a[:, 0] = (a[:, 0] + 1.4375) * torch.empty(len(a), 1, 1).uniform_(
                    0.75, 1.25
                ) - 1.4375
                z = net(a)
                loss = torch.nn.functional.binary_cross_entropy_with_logits(
                    z, b, reduction="none"
                )
                cost = c * (1 + b * 35) * ((z.sigmoid() - b).square() + 0.05) * loss
                loss = (cost.sum((1, 2, 3)) / c.sum((1, 2, 3)).clamp_min(100)).mean()
                optim.zero_grad()
                loss.backward()
                optim.step()
            if epoch % 4 == 1:
                print(init, epoch, float(loss))
        with open(prefix + "-" + init + ".pt", "xb") as f:
            torch.save(net.state_dict(), f)


if __name__ == "__main__":
    import sys

    train(Path(sys.argv[1]), *sys.argv[2:])
