"""Directional fork heatmaps from frozen lane and curb networks."""

import torch
import numpy as np
from torch import nn


@torch.inference_mode()
def infer(detector, image):
    from lane_net import preprocess

    x = torch.from_numpy(preprocess(np.asarray(image.convert("L"))))[None]
    z = features(x, detector.net, detector.edge_net)
    a, b = detector.topology(torch.cat((z, z.flip(3)))).chunk(2)
    return ((a + b.flip((1, 3))) * 0.5).sigmoid()[0].numpy()


def follow(heatmaps, t, hit, size):
    """Follow a connected ridge of directional evidence back to a worn frame."""
    w, h = size
    l, u, r, b = hit["box"]
    channel = int(hit["direction"] == "right")
    x, y = (l + r) * 64 / w, (u + b) * 54 / h - 28.8
    scores = []
    for i in range(t, -1, -1):
        heat = heatmaps(i)[channel]
        radius = 6 if i == t else 3
        a, c = max(0, round(x) - radius), max(0, round(y) - radius)
        patch = heat[c : round(y) + radius + 1, a : round(x) + radius + 1]
        if not patch.size or patch.max() < 0.75:
            return
        dy, dx = np.where(patch >= patch.max() * 0.9)
        x, y = a + dx.mean(), c + dy.mean()
        scores.append(float(patch.max()))
        if i == t:
            start = x, y
    if np.mean(scores) < 0.9 or y > start[1] + 1 or y < 2:
        return
    scale = min(1, (y + 1) / (start[1] + 1))
    cx, cy = (x + 0.5) * w / 128, (y + 0.5) * h / 72 + 0.4 * h
    dx, dy = (r - l) * scale / 2, (b - u) * scale / 2
    box = [max(0, int(cx - dx)), int(cy - dy), min(w, int(cx + dx)), int(cy + dy)]
    if box[1] < 0.36 * h or box[3] > 0.96 * h or dx < 0.01 * w or dy < 0.012 * h:
        return
    return dict(
        hit,
        box=box,
        verification="junction-track",
        offset_ms=100 * t,
        score=round(hit["score"] * min(scores), 4),
    )


def topology():
    layers = []
    channels = 6
    for dilation in (1, 1, 2, 3, 4, 2, 1):
        layers.extend(
            [
                nn.Conv2d(
                    channels, 32, 3, padding=dilation, dilation=dilation, bias=False
                ),
                nn.BatchNorm2d(32),
                nn.SiLU(),
            ]
        )
        channels = 32
    return nn.Sequential(*layers, nn.Conv2d(32, 2, 1))


def features(x, main, edge):
    def avg(net):
        a, b = net(torch.cat((x, x.flip(3)))).softmax(1).chunk(2)
        return (a + b.flip(3)) * 0.5

    return torch.cat((avg(main)[:, 1:], avg(edge)[:, 1:3], avg(edge)[:, 4:5]), 1)
