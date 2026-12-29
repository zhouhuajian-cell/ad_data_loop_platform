"""Conservative, review-only hints for registered square sign replacements."""

from collections.abc import Mapping

import cv2
import numpy as np


def _box(values, width, height):
    coords = np.asarray(values)
    if coords.shape != (4,) or coords.dtype.kind not in "iuf":
        raise ValueError
    x, y, r, b = coords.astype(float)
    if not (0 <= x < r <= width and 0 <= y < b <= height):
        raise ValueError
    return int(x), int(y), int(np.ceil(r)), int(np.ceil(b))


def _yellow(image):
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    return cv2.inRange(hsv, (16, 105, 105), (38, 255, 255))


def _substantial(mask, area):
    stats = cv2.connectedComponentsWithStats(mask)[2][1:]
    return [s for s in stats if s[cv2.CC_STAT_AREA] >= area]


def _indented(delta):
    """Require a broad inward step in two independently thresholded outlines."""
    h, w = delta.shape
    size = min(w, h)
    votes = 0
    for threshold in (24, 42, 60):
        binary = np.uint8(delta >= threshold)
        # Pad before closing so a notch touching the crop edge is not filled.
        mask = cv2.morphologyEx(np.pad(binary, 2), cv2.MORPH_CLOSE,
                                np.ones((3, 3), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            continue
        c = max(contours, key=cv2.contourArea)
        if cv2.contourArea(c) < .45 * w*h:
            continue
        hull = np.zeros_like(mask)
        cv2.fillConvexPoly(hull, cv2.convexHull(c), 1)
        cv2.drawContours(hull, [c], -1, 0, -1)
        # Enclosed text and holes do not affect the external contour.
        if any(min(rw,rh) >= max(3, .075*size) and area >= max(9, .012*w*h)
               for _,_,rw,rh,area in _substantial(hull, 8)):
            votes += 1
    return votes >= 2


def _inspect(before, after, source, target):
    x, y, r, b = target
    w, h = r - x, b - y
    size = min(w, h)
    if size < 16:
        return []
    sx, sy, sr, sb = source
    if min(r, sr) <= max(x, sx) or min(b, sb) <= max(y, sy):
        return []
    pad = max(2, round(.10 * size))
    left, top = max(0, min(x, sx)-pad), max(0, min(y, sy)-pad)
    roi = np.s_[top : max(b, sb)+pad, left : max(r, sr)+pad]
    old, new = before[roi], after[roi]
    delta = cv2.absdiff(old, new).max(axis=2)
    dst = np.s_[y - top : b - top, x - left : r - left]
    changed = np.zeros_like(delta)
    changed[dst] = delta[dst] >= 42
    if changed.sum() < 0.28 * w * h:
        return []

    reasons = []
    band = max(2, round(0.14 * size))
    rim = np.zeros_like(delta)
    rim[sy - top : sb - top, sx - left : sr - left] = 1
    rim[y - top + band : b - top - band, x - left + band : r - left - band] = 0
    near = cv2.dilate(changed, np.ones((2 * band + 1, 2 * band + 1), np.uint8))
    retained = rim & near & _yellow(old) & _yellow(new) & (delta <= 38)
    sides = (
        retained[: y - top + band],
        retained[b - top - band :],
        retained[:, : x - left + band].T,
        retained[:, r - left - band :].T,
    )
    if any(
        rw >= 0.32 * size and rw >= 2.5 * rh
        for side in sides
        if side.size
        for _, _, rw, rh, _ in _substantial(side, max(10, 0.009 * w * h))
    ):
        reasons.append("yellow_edge_residue")

    # Restrict residual color evidence to the original sign and the edited rim.
    # JPEG antialiasing mixes edge pixels, so look for consistent hue across
    # several pixels near the changed area, not exact color equality.
    if not reasons:
        def warm(im):
            blue, green, red = cv2.split(im.astype(np.int16))
            return (red-blue > 32) & (green-blue > 24) & (abs(red-green) < 80)
        new_warm = warm(new)
        core = new_warm[dst][band:-band, band:-band]
        if core.size and core.mean() < .08:
            strip = np.uint8(warm(old) & new_warm & (rim > 0) & (delta < 65)
                             & (cv2.dilate(changed, np.ones((5,5),np.uint8)) > 0))
            strip[y-top+band:b-top-band, x-left+band:r-left-band] = 0
            if any(max(rw,rh) >= .18*size and min(rw,rh) <= .30*size
                   for _,_,rw,rh,_ in _substantial(strip, max(6, .004*w*h))):
                reasons.append("yellow_edge_residue")

    # Close small gaps from similar colors. Ignore enclosed glyphs and holes.
    radius = max(1, round(0.025 * size))
    kernel = np.ones((2 * radius + 1, 2 * radius + 1), np.uint8)
    mask = cv2.morphologyEx(changed[dst], cv2.MORPH_CLOSE, kernel)
    parts = _substantial(mask, 0.12 * w * h)
    if len(parts) >= 2:
        for i, a in enumerate(parts):
            for c in parts[i + 1 :]:
                for axis, span in ((0, w), (1, h)):
                    gap = max(a[axis], c[axis]) - min(
                        a[axis] + a[axis + 2], c[axis] + c[axis + 2]
                    )
                    if (
                        gap >= 0.08 * span
                        and min(a[3 - axis], c[3 - axis]) >= 0.55 * (h, w)[axis]
                    ):
                        return reasons + ["fragmentation_risk"]
        return reasons
    if len(parts) == 1 and _indented(delta[dst]):
        reasons.append("contour_distortion")
    elif len(parts) == 1:
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        contour = max(contours, key=cv2.contourArea)
        _, _, cw, ch = cv2.boundingRect(contour)
        hull = cv2.contourArea(cv2.convexHull(contour))
        if (
            cw >= 0.75 * w
            and ch >= 0.75 * h
            and hull >= 0.55 * w * h
            and cv2.contourArea(contour) < 0.78 * hull
        ):
            reasons.append("contour_distortion")
    return reasons


def detect_defects(original, delivered, obj) -> "list[str]":
    """Return review reasons only. Empty evidence never implies acceptance."""
    if not isinstance(obj, Mapping) or not isinstance(obj.get("scene_shape"), str):
        return ["invalid_object"]
    if not obj["scene_shape"].strip():
        return ["invalid_object"]
    if obj["scene_shape"] != "square":
        return []
    if any(
        not isinstance(im, np.ndarray)
        or im.dtype != np.uint8
        or im.ndim != 3
        or im.shape[2] != 3
        or not im.size
        for im in (original, delivered)
    ):
        return ["invalid_image"]
    if original.shape != delivered.shape:
        return ["image_size_mismatch"]
    height, width = original.shape[:2]
    try:
        source = _box(obj.get("source_bbox"), width, height)
        target = _box(obj.get("bbox"), width, height)
    except (TypeError, ValueError, OverflowError):
        return ["invalid_bbox"]
    try:
        return _inspect(original, delivered, source, target)
    except cv2.error:
        return ["defect_analysis_error"]
