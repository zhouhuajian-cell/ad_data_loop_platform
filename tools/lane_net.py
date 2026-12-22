"""CPU lane segmentation from source luminance. No annotation I/O."""

import cv2, numpy as np


def preprocess(im):
    h, w = im.shape
    im = cv2.resize(
        im[int(0.4 * h) : int(0.90 * h)], (512, 144), interpolation=cv2.INTER_AREA
    )
    back = cv2.GaussianBlur(im, (19, 19), 4)
    return np.stack(
        [
            (im.astype(np.float32) - 115) / 80,
            (im.astype(np.float32) - back).clip(-75, 75) / 40,
        ]
    )


def model(classes=3):
    from torch import nn

    def conv(a, b, stride=1, d=1):
        return nn.Sequential(
            nn.Conv2d(a, b, 3, stride=stride, padding=d, dilation=d, bias=False),
            nn.BatchNorm2d(b),
            nn.ReLU(),
        )

    return nn.Sequential(
        conv(2, 12, 2),
        conv(12, 16),
        conv(16, 24, 2),
        conv(24, 24),
        conv(24, 32, d=2),
        conv(32, 32, d=3),
        conv(32, 24),
        nn.Conv2d(24, classes, 1),
    )


def probabilities(net, frames):
    import torch

    with torch.inference_mode():
        inputs = torch.tensor(np.stack([preprocess(g) for g in frames])).contiguous(
            memory_format=torch.channels_last
        )
        a, b = net(torch.cat((inputs, inputs.flip(3)))).softmax(1).chunk(2)
        for v in ((a + b.flip(3)) * 0.5).numpy():
            yield cv2.resize(v.transpose(1, 2, 0), (960, 270)).transpose(2, 0, 1)


def infer_mask(prob):
    mask = np.zeros((540, 960, 3), np.uint8)
    roi = mask[216:486]
    roi[prob[1] > 0.52] = (0, 255, 0)
    roi[(prob[2] > 0.50) & (prob[2] > prob[1])] = (255, 0, 255)
    return mask


def stripe_evidence(gray, ys, xs, widths):
    # Measure the two edges separately. A shadow or a shoulder step only has one.
    center = np.rint(xs).astype(int)
    offsets = np.arange(-5, 6)
    sample = center[:, None] + offsets
    row = ys[:, None]
    fg = gray[row, sample.clip(0, 959)].astype(np.float32)
    reach = np.clip(widths // 2 + 3, 5, 16)[:, None]
    left = gray[row, (sample - reach).clip(0, 959)]
    right = gray[row, (sample + reach).clip(0, 959)]
    peaks = fg - np.maximum(left, right)
    best = peaks.argmax(axis=1)
    delta = peaks[np.arange(len(ys)), best]
    support = delta >= 12
    if support.mean() < 0.40:
        return None
    return float(np.percentile(delta, 65)), sample[np.arange(len(ys)), best]


def separate_dashes(gray, a, b, first, second):
    # A continuous stripe mistakenly split into pieces still has paint across the gap.
    gap_y = np.arange(a[0][-1] + 1, b[0][0])
    if len(gap_y) < 3:
        return False
    y1, y2 = a[0].mean(), b[0].mean()
    gap_x = np.interp(gap_y, [y1, y2], [np.median(first), np.median(second)])
    gap_w = np.interp(gap_y, [y1, y2], [np.median(a[3]), np.median(b[3])]).astype(int)
    mid = slice(len(gap_y) // 4, len(gap_y) - len(gap_y) // 4)
    if stripe_evidence(gray, gap_y[mid], gap_x[mid], gap_w[mid]) is not None:
        return False
    # Reject parallel pairs even when the segmentation width varies with range.
    if a[2].mean() - b[2].mean() < max(5.0, 0.18 * a[2].mean()):
        return False
    for q in (a, b):
        if len(q[0]) < 4 or np.ptp(q[1]) > 2.6 * len(q[0]):
            return False
    return True


def fragment_mask(gray, prob):
    # Restore gaps lost by the 4x output stride of the semantic head.
    roi = gray[216:486]
    residual = cv2.subtract(
        roi, cv2.morphologyEx(roi, cv2.MORPH_OPEN, np.ones((1, 45), np.uint8))
    )
    paint = (residual >= 17) & (roi > 75)
    mask = infer_mask(prob)
    dashes = paint & (prob[2] > 0.30) & (prob[2] > prob[1])
    mask[216:486, :, 0] = np.where(dashes, 255, 0)
    mask[216:486, :, 2] = mask[216:486, :, 0]
    return mask


def proposals(gray, prob):
    yield from evaluate_pairs(gray, infer_mask(prob))
    fragments = fragment_mask(gray, prob)
    yield from evaluate_pairs(gray, fragments)
    yield from dash_chain(gray, fragments)
    from road_markings import junctions, oblique_forks

    yield from junctions(gray, prob)
    yield from oblique_forks(gray, prob)


def dash_chain(gray, mask):
    """Use three distinct paint islands for very foreshortened forks."""
    from perception_lane_fork import segments

    solids, dashed = segments(mask)
    parts = [(y, x, w) for y, x, w in dashed if len(y) >= 3 and w.mean() >= 5]
    for sy, sx, sw in solids:
        if len(sy) < 64:
            continue
        for sign in (-1, 1):
            runs = []
            for y, x, w in parts:
                if y.mean() < sy[0] or y[-1] > sy[-1] - 15:
                    continue
                gap = sign * (x.mean() - np.interp(y.mean(), sy, sx))
                if 5 < gap < 105:
                    runs.append((y, x, w, gap))
            runs.sort(key=lambda q: q[0][0])
            for a, b, c in zip(runs, runs[1:], runs[2:]):
                trio = (a, b, c)
                yy, xx, ww, gaps = np.array(
                    [(y.mean(), x.mean(), w.mean(), g) for y, x, w, g in trio]
                ).T
                edges = gaps - (ww + np.interp(yy, sy, sw)) / 2
                if (
                    min(np.diff(yy)) < 4
                    or yy[2] - yy[0] < 15
                    or gaps[0] - gaps[2] < 2
                    or edges[0] - edges[2] < 6
                ):
                    continue
                if (
                    gaps[0] < 1.7 * ww[0]
                    or gaps[2] > (ww[2] + np.interp(yy[2], sy, sw)) * 0.5 + 8
                ):
                    continue
                slope = (xx[2] - xx[0]) / (yy[2] - yy[0])
                if abs(slope) > 3 or abs(xx[1] - xx[0] - slope * (yy[1] - yy[0])) > 3:
                    continue
                if any(
                    abs(x[-1] - x[0] - slope * (len(y) - 1)) > w.mean()
                    for y, x, w, g in trio
                ):
                    continue
                if any(
                    v[0][0] - u[0][-1] < 3 or len(v[0]) < 0.75 * len(u[0])
                    for u, v in zip(trio, trio[1:])
                ):
                    continue
                rows = (sy >= a[0][0]) & (sy <= c[0][-1] + 18)
                evidence = [stripe_evidence(gray, y, x, w) for y, x, w, g in trio]
                evidence.append(stripe_evidence(gray, sy[rows], sx[rows], sw[rows]))
                if any(v is None or v[0] < 24 for v in evidence):
                    continue
                if any(
                    stripe_evidence(
                        gray,
                        ys,
                        np.interp(ys, yy, xx),
                        np.interp(ys, yy, ww).astype(int),
                    )
                    is not None
                    for ys in (
                        np.arange(u[0][-1] + 1, v[0][0]) for u, v in zip(trio, trio[1:])
                    )
                ):
                    continue
                # A network can overestimate both widths. Check how much actual
                # asphalt is still visible between the last dash and its parent.
                asphalt = []
                for row, center in zip(c[0], c[1]):
                    lo, hi = sorted([round(center), round(np.interp(row, sy, sx))])
                    stripe = gray[row, lo : hi + 1]
                    if len(stripe) < 6:
                        continue
                    mid = np.percentile(stripe, [10, 80]).mean()
                    asphalt.append((stripe < mid).mean())
                if not asphalt or np.median(asphalt) > 1 / 3:
                    continue
                xs = np.concatenate([sx[rows], a[1], b[1], c[1]])
                yield [
                    sign,
                    max(0, int(xs.min() - 10)),
                    int(a[0][0] - 7),
                    min(960, int(xs.max() + 10)),
                    int(c[0][-1] + 22),
                    float((gaps[0] - gaps[2]) / (yy[2] - yy[0])),
                    min(v[0] for v in evidence),
                ]


def consistent_dash_axis(a, b):
    """Reject detached paint (e.g. arrow and expansion joint) on different axes."""
    axis = (b[1].mean() - a[1].mean()) / (b[0].mean() - a[0].mean())
    errors = []
    for y, x, _, widths in (a, b):
        if len(y) < 7:
            return True  # too short to estimate the tangent reliably
        tangent = np.polyfit(y, x, 1)[0]
        errors.append((axis - tangent) * len(y) / max(1, widths.mean()))
    # On a bend the secant lies between the two local tangents.
    return errors[0] * errors[1] <= 0 or max(map(abs, errors)) <= 1.0


def evaluate_pairs(gray, mask):
    from perception_lane_fork import coherent_strokes, mask_pairs, segments

    solid, dashes = segments(mask)
    for s, y, x, w, a, b, join, rate in mask_pairs(solid, dashes):
        if (
            b[0][-1] - a[0][0] < 15
            or not coherent_strokes(a, b)
            or not consistent_dash_axis(a, b)
        ):
            continue
        # A fork must have a visible parent beyond contact. Reject lane ends
        # and a pair whose projected axis cuts across the two paint strokes.
        y1, y2 = a[0].mean(), b[0].mean()
        if y[-1] - join < 20 or y1 < y[0]:
            continue
        slope = (b[1].mean() - a[1].mean()) / (y2 - y1)
        if abs(slope) > 2.5:
            continue
        residual = np.concatenate(
            [np.abs(q[1] - (a[1].mean() + slope * (q[0] - y1))) for q in (a, b)]
        )
        if np.percentile(residual, 80) > max(4, 0.6 * np.median(b[3])):
            continue
        start = max(y[0], a[0][0])
        end = min(y[-1], round(join) + 5)
        if end <= start:
            continue
        rows = (y >= start) & (y <= end + 30)
        pts = [(q[0], q[1], q[3]) for q in (a, b)] + [(y[rows], x[rows], w[rows])]
        evidence = [stripe_evidence(gray, *point) for point in pts]
        if any(v is None for v in evidence):
            continue
        # Reject edge responses from walls and shadow boundaries.
        if min(v[0] for v in evidence) < 24:
            continue
        if not separate_dashes(gray, a, b, evidence[0][1], evidence[1][1]):
            continue
        strength = [v[0] for v in evidence]
        xx = np.concatenate([q[1] for q in pts])
        yield [
            int(s),
            max(0, int(xx.min() - 12)),
            int(a[0][0] - 8),
            min(960, int(xx.max() + 12)),
            int(end + 9),
            round(float(rate), 3),
            min(strength),
        ]
