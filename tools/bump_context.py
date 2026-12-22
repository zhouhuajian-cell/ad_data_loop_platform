"""Second opinion on local rubber-strip proposals, before publishing a frame."""

import numpy as np
import cv2

POS = [
    "a raised rubber speed bump crossing a narrow street entrance",
    "a segmented speed hump spans the road from one side to the other",
    "a row of black and yellow rubber speed bumps across the bike lane",
    "a raised strip of speed bumps across a driveway viewed from the side",
    "a black and white rubber speed bump across the asphalt",
]
NEG = [
    "a yellow and black painted curb along the edge of the sidewalk",
    "a long black and yellow kerb separating the road from the trees",
    "a raised curb along the side of the street",
    "a black and yellow traffic island with plants",
    "dashed white lane markings painted on asphalt",
    "a road with broken white lines separating lanes of traffic",
    "white diagonal lines painted on the asphalt of a highway",
    "painted yellow stripes on the road",
    "a flat zebra crossing painted with white stripes",
    "a road with a median strip beside it",
]


def contexts(im, box):
    x, y, u, v = box
    cx, cy = (x + u) / 2, (y + v) / 2
    for t in (1, 1.75):
        w = min(im.width, (u - x) * t * 1.15)
        ht = min(im.height, max(w * 0.57, (v - y) * t * 1.12))
        a = max(0, min(im.width - w, cx - w / 2))
        b = max(0, min(im.height - ht, cy - ht / 2))
        yield im.crop((round(a), round(b), round(a + w), round(b + ht)))


def margins(m, crops):
    import torch
    from perception_schedule import encode

    if not hasattr(m, "bump_scene_bank"):
        tokens = m.proc(text=POS + NEG, padding="max_length", return_tensors="pt")
        with torch.inference_mode():
            text = m.model.get_text_features(
                **{k: t.to(m.device) for k, t in tokens.items()}
            )
            m.bump_scene_bank = torch.nn.functional.normalize(text.float(), dim=-1)
    sims = (encode(m, list(crops)) @ m.bump_scene_bank.T).cpu().numpy()
    return sims[:, : len(POS)].max(1) - sims[:, len(POS) :].max(1)


def relief(im, box):
    x, y, u, v = box
    region = im.crop((x, y, u, v))
    score = strip_contrast(region, 480)
    # Upsampling can make a near-field module wider than both flanks.
    if score < 12 and region.width < 480:
        score = max(score, strip_contrast(region, region.width))
    return score


def strip_contrast(region, w):
    gray = cv2.cvtColor(
        cv2.resize(
            np.asarray(region),
            (w, max(24, round(w * region.height / region.width))),
            interpolation=cv2.INTER_AREA,
        ),
        cv2.COLOR_RGB2GRAY,
    )
    # A raised strip has a continuous dark lip or dark modules, unlike
    # painted dashes on uniform pavement. Compare both sides of each edge.
    lines = cv2.HoughLinesP(
        cv2.Canny(gray, 18, 45), 1, np.pi / 180, 24, minLineLength=46, maxLineGap=13
    )
    score = 0.0
    if lines is None:
        return score
    for a, b, c, d in lines.reshape(-1, 4)[:50]:
        if c - a < 42 or abs(d - b) > 0.75 * (c - a):
            continue
        xs = np.arange(max(0, a - 14), min(w, c + 15))
        ys = np.rint(b + (xs - a) * (d - b) / (c - a)).astype(int)
        valid = (ys >= 14) & (ys + 14 < len(gray))
        if valid.sum() < 54:
            continue
        profile = gray[
            ys[valid][None, :] + np.arange(-14, 15)[:, None], xs[valid]
        ].astype(np.float32)
        profile = cv2.blur(profile, (3, 2))
        flank = np.minimum(profile[:4].mean(0), profile[-4:].mean(0))
        depth = flank - profile[6:-6].min(0)
        score = max(score, float(np.percentile(depth, 65)))
    return score


def painted_hatching(im, box):
    # Painted chevrons have repeated bright ridges across many scanlines
    # enclosed by long, nearly continuous diagonal borders.
    gray = cv2.cvtColor(
        cv2.resize(np.asarray(im.crop(box)), (480, 216), interpolation=cv2.INTER_AREA),
        cv2.COLOR_RGB2GRAY,
    )
    high = gray.astype(np.float32) - cv2.blur(gray, (31, 31))
    mask = ((high > 18) & (gray > np.median(gray) + 25)).astype(np.uint8)
    hits = cv2.HoughLinesP(mask, 1, np.pi / 180, 65, minLineLength=122, maxLineGap=6)
    if hits is None:
        return False
    for x, y, u, v in hits.reshape(-1, 4):
        if abs(y - v) < 90 or abs(u - x) < 35:
            continue
        # Count multiple distinct paint strokes to either side of the border.
        for sign in (-1, 1):
            ys = np.arange(min(y, v), max(y, v) + 1)
            xs = np.rint(x + (ys - y) * (u - x) / (v - y)).astype(int)
            for offset in (30, 55, 80):
                cols = xs + sign * offset
                keep = (cols >= 0) & (cols < 480)
                profile = mask[ys[keep], cols[keep]]
                if len(profile) > 80:
                    smooth = cv2.blur(profile[:, None], (1, 5)).ravel()
                    if np.count_nonzero(np.diff(smooth.astype(int)) == 1) >= 4:
                        return True
    return False


def supported(close, wide):
    # Strong local evidence may be diluted by surrounding sidewalks.
    return (close >= 0.012 and wide >= -0.015) or (close >= 0.022 and wide >= -0.022)


def verify_local(m, im, hit, adjacent):
    from modular_bump import band, focus

    peak = hit.pop("_band_peak", None)
    box = hit["box"]
    x, y, u, v = box
    depth = relief(im, box)
    if depth < 12:
        return None
    if hit.get("structure") == "oriented-band" and painted_hatching(im, box):
        return None
    close, wide = margins(m, contexts(im, box))
    evidence = dict(
        hit,
        strip_contrast=round(depth, 1),
        context_gaps=[round(float(s), 5) for s in (close, wide)],
    )
    if supported(close, wide):
        return dict(evidence, verification="road-context")
    if hit.get("structure") != "oriented-band":
        return None
    peaks = [peak] if peak else band(im.crop(box))
    if not peaks:
        return None
    _, col, _, pitch, slope = peaks[0]
    # A driveway strip can extend outside the multi-scale search window.
    # Only extend toward the outer side if the pattern is near that edge.
    center = (col + 2 * pitch) / 480
    sign = 1 if x + u > im.width else -1
    if (center - 0.5) * sign > 0.2 and wide > -0.025:
        left = max(0, min(im.width - (u - x), round(x + sign * (u - x) * 0.5)))
        ext = (left, y, left + u - x, v)
        if left != x and relief(im, ext) >= 12:
            extra = margins(m, contexts(im, ext))
            if extra[0] >= 0.010 and extra[1] >= -0.015:
                return dict(
                    evidence,
                    verification="side-extension",
                    side_gaps=[round(float(s), 5) for s in extra],
                )
    # Do not allow a different object in an adjacent frame to create a hit.
    if close < -0.015 or wide < -0.05:
        return None
    tight = margins(m, (im.crop(b) for b in focus(im, box, peaks[0])))
    if min(tight) < 0 or max(tight) < 0.005:
        return None
    for delta, other in adjacent():
        other_gaps = margins(m, contexts(other, box))
        if supported(*other_gaps) and relief(other, box) >= 12:
            return dict(
                evidence,
                verification="neighbor",
                neighbor_delta=delta,
                neighbor_gaps=[round(float(s), 5) for s in other_gaps],
            )
        if (
            abs(slope) < 0.16
            and depth >= 20
            and min(tight) >= 0.005
            and other_gaps.min() >= -0.01
            and relief(other, box) >= 20
            and band(other.crop(box))
        ):
            return dict(
                evidence,
                verification="transverse-track",
                neighbor_delta=delta,
                neighbor_gaps=[round(float(s), 5) for s in other_gaps],
            )
    return None
