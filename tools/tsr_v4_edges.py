"""CPU sign boundary refinement from full human boxes and displaced proposals."""
import os
from pathlib import Path
import tempfile

import cv2
import numpy as np


VERSION = "tsr-edge-1.0-rc1"
_SPAN = 48
_RADIUS = 6
_FLANK = 4
_PAD = _RADIUS + _FLANK + 2
_SIDE = _SPAN + 2 * _PAD
_OFFSETS = np.arange(-_RADIUS, _RADIUS + 1, dtype=np.float32)
_INWARD = np.array([1., 1., -1., -1.])
_DIM = 9 * (2 * _FLANK + 1)
_MAX_SHIFT = .09


def _eligible(image, box):
    x, y, r, b = box
    return (0 <= x < r <= image.shape[1] and 0 <= y < b <= image.shape[0]
            and min(r - x, b - y) >= 16)


def _features(image, box):
    """Scan normal to each side, always from the background towards the sign."""
    x, y, r, b = box
    sx, sy = (r - x) / _SPAN, (b - y) / _SPAN
    # Sample pixel centers. A candidate boundary lies between adjacent samples.
    transform = np.array([[sx, 0., x + (.5 - _PAD) * sx - .5],
                          [0., sy, y + (.5 - _PAD) * sy - .5]])
    roi = cv2.warpAffine(image, transform, (_SIDE, _SIDE),
                         flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR,
                         borderMode=cv2.BORDER_REPLICATE)
    trans = roi.transpose(1, 0, 2)
    strips = np.stack([a[_PAD:-_PAD, 1:2 * _PAD - 1] for a in
                       (roi, trans, roi[:, ::-1], trans[:, ::-1])])
    # Shape [side, tangent, normal]. Separate center and corner evidence so
    # circular signs, straight edges and triangular tips can all contribute.
    blue, green, red = cv2.split(strips.reshape(-1, strips.shape[2], 3))
    blue, green, red = (c.reshape(strips.shape[:3]).astype(np.float32) / 255
                        for c in (blue, green, red))
    hi = np.maximum(np.maximum(blue, green), red)
    lo = np.minimum(np.minimum(blue, green), red)
    sat = hi - lo
    edge = np.maximum(np.maximum(abs(np.diff(blue)), abs(np.diff(green))), abs(np.diff(red)))
    mid = edge[:, _SPAN // 4:3 * _SPAN // 4]
    bands = edge.reshape(4, 6, _SPAN // 6, -1).mean(axis=2)
    peak = bands.max(axis=1)
    profiles = np.stack((edge.mean(axis=1), mid.mean(axis=1), peak, bands.min(axis=1),
                         (edge > .12).mean(axis=1), np.diff(hi.mean(axis=1)),
                         np.diff(sat.mean(axis=1)), sat.mean(axis=1)[:, 1:],
                         lo.mean(axis=1)[:, 1:]), axis=-1).astype(np.float32)
    windows = np.concatenate([profiles[:, j:j+len(_OFFSETS)] for j in range(2*_FLANK+1)], axis=-1)
    return windows, peak


def fit(samples, path):
    """Stream (uint8 BGR image, human xyxy boxes) pairs. Save a versioned NPZ."""
    rng = np.random.default_rng(4721)
    # Ridge sufficient statistics, with an unpenalized intercept. Keep only a
    # small batch of descriptors irrespective of the source set size.
    gram = np.zeros((_DIM + 2, _DIM + 2), dtype=np.float64)
    buffer = []
    frames = boxes = examples = 0

    def flush():
        data = np.concatenate(buffer)
        gram[:] += data.T @ data
        buffer.clear()

    for image, targets in samples:
        frames += 1
        for gt in targets:
            truth = np.asarray(gt, dtype=np.float64)
            if not _eligible(image, truth):
                continue
            boxes += 1
            span = np.tile(truth[2:] - truth[:2], 2)
            # Include perfect proposals so the filter also learns to stay put.
            for noise in (np.zeros(4), rng.uniform(-.09, .09, 4),
                          np.clip(rng.normal(0., .045, 4), -.09, .09)):
                proposal = truth + span * noise
                if not _eligible(image, proposal):
                    continue
                desc, _ = _features(image, proposal)
                scale = np.tile(proposal[2:] - proposal[:2], 2)
                displacement = _INWARD * (truth - proposal) * _SPAN / scale
                target = np.exp(-.5 * ((_OFFSETS - displacement[:, None]) / 1.05) ** 2)
                augmented = np.ones((target.size, _DIM + 2), dtype=np.float64)
                augmented[:, :_DIM] = desc.reshape(-1, _DIM)
                augmented[:, -1] = target.ravel()
                buffer.append(augmented)
                examples += 1
                if len(buffer) == 128:
                    flush()
    if not boxes:
        raise ValueError("no eligible human sign boxes")
    if buffer:
        flush()
    system = gram[:-1, :-1].copy()
    system[np.arange(_DIM), np.arange(_DIM)] += 1e-4 * gram[-2, -2]
    weight = np.linalg.solve(system, gram[:-1, -1])
    if not np.isfinite(weight).all():
        raise ValueError("invalid fitted edge weights")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with tmp as f:
            np.savez(f, version=VERSION, weight=weight)
        os.replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
    return dict(version=VERSION, frames=frames, boxes=boxes, proposals=examples)


class EdgeRefiner:
    def __init__(self, path):
        with np.load(path, allow_pickle=False) as data:
            if data["version"].item() != VERSION:
                raise ValueError("edge model version mismatch")
            weight = data["weight"]
        if weight.shape != (_DIM + 1,) or not np.isfinite(weight).all():
            raise ValueError("invalid edge parameters")
        self.weight = weight[:-1].astype(np.float32)
        self.bias = float(weight[-1])

    def refine(self, image_bgr, boxes):
        """Return one xyxy box per input, preserving order and abstaining on weak evidence."""
        return [self._one(image_bgr, list(box)) for box in boxes]

    def _one(self, image, box):
        if not _eligible(image, box):
            return box
        x, y, r, b = map(float, box)
        sides = (r-x, b-y, r-x, b-y)
        margins = (x, y, image.shape[1]-r, image.shape[0]-b)
        desc, peak = _features(image, (x, y, r, b))
        scores = desc @ self.weight + self.bias
        for i, row in enumerate(scores):
            if margins[i] < 2:
                continue
            k = int(np.argmax(row))
            if k in (0, _RADIUS, len(row)-1) or row[k] < .28 or row[k]-row[_RADIUS] < .08:
                continue
            if peak[i, k+_FLANK-1:k+_FLANK+2].max() < .055:
                continue
            # A second plausible boundary may be an adjacent sign or a painted
            # stripe. Reject that side rather than pulling the box toward it.
            if row[k] - row[np.abs(_OFFSETS-_OFFSETS[k]) >= 3].max() < .06:
                continue
            curvature = 2*row[k] - row[k-1] - row[k+1]
            if curvature <= 0:
                continue
            offset = _OFFSETS[k] + .5 * (row[k+1]-row[k-1])/curvature
            delta = round(.85 * _INWARD[i] * offset * sides[i] / _SPAN)
            if 0 < abs(delta) <= _MAX_SHIFT * sides[i] and margins[i] + delta * _INWARD[i] >= 0:
                box[i] = float(box[i]) + delta if isinstance(box[i], (float, np.floating)) else int(box[i]) + delta
        return box
