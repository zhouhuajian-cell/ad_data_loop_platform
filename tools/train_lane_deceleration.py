"""Offline trial. Learn local speed markings from survey contours and reviewed frames."""

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import torch

from lane_geo_training import Camera, records
from lane_net import model, preprocess


def surveyed(root):
    curves = records(root)
    strips = [
        v for _, n, v in curves if n in ("纵向减速标线（左）", "纵向减速标线（右）")
    ]
    cam = Camera(root)
    xyz = np.concatenate(strips) if strips else None
    pos, neg = [], []
    for row in cam.pose[::10]:
        y = np.zeros((36, 128), np.uint8)
        if xyz is not None:
            _, uv = cam.project(xyz, row)
            if 0 < len(uv) < 16:
                continue
            if len(uv):
                x, v = (
                    np.floor((uv / [cam.w, cam.h] - [0, 0.4]) * [128, 72]).astype(int).T
                )
                inside = (v >= 0) & (v < 36) & (x >= 0) & (x < 128)
                y[v[inside], x[inside]] = 1
                y = cv2.dilate(y, np.ones((3, 3), np.uint8))
        path = root / "img_ori" / ("%.3f.jpg" % row[0])
        (pos if y.any() else neg).append((path, y))
    for group, limit in [(pos, 36), (neg, 3)]:
        for i in np.linspace(0, len(group) - 1, min(len(group), limit), dtype=int):
            yield group[i]


def fit(manifest, reviews, hold, output):
    torch.set_num_threads(2)
    torch.manual_seed(55)
    cv2.setNumThreads(1)
    roots = sorted(
        {
            Path(json.loads(s)).parent.parent
            for s in open(manifest)
            if "bev_gnd_Bytetree/" in s
        }
    )
    reviewed = [
        Path(r["path"]) for r in json.load(open(reviews)) if r["labels"][5] == 0
    ]
    if not roots or not reviewed or not hold:
        raise ValueError("missing data")
    if {p.parent.name for p in roots} & {Path(p).parent.name for p in hold}:
        raise ValueError("survey drive date overlap")
    xs, ys, seen = [], [], set()

    def add(path, y):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest in seen:
            return
        seen.add(digest)
        im = cv2.imdecode(np.frombuffer(raw, np.uint8), 0)
        xs.append(preprocess(im))
        ys.append(y)
        print(json.dumps([str(path), digest]), file=log)

    with open(output + ".frames", "x") as log:
        for p in reviewed:
            add(p, np.zeros((36, 128), np.uint8))
        for i, p in enumerate(roots):
            for path, y in surveyed(p):
                if path.is_file():
                    add(path, y)
            if i % 10 == 0:
                print(i, len(xs))
    x = torch.from_numpy(np.stack(xs))
    y = torch.from_numpy(np.stack(ys)).float()[:, None]
    print("frames", len(x), "positive", int(y.amax((1, 2, 3)).sum()))
    if not y.any():
        raise ValueError("no positive supervision")
    net = model(1)
    opt = torch.optim.AdamW(net.parameters(), lr=0.002)
    for epoch in range(12):
        for ix in torch.randperm(len(x)).split(12):
            a, b = x[ix], y[ix]
            if torch.rand(()) < 0.5:
                a, b = a.flip(3), b.flip(3)
            z = net(a)
            loss = torch.nn.functional.binary_cross_entropy_with_logits(
                z, b, pos_weight=torch.tensor(28.0), reduction="none"
            )
            loss = (loss * ((z.sigmoid() - b).square() + 0.1)).mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
        print(epoch, float(loss))
    with open(output, "xb") as f:
        torch.save(net.state_dict(), f)


if __name__ == "__main__":
    import sys

    fit(sys.argv[1], sys.argv[2], json.load(open(sys.argv[3])), sys.argv[4])
