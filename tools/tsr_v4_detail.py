"""Sequential native-resolution crops for distant signs in the primary TSR detector."""
from math import isfinite

import numpy as np


VERSION = "tsr-detail-1.0-rc1"


def _views(width, height):
    # The overlap spans 12% of the image, wide enough for a distant sign at the seam.
    span = round(.56 * width)
    top, bottom = round(.08 * height), round(.74 * height)
    for left in (0, width - span):
        yield [left, top, left + span, bottom]


def _duplicate(a, b):
    x, y, r, t = a
    l, u, s, v = b
    area = max(0, min(r, s) - max(x, l)) * max(0, min(t, v) - max(y, u))
    if area == 0:
        return False
    first, second = (r - x) * (t - y), (s - l) * (v - u)
    # A fragment inside an existing sign can have low IoU even at identical centers.
    return area >= .35 * (first + second - area) or area >= .8 * min(first, second)


def supplement(bgr, primary_hits, predict, threshold=.5):
    """Return only new full-frame hits. predict(tile) must run the same specialist.

    The callback takes one BGR image and returns pixel-space candidates at 0.25.
    A threshold of 1 disables the detail pass. Model errors propagate to the job.
    """
    if not isfinite(threshold) or not .25 <= threshold <= 1:
        raise ValueError("invalid TSR detail threshold")
    if threshold == 1:
        return []
    if bgr.ndim != 3 or bgr.shape[2] != 3 or min(bgr.shape[:2]) == 0:
        raise ValueError("expected a non-empty BGR image")
    height, width = bgr.shape[:2]
    # Limit additions to signs projecting to <=64 px in the 960-pixel full-frame pass.
    limit = max(height, width) * 64 / 960
    if limit < 8:
        return []
    proposals = []
    for view in _views(width, height):
        left, top, right, bottom = view
        # Consume one detector call before allocating the next tile. Never batch both.
        for h in predict(np.ascontiguousarray(bgr[top:bottom, left:right])):
            if h.get("expanded") or h.get("source") == "world+dino":
                raise ValueError("TSR detail requires specialist-only predictions")
            score = float(h["score"])
            if not threshold <= score <= 1 or h.get("tsr_class") == "signal":
                continue
            x, y, r, t = (round(float(coord)) for coord in h["box"])
            w, d = r - x, t - y
            if min(w, d) < 8 or max(w, d) > limit or max(w, d) > 3 * min(w, d):
                continue
            # Suppress clipped boxes at both crop seams and original image boundaries.
            margin = min(x, y, right - left - r, bottom - top - t)
            if margin < max(2, .1 * min(w, d)):
                continue
            box = [x + left, y + top, r + left, t + top]
            proposals.append(dict(h, box=box, score=score, detail=True, detail_view=view,
                                  detail_version=VERSION, expanded=False))
    occupied = [h["box"] for h in primary_hits]
    added = []
    for h in sorted(proposals, key=lambda item: -item["score"]):
        if any(_duplicate(h["box"], other) for other in occupied):
            continue
        occupied.append(h["box"])
        added.append(h)
    return added
