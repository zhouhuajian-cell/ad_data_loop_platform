"""Raw RGB paint evidence. Coordinates refer to original pixels."""

import numpy as np
import cv2


def paired_tracks(rgb, local):
    """Independent paired-paint proposals in the road ROI, returned at source scale."""
    h, w = rgb.shape[:2]
    roi = cv2.resize(rgb, (960, 540), interpolation=cv2.INTER_AREA)[270:454]
    r, g, b = cv2.split(roi.astype(np.int16))
    if local == 3:
        roi = cv2.copyMakeBorder(
            cv2.resize(roi, (480, len(roi)), interpolation=cv2.INTER_AREA),
            0,
            0,
            240,
            240,
            cv2.BORDER_REPLICATE,
        )
        r, g, b = cv2.split(roi.astype(np.int16))
    if local in (2, 3):
        # In headlight glare, segment the sharp luminance edges separately
        # from the chroma that bleeds into the narrow asphalt gap.
        luma = (r + 2 * g + b) // 4
        back = cv2.morphologyEx(luma, cv2.MORPH_OPEN, np.ones((1, 71), np.uint8))
        yellow = (
            (np.minimum(r, g) - b >= 18)
            & (abs(r - g) <= 12)
            & (luma - back >= 35)
            & (luma >= 100)
        )
    elif local:
        # Local chroma ridges isolate faded paint in warm illumination.
        def ridge(channel):
            return channel - cv2.morphologyEx(
                channel, cv2.MORPH_OPEN, np.ones((1, 37), np.uint8)
            )

        cr, cg = ridge(r - b), ridge(g - b)
        bright = ridge((r + g + b) // 3)
        yellow = (
            (cr >= 12)
            & (bright >= 18)
            & (r > b)
            & (g > b)
            & (r >= g - 5)
            & (cr + cg >= 19)
        )
    else:
        yellow = (
            (r - b > 18)
            & (g - b > 8)
            & (r > 88)
            & (r >= g - 6)
            & (r - g < 0.75 * (r - b))
        )
    tracks = []
    for y, row in enumerate(yellow):
        bounds = np.flatnonzero(np.diff(np.r_[0, row, 0])).reshape(-1, 2)
        runs = [(l, u) for l, u in bounds if 2 <= u - l <= 30]
        for (l, u), (v, r0) in zip(runs, runs[1:]):
            width = (u - l + r0 - v) / 2
            if (
                not 0.35 * width <= v - u <= 2.8 * width
                or min(u - l, r0 - v) < 0.5 * width
            ):
                continue
            if l < 5 or r0 >= 955:
                continue
            if row[u:v].mean() > 0.2:
                continue
            # Compare chroma with local asphalt, including the inter-line gap.
            diff = (
                luma[y]
                if local in (2, 3)
                else r[y] - b[y] if not local else (r[y] - b[y]) + bright[y] // 2
            )
            ref = max(
                diff[l - 5 : l].mean(), diff[u:v].mean(), diff[r0 : r0 + 5].mean()
            )
            if min(diff[l:u].mean(), diff[v:r0].mean()) - ref < 12:
                continue
            mid = (l + r0) * 0.5
            near = [
                t
                for t in tracks
                if 0 < y - t[-1][0] <= 6
                and abs(mid - t[-1][1]) <= 3 * (y - t[-1][0]) + 2
            ]
            if near:
                track = min(near, key=lambda t: abs(mid - t[-1][1]))
            else:
                track = []
                tracks.append(track)
            track.append((y, mid, (l + u) * 0.5, (v + r0) * 0.5))
    for track in sorted(tracks, key=len, reverse=True):
        if len(track) < 45:
            break
        y, x, left, right = np.asarray(track).T
        if len(y) < 0.7 * np.ptp(y) or y[-1] < 85:
            continue
        fit = np.polyfit(y, x, 2)
        if abs(fit[0]) > 0.008 or np.percentile(abs(x - np.polyval(fit, y)), 90) > 3:
            continue
        horizon = np.polyval(np.polyfit(y, x, 1), 0)
        if not 210 < horizon < 750:
            continue
        if local == 1 and (len(y) < 68 or len(y) < 0.8 * np.ptp(y)):
            continue
        sep = right - left
        if np.median(sep[-15:]) < 1.12 * np.median(sep[:15]):
            continue
        if local == 3:
            if not 365 < horizon < 595 or np.min(left) < 240 or np.max(right) > 719:
                continue
            left, right = (left - 240) * 2, (right - 240) * 2
        yield [
            np.rint(np.stack((a * w / 960, (y + 270) * h / 540), axis=1)).astype(int)
            for a in (left, right)
        ]


def double_yellow(rgb):
    pairs = list(paired_tracks(rgb, False))
    if not pairs:
        pairs = list(paired_tracks(rgb, True))
    if not pairs:
        pairs = list(paired_tracks(rgb, 2))
    if not pairs:
        pairs = list(paired_tracks(rgb, 3))
    yield from pairs


def multicolor(rgb, xy, widths):
    """Three ordered chromatic bands along a single detected marking."""
    if len(xy) < 36:
        return None
    h, w = rgb.shape[:2]
    x, y = xy.T
    half = np.maximum(2, np.rint(widths * 0.65).astype(int))
    valid = (x >= half) & (x + half < w) & (half >= 6)
    if valid.sum() < 36:
        return None
    xx = x[:, None] + np.rint(half[:, None] * np.linspace(-1, 1, 31)).astype(int)
    hsv = cv2.cvtColor(rgb[y[valid, None], xx[valid]], cv2.COLOR_RGB2HSV)
    hue, s, v = cv2.split(hsv)
    bands = np.select(
        [
            (hue < 10) | (hue >= 170),
            (hue >= 17) & (hue <= 36),
            (hue >= 40) & (hue <= 85),
            (hue >= 95) & (hue <= 130),
        ],
        [1, 2, 3, 4],
        0,
    )
    bands[(s < 85) | (v < 65)] = 0
    names = ["", "red", "yellow", "green", "blue"]
    orders = []
    for row in bands:
        starts = np.r_[0, np.nonzero(np.diff(row))[0] + 1, 31]
        runs = [row[a] for a, b in zip(starts, starts[1:]) if b - a >= 4 and row[a]]
        if len(runs) == 3 and len(set(runs)) == 3:
            orders.append(tuple(names[k] for k in runs))
    if orders:
        from collections import Counter

        order, n = Counter(orders).most_common(1)[0]
        if n >= len(bands) * 0.75:
            return order


def samples(rgb, xy):
    h, w = rgb.shape[:2]
    x, y = xy.T
    radius = np.clip(((y / h - 0.42) * w * 0.025).astype(int), 3, 25)
    rows = rgb[
        y[:, None],
        (
            x[:, None] + np.rint(radius[:, None] * np.linspace(-2, 2, 25)).astype(int)
        ).clip(0, w - 1),
    ].astype(np.float32)
    base = np.minimum(rows[:, :4].mean(1), rows[:, -4:].mean(1))
    fg = rows[:, 6:19]
    paint = fg[np.arange(len(x)), fg.mean(2).argmax(1)]
    delta = paint - base
    valid = delta.mean(1) > 22
    return (
        np.concatenate(
            [
                paint / 255,
                base / 255,
                delta / 255,
                paint / (paint.mean(1, keepdims=True) + 5),
                delta / (delta.mean(1, keepdims=True).clip(0) + 15),
            ],
            axis=1,
        ),
        valid,
    )


def classify(rgb, xy, weights):
    x, valid = samples(rgb, xy)
    if valid.sum() < 8 or valid.mean() < 0.42:
        return "unknown"
    if "layers" in weights:
        z = (x[valid] - weights["mean"]) / weights["std"]
        for i, (matrix, bias) in enumerate(weights["layers"]):
            if i:
                z = np.maximum(z, 0)
            z = z @ np.asarray(matrix).T + bias
        votes = z[:, 0]
    else:
        votes = x[valid] @ np.asarray(weights["w"]) + weights["b"]
    if (votes > 2).mean() >= 0.75:
        return "yellow"
    if (votes < -2).mean() >= 0.75:
        return "white"
    return "unknown"
