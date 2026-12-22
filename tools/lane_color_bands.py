"""Parallel colored paint stripes, in left-to-right image order."""

import cv2
import numpy as np
from collections import defaultdict


def plausible_road_axis(center, span, image_width):
    """Reject nearly vertical roadside features whose apparent convergence stays off-axis."""
    u, v = np.median(center[:10]), np.median(center[-10:])
    a, b = np.median(span[:10]), np.median(span[-10:])
    if b <= a:
        return False
    # Extrapolate towards zero stripe width. Use only the conservative case
    # where a nearly vertical track and its convergence are both peripheral.
    vanishing = (b * u - a * v) / (b - a)
    scaled = np.array([u, v, vanishing]) / image_width
    return not (
        np.ptp(center) < image_width * 0.025
        and (np.max(scaled) < 0.18 or np.min(scaled) > 0.82)
    )


def _bands(rgb, far, faded=False):
    h, w = rgb.shape[:2]
    crop = (
        cv2.resize(rgb, (1920, 1080), interpolation=cv2.INTER_AREA)[445:712]
        if far
        else cv2.resize(rgb, (960, 540), interpolation=cv2.INTER_AREA)[246:470]
    )
    hue, sat, val = cv2.split(cv2.cvtColor(crop, cv2.COLOR_RGB2HSV))
    color = np.select(
        [
            (hue <= 9) | (hue >= 169),
            (hue >= 14) & (hue <= 36),
            (hue >= 40) & (hue <= 88),
            (hue >= 94) & (hue <= 133),
        ],
        [1, 2, 3, 4],
        0,
    ).astype(np.uint8)
    if faded:
        # Recover faded chroma only where paint contrasts with its local background.
        floor = cv2.morphologyEx(sat, cv2.MORPH_OPEN, np.ones((1, 81), np.uint8))
        sat = cv2.addWeighted(sat, 1.75, floor, -0.75, 0)
    color[(val < 72) | (sat < 43)] = 0
    if np.count_nonzero(np.bincount(color.ravel(), minlength=5)[1:] >= 100) < 3:
        return
    names = ["", "red", "yellow", "green", "blue"]
    chains = defaultdict(list)
    for y, line in enumerate(color):
        bounds = np.r_[0, np.where(line[1:] != line[:-1])[0] + 1, len(line)]
        runs = [
            (int(a), int(b), int(line[a]))
            for a, b in zip(bounds, bounds[1:])
            if line[a] and 2 <= b - a <= 45
        ]
        for i in range(len(runs) - 2):
            triple = runs[i : i + 3]
            order = tuple(names[q[2]] for q in triple)
            if len(set(order)) < 3:
                continue
            widths = [b - a for a, b, k in triple]
            if max(widths) > 2.6 * min(widths):
                continue
            x = [(a + b) * 0.5 for a, b, k in triple]
            d = x[2] - x[0]
            if not 0.35 < (x[1] - x[0]) / d < 0.65 or d > min(140, 3.5 * sum(widths)):
                continue
            near = [
                t
                for t in chains[order]
                if 0 < y - t[-1][0] <= 7
                and abs(t[-1][2] - x[1]) <= 4 * (y - t[-1][0]) + 3
                and 0.65 < d / (t[-1][-1] - t[-1][1]) < 1.6
            ]
            if near:
                track = min(near, key=lambda t: abs(t[-1][2] - x[1]))
            else:
                track = []
                chains[order].append(track)
            track.append([y, *x])
    for order, tracks in chains.items():
        for track in tracks:
            if len(track) < 34:
                continue
            if faded and len(track) < 48:
                continue
            y, l, m, r = np.array(track).T
            if y[-1] < (48 if far else 80) or len(y) < 0.62 * np.ptp(y):
                continue
            span = r - l
            if np.median(span[-10:]) < 1.15 * np.median(span[:10]):
                continue
            if not plausible_road_axis(m, span, crop.shape[1]):
                continue
            if np.percentile(
                abs(span - np.polyval(np.polyfit(y, span, 1), y)), 90
            ) > max(3, 0.13 * np.median(span)):
                continue
            if any(
                np.percentile(abs(a - np.polyval(np.polyfit(y, a, 2), y)), 90) > 3.5
                for a in (l, m, r)
            ):
                continue
            yield dict(
                bands=list(order),
                support=len(y),
                polylines=[
                    np.rint(
                        np.stack(
                            [
                                a * w / (1920 if far else 960),
                                (y + (445 if far else 246))
                                * h
                                / (1080 if far else 540),
                            ],
                            axis=1,
                        )
                    )
                    .astype(int)[::3]
                    .tolist()
                    for a in (l, m, r)
                ],
            )


def tricolor(rgb):
    for far, faded in [(False, False), (True, False), (False, True), (True, True)]:
        found = list(_bands(rgb, far, faded))
        if found:
            yield from found
            return
