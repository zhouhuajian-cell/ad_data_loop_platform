"""Short-lived raw-frame evidence for timestamped 10 Hz cameras."""

from collections import OrderedDict
from pathlib import Path
import re
import cv2
import numpy as np
from PIL import Image


class TrackWindow:
    def __init__(self, detector):
        self.detector = detector
        self.frames = OrderedDict()

    def read(self, path, im=None):
        if path in self.frames:
            self.frames.move_to_end(path)
            return self.frames[path]
        if im is None:
            if path.is_symlink() or not path.is_file():
                return None
            try:
                with Image.open(path) as source:
                    im = source.convert("RGB")
            except (OSError, ValueError):
                return None
        gray = cv2.resize(
            np.asarray(im.convert("L")), (960, 540), interpolation=cv2.INTER_AREA
        )
        item = (self.detector.source_hits(im), gray, im.size)
        self.frames[path] = item
        if len(self.frames) > 32:
            self.frames.popitem(last=False)
        return item

    def match(self, image, path):
        p = Path(path or "")
        if (
            not p.is_absolute()
            or p.suffix.lower() not in {".jpg", ".jpeg", ".png"}
            or not re.fullmatch(r"\d{10}\.\d{3}", p.stem)
        ):
            return self.detector.single_frame(image)
        cur = self.read(p, image)
        stamp = int(p.stem.replace(".", ""))
        frames = {0: cur}
        for step in range(1, 15):
            for sign in (-1, 1):
                if sign < 0 and step > 6:
                    continue
                delta = step * sign
                if delta - sign not in frames:
                    continue
                for jitter in (0, -1, 1, -2, 2):
                    sec, ms = divmod(stamp + delta * 100 + jitter, 1000)
                    other = self.read(p.with_name(f"{sec}.{ms:03d}{p.suffix}"))
                    if other is not None:
                        if other[2] == image.size:
                            frames[delta] = other
                        break
        best = {}
        for t in sorted(frames, key=abs):
            for hit in frames[t][0]:
                key = hit["direction"]
                if key in best:
                    continue
                votes = {
                    u: o
                    for u, frame in frames.items()
                    if 0 < abs(t - u) <= 3
                    for o in frame[0]
                    if self.detector.aligned(hit, o, image.size)
                }
                if len(votes) < 2 or not any(
                    (o["box"][3] - hit["box"][3]) * np.sign(u - t)
                    > 0.006 * image.height
                    for u, o in votes.items()
                ):
                    continue
                if t == 0:
                    best[key] = dict(
                        hit,
                        score=round(min(0.98, hit["score"] + 0.025 * len(votes)), 4),
                        neighbor_support=len(votes),
                    )
                elif -(3 if hit["gap_slope"] > 1 else 2) <= t <= 11:
                    candidate = project(frames, t, hit)
                    if candidate is not None:
                        best[key] = dict(candidate, neighbor_support=len(votes))
        return sorted(best.values(), key=lambda h: -h["score"])


def project(frames, t, hit):
    # Follow paint corners with a forward/backward consistency check.
    _, gray, (w, h) = frames[t]
    scale = np.array([960 / w, 540 / h])
    box = np.array(hit["box"]).reshape(2, 2) * scale
    (x, y), (r, b) = np.rint(box).astype(int)
    mask = np.zeros_like(gray)
    mask[y:b, x:r] = 255
    points = cv2.goodFeaturesToTrack(gray, 48, 0.015, 3, mask=mask, blockSize=3)
    if points is None or len(points) < 5:
        return
    original = points.copy()
    step = -1 if t > 0 else 1
    for i in range(t, 0, step):
        target = frames[i + step][1]
        opts = dict(winSize=(19, 19), maxLevel=2)
        moved, ok, err = cv2.calcOpticalFlowPyrLK(gray, target, points, None, **opts)
        back, ok2, _ = cv2.calcOpticalFlowPyrLK(target, gray, moved, None, **opts)
        keep = (
            ((ok * ok2).ravel() > 0)
            & (err.ravel() < 20)
            & (np.linalg.norm((back - points)[:, 0], axis=1) < 1.4)
        )
        if keep.sum() < 4:
            return
        points = moved[keep]
        original = original[keep]
        gray = target
    mat, good = cv2.estimateAffinePartial2D(original, points, ransacReprojThreshold=3)
    if mat is None or good.sum() < 4 or good.mean() < 0.55:
        return
    pts = points[good.ravel() > 0, 0]
    if np.ptp(pts[:, 0]) < 9 or np.ptp(pts[:, 1]) < 6:
        return
    zoom = np.linalg.norm(mat[0, :2])
    if not 0.34 < zoom < 1.5 or abs(mat[1, 0]) > 0.35:
        return
    if t >= 3 and zoom > 1.04:
        return
    mapped = box @ mat[:, :2].T + mat[:, 2]
    (l, u), (r, b) = np.maximum(0, np.minimum(mapped, [960, 540])).astype(int)
    if b - u < 12 or r - l < 16 or u < 195 or b > 518:
        return
    if (mapped[1, 1] - box[1, 1]) * np.sign(t) > 4:
        return
    # Require visible stripe fragments at the tracked location, not road texture alone.
    roi = gray[u:b, l:r]
    bright = (
        cv2.subtract(
            roi, cv2.morphologyEx(roi, cv2.MORPH_OPEN, np.ones((1, 25), np.uint8))
        )
        > 16
    )
    if (bright.sum(axis=1) > 1).mean() < 0.32:
        return
    if (
        np.mean(
            np.count_nonzero(np.diff(bright.astype(np.int8), axis=1) == 1, axis=1) >= 2
        )
        < 0.10
    ):
        return
    return dict(
        hit,
        verification="flow-roundtrip",
        offset_ms=t * 100,
        box=np.rint(np.array([[l, u], [r, b]]) / scale).astype(int).ravel().tolist(),
        score=round(hit["score"] * 0.88 ** (1 + abs(t) / 5), 4),
    )
