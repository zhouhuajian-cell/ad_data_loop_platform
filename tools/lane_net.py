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


def model():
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
        nn.Conv2d(24, 3, 1),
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


def proposals(gray, prob):
    from perception_lane_fork import coherent_strokes, mask_pairs, segments

    mask = infer_mask(prob)
    solid, dashes = segments(mask)
    for s, y, x, w, a, b, join, rate in mask_pairs(solid, dashes):
        if b[0][-1] - a[0][0] < 15 or not coherent_strokes(a, b):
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
