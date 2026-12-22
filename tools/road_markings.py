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


def oblique_forks(gray, prob):
    """Fit short, foreshortened dash runs in x, then verify the other arm."""
    top = 255
    road = gray[top:460]
    response = cv2.subtract(
        road, cv2.morphologyEx(road, cv2.MORPH_OPEN, np.ones((9, 35), np.uint8))
    )
    paint = ((response > 22) & (road > 65)).astype(np.uint8)
    _, _, stats, _ = cv2.connectedComponentsWithStats(paint)
    mask = cv2.dilate(paint, np.ones((3, 3), np.uint8))
    for sign in (1, -1):
        blocks = []
        for x, y, w, h, n in stats[1:].tolist():
            if not (
                8 <= w <= 58 and 1 <= h <= 10 and w >= 3 * h and n >= 10 and y >= 20
            ):
                continue
            mid = (x + w * 0.5 - 480) * sign
            if mid < 45:
                continue
            score = float(prob[2, y + 39 : y + 39 + h, x : x + w].max())
            if score > 0.08:
                blocks.append((mid, y + h * 0.5, w, score))
        if len(blocks) > 55:
            continue
        blocks.sort()
        for i, (x, y, w, s) in enumerate(blocks):
            for r, b, v, _ in blocks[i + 2 :]:
                if r - x > 160:
                    break
                if r - x < 30 or not 0.13 < (b - y) / (r - x) < 0.48 or v < w * 0.95:
                    continue
                rate = (b - y) / (r - x)
                chain = [
                    a
                    for a in blocks[i:]
                    if a[0] <= r and abs(a[1] - y - rate * (a[0] - x)) < 1.65
                ]
                if len(chain) < 4 or np.mean([a[3] for a in chain]) < 0.25:
                    continue
                pitch = np.diff([a[0] for a in chain])
                if pitch.min() < 6 or pitch.max() > 2.4 * pitch.min():
                    continue
                # A solid stripe runs back from the junction, separate from the dashes.
                steps = np.arange(1, 49)
                offsets = np.arange(0, min(68, 2.7 * v), 3)
                rays = np.linspace(rate + 0.17, 1.2, 19)
                xx = r + offsets[:, None, None] - steps
                yy = b + rate * offsets[:, None, None] - steps * rays[None, :, None]
                support = mask[
                    np.rint(yy).astype(int).clip(0, 204),
                    np.rint(480 + sign * xx).astype(int).clip(0, 959),
                ]
                fit = support.mean(2)
                k, j = np.unravel_index(fit.argmax(), fit.shape)
                if fit[k, j] < 0.75 or support[k, j, -18:].sum() < 11:
                    continue
                join = r + offsets[k]
                if join >= 452:
                    continue
                edge = b + rate * offsets[k]
                axis = 480 + sign * (join + steps)
                out = mask[
                    np.rint(edge + steps * np.linspace(0.09, 0.68, 18)[:, None])
                    .astype(int)
                    .clip(0, 204),
                    np.rint(axis).astype(int).clip(0, 959),
                ]
                if out.mean(1).max() < 0.55:
                    continue
                lo, hi = sorted([480 + sign * (x - 15), 480 + sign * (join + 22)])
                yield (
                    -sign,
                    int(lo),
                    int(top + min(y - 8, edge - rays[j] * 48)),
                    int(hi),
                    int(top + edge + 20),
                    float((rays[j] - rate) / rate),
                    float(fit[k, j] * 32),
                )
                break


def curb_support(prob, hit, size):
    """Check for a road edge without separate solid paint along the outer arm."""
    if len(prob) < 5:
        return False
    w, h = size
    x, y, r, b = hit["box"]
    top = max(0, round(y * 540 / h) - 216)
    end = min(270, round((y + 0.65 * (b - y)) * 540 / h) - 216)
    if end - top < 8:
        return False
    part = prob[:, top:end, round(x * 960 / w) : round(r * 960 / w)]
    if part.shape[2] < 10:
        return False
    if hit["direction"] == "right":
        part = part[:, :, ::-1]
    arm = part[:, :, part.shape[2] // 2 :]
    stripe = arm[1].max(1)
    # The outer branch should have solid paint. A repeated dashed stroke alone
    # beside an unpainted curb cannot establish a fork.
    dash = arm[2].max(1)
    if stripe.mean() < 0.10 and (
        dash.mean() > 0.22 or stripe.mean() + dash.mean() < 0.18
    ):
        return True
    edge = arm[4].max(1)
    return bool(((edge > 0.48) & (stripe < 0.30)).mean() > 0.50)


def curb_contrast(image, hit):
    """Compare the outer arm to nearby dash paint under the same illumination."""
    patch = image.crop(tuple(hit["box"])).convert("RGB")
    if min(patch.size) < 10:
        return False
    upper = np.asarray(patch)[: int(0.62 * patch.height)]
    if hit["direction"] == "right":
        upper = upper[:, ::-1]
    mid = patch.width // 2

    def highlights(part):
        pixels = cv2.resize(part, (72, 42)).astype(np.float32)
        luma = pixels.mean(2)
        rgb = pixels[luma >= np.percentile(luma, 90)].mean(0)
        return (rgb[0] - rgb[2]) / max(1, rgb.mean()), rgb.mean()

    outer, bright = highlights(upper[:, mid:])
    inner, paint = highlights(upper[:, :mid])
    return bool(outer > 0.18 and outer - inner > 0.22 and bright < paint)


def transverse_joint(gray, box, size):
    """Look for a continuous lateral edge crossing both sides of the proposal."""
    w, h = size
    l, top, r, bottom = box
    x = int((l + r) * 480 / w)
    lo, hi = max(0, x - 180), min(960, x + 180)
    roi = gray[
        max(270, int(top * 540 / h) - 6) : min(490, int(bottom * 540 / h) + 4), lo:hi
    ]
    if roi.shape[0] < 10 or min(x - lo, hi - x) < 65:
        return False
    edges = cv2.Canny(roi, 40, 110)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 360, 65, minLineLength=175, maxLineGap=12)
    return lines is not None and any(
        a + lo < x - 45 and c + lo > x + 45 and abs(d - b) < 0.13 * (c - a)
        for a, b, c, d in lines.reshape(-1, 4)
    )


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
        and abs(x - 480) < 192 + 1.4 * y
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
