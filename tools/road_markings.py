"""Road marking evidence in a canonical 960x540 camera view, from raw pixels only."""

import cv2
import numpy as np


def islands(gray, prob):
    road = gray[270:484]
    residual = cv2.subtract(
        road, cv2.morphologyEx(road, cv2.MORPH_OPEN, np.ones((1, 53), np.uint8))
    )
    binary = (residual > np.maximum(16, road * 0.19)) & (road > 58)
    paint = cv2.morphologyEx(
        binary.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 3), np.uint8)
    )
    _, lab, stats, _ = cv2.connectedComponentsWithStats(paint)
    for k, (x, y, w, h, n) in enumerate(stats[1:], 1):
        if (
            h < 3
            or h > 42
            or n < 21
            or w < 5
            or w > 110
            or n < 0.25 * w * h
            or not 5 <= n / h <= 47
        ):
            continue
        r, c = np.where(lab[y : y + h, x : x + w] == k)
        dash = prob[2, r + y + 54, c + x].mean()
        if dash < 0.24 or np.median(residual[y + r, x + c]) < 22:
            continue
        yield (y + 270, y + 269 + h, x + c.mean(), n / h, float(dash))


def chains(points):
    # Fit through three physically distinct dashes. Check growth and gap pitch
    # in the direction of the observer, without assuming a straight road.
    points = sorted(points)
    for i, b in enumerate(points):
        before = [
            a
            for a in points[:i]
            if 2 <= b[0] - a[1] <= max(9, b[1] - b[0] + 5) and abs(b[2] - a[2]) < 52
        ]
        after = [
            a
            for a in points[i + 1 :]
            if 2 <= a[0] - b[1] <= max(14, a[1] - a[0] + 5) and abs(b[2] - a[2]) < 84
        ]
        for a in before:
            for c in after:
                t = np.array((a, b, c))
                y = t[:, :2].mean(1)
                x, w, p = t[:, 2:].T
                if (
                    y[2] - y[0] < 12
                    or p.mean() < 0.49
                    or w[2] < max(9, 1.12 * w[0])
                    or w[2] > 3.8 * w[0]
                ):
                    continue
                pitches = np.diff(y)
                if not 0.8 < pitches[1] / pitches[0] < 2.9:
                    continue
                slope = (x[2] - x[0]) / (y[2] - y[0])
                if abs(slope) > 2.55 or abs(x[1] - x[0] - slope * pitches[0]) > max(
                    2.4, w[1] * 0.22
                ):
                    continue
                if np.any(np.diff(w) < -3) or np.max(np.abs(np.diff(w))) > w[1] * 1.1:
                    continue
                yield t, slope


def junctions(gray, prob):
    # Search for the parent past the last painted dash and an outward arm above
    # the contact. The arm can reverse slope on short urban bends.
    points = list(islands(gray, prob))
    tracks = list(chains(points))
    if not tracks:
        return
    back = cv2.morphologyEx(gray, cv2.MORPH_OPEN, np.ones((1, 37), np.uint8))
    signal = cv2.subtract(gray, back)
    paint = (signal >= 12) & (gray >= 48)
    for track, slope in tracks:
        a, b, c = track
        y0 = int(c[1])
        if y0 > 452:
            continue
        x0 = c[2] + slope * (y0 - c[:2].mean())
        # Repeated paint on both sides of one axis denotes speed strips.
        if any(
            q[0] > y0 + 1
            and q[0] < y0 + max(18, c[1] - c[0] + 7)
            and abs(q[2] - x0 - slope * ((q[0] + q[1]) / 2 - y0)) < max(5, 0.52 * c[3])
            and q[3] >= 0.68 * c[3]
            for q in points
        ):
            continue
        for sign in [-1, 1]:
            if slope * sign < 0.2:
                continue
            # Solid paint has to continue toward the camera beyond the fork.
            y = np.arange(6, 42)
            slopes = np.linspace(
                max(0.25, sign * slope - 0.85), min(2.7, sign * slope + 0.55), 13
            )
            offsets = np.arange(0.28 * c[3], min(47, 2 * c[3] + 10), 2)
            xs = x0 + sign * (offsets[:, None, None] + slopes[None, :, None] * y)
            ix = np.rint(xs).astype(int).clip(0, 959)
            fit = paint[y + y0, ix].mean(2)
            if fit.max() < 0.71:
                continue
            i, j = np.unravel_index(fit.argmax(), fit.shape)
            axis = x0 + sign * offsets[i]
            # Find a distinct stripe beyond the gap on the far side of the junction.
            up = np.arange(2, min(42, y0 - int(a[0]) + 5))
            upper = np.linspace(-2.6, sign * slope - 0.26, 40)
            arc = axis - sign * upper[:, None] * up
            xi = np.rint(arc).astype(int).clip(0, 959)
            sep = sign * (arc - x0) + slope * sign * up
            support = paint[y0 - up, xi] & (sep > c[3] * 0.45)
            k = int(support.sum(1).argmax())
            if support[k].mean() < 0.56 or sep[k, -1] - sep[k, 0] < 8:
                continue
            # Require a dark valley separating the solid from the dashed markings.
            bridge = arc[k, None, :] + np.linspace(0.15, 0.85, 7)[:, None] * (
                x0 - slope * up - arc[k, None, :]
            )
            if (
                paint[y0 - up, np.rint(bridge).astype(int).clip(0, 959)]
                .all(axis=0)
                .mean()
                > 0.40
            ):
                continue
            bounds = [a[2], c[2], axis, arc[k, -1], xs[i, j, -1]]
            yield [
                -sign,
                max(0, int(min(bounds)) - 12),
                int(a[0]) - 7,
                min(960, int(max(bounds)) + 12),
                y0 + 43,
                float(sign * slope - upper[k]),
                float(35 * fit[i, j]),
            ]


def repeated_bands(gray):
    """Find synchronized rows of short paint blocks on two perspective axes."""
    road = gray[272:476]
    contrast = cv2.subtract(
        road, cv2.morphologyEx(road, cv2.MORPH_OPEN, np.ones((1, 61), np.uint8))
    )
    paint = ((contrast > np.maximum(14, road * 0.16)) & (road > 52)).astype(np.uint8)
    _, _, stats, centers = cv2.connectedComponentsWithStats(
        cv2.morphologyEx(paint, cv2.MORPH_OPEN, np.ones((2, 3), np.uint8))
    )
    blocks = [
        (x, y, w, h)
        for (x, y), (_, _, w, h, n) in zip(centers[1:], stats[1:])
        if 5 <= w <= 90
        and 3 <= h <= 36
        and n >= 0.32 * w * h
        and n >= 22
        and w >= h * 0.85
    ]
    if len(blocks) > 240:
        return False
    pairs = []
    for x, y, w, h in blocks:
        for r, b, v, d in blocks:
            if (
                not 1.25 * w < r - x < 630
                or abs(b - y) > max(4, h * 0.6)
                or not 0.45 < v / w < 2.2
                or not 0.5 < d / h < 2
            ):
                continue
            pairs.append((y, x, r))
    if len(pairs) > 600:
        return False
    for y, x, r in pairs:
        aligned = [
            (b, u, v)
            for b, u, v in pairs
            if 5 < b - y < 105
            and abs(u - x) < 3 * (b - y)
            and abs(v - r) < 3 * (b - y)
            and 0.90 < (v - u) / (r - x) < 2.8
        ]
        for b, u, v in aligned:
            if b - y < 22:
                continue
            if (
                sum(
                    4 < c - y < b - y - 4
                    and abs(i - x - (u - x) * (c - y) / (b - y)) < 5
                    and abs(j - r - (v - r) * (c - y) / (b - y)) < 5
                    for c, i, j in aligned
                )
                >= 2
            ):
                return True
    return False
