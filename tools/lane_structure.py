"""Structural verification of transverse paint and repeated longitudinal markings."""

import numpy as np
import cv2


def supported(rgb, channel, box):
    # Input is RGB. Scale tests with image dimensions and the candidate ROI.
    if channel not in (5, 6):
        return True
    height, width = rgb.shape[:2]
    l, t, r, b = map(int, box)
    if l < 0 or t < 0 or r <= l or b <= t or r > width or b > height:
        return False
    pad = max(6, int(height * 0.035))
    top = max(0, t - pad)
    roi = rgb[top : min(height, b + pad), l:r]
    lum = cv2.cvtColor(roi, cv2.COLOR_RGB2GRAY)
    # A material edge alone is not a painted bar. The road must be darker on both sides.
    if channel == 5:
        if r - l < width * 0.052:
            return False
        hi = np.zeros(lum.shape, bool)
        for d in sorted(set(max(2, int(height * k)) for k in (0.007, 0.016, 0.033))):
            if 2 * d >= len(lum):
                continue
            delta = lum[d:-d].astype(np.int16) - np.maximum(lum[: -2 * d], lum[2 * d :])
            hi[d:-d] |= delta >= 25
        hi &= np.ptp(roi.astype(np.int16), axis=2) < 55
        hi[: t - top] = False
        hi[b - top :] = False
        mask = cv2.morphologyEx(
            hi.astype("uint8"), cv2.MORPH_CLOSE, np.ones((2, 4), np.uint8)
        )
        _, _, stats, _ = cv2.connectedComponentsWithStats(mask)
        return any(
            w >= 0.55 * (r - l) and w >= 3 * h and area >= 1.4 * w
            for _, _, w, h, area in stats[1:]
        )
    # Seek repeated short paint blocks along the road. Reject uninterrupted boundaries
    # and full-width transverse rumble strips.
    left = max(0, l - int(0.02 * width))
    right = min(width, r + int(0.02 * width))
    gray = cv2.cvtColor(rgb[top : min(height, b + pad), left:right], cv2.COLOR_RGB2GRAY)
    span = max(9, int(width * 0.04) | 1)
    residue = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, np.ones((1, span), np.uint8))
    _, _, stats, centers = cv2.connectedComponentsWithStats(
        (residue > 24).astype("uint8")
    )
    blocks = []
    for (_, _, w, h, area), (x, y) in zip(stats[1:], centers[1:]):
        if (
            3 <= w <= 0.055 * width
            and 2 <= h <= 0.07 * height
            and 0.35 <= w / h <= 5
            and area >= max(7, 0.32 * w * h)
        ):
            blocks.append((x, y, w, h))
    blocks.sort(key=lambda z: z[1])
    for i, (x, y, w, h) in enumerate(blocks):
        for u, v, a, d in blocks[i + 1 :]:
            step = v - y
            if step > 5 * h + 10:
                break
            if step < 0.9 * h or abs(u - x) > 3 * step or not 0.5 <= a / w <= 3:
                continue
            slope = (u - x) / step
            if any(
                0.65 * step <= j - v <= 2.8 * step
                and abs(k - u - slope * (j - v)) <= max(4, 0.65 * a)
                and 0.45 * a <= s <= 3 * a
                and 0.45 * d <= q <= 3 * d
                and y < b - top
                and j > t - top
                for k, j, s, q in blocks
            ):
                return True
    return False
