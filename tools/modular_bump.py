"""Local, multi-scale evidence for segmented speed humps. No frame cache."""

import numpy as np
from concurrent.futures import ThreadPoolExecutor
from road_evidence import PROMPTS

TEXTS = (
    [
        "black and yellow rubber speed bump across a driveway",
        "segmented rubber speed bump across the bicycle lane",
        "a raised speed bump on the pavement",
        "a worn striped rubber speed breaker",
        "a black and white speed bump",
    ]
    + PROMPTS[4:]
    + [
        "a sidewalk beside the street",
        "parked bicycles",
        "pedestrian railings by a road",
        "a traffic island",
        "a curb with a flower bed",
        "a yellow and black striped kerb",
        "a painted dashed line on a road",
        "row of metal fence feet along a yellow line",
        "black pedestrian fence bases beside the road",
        "a row of barriers separating traffic lanes",
        "a flat crosswalk across an intersection",
        "rectangular asphalt patch on the road",
    ]
)


def band(im, alternatives=False):
    import cv2
    import numpy as np

    width = 480
    a = cv2.resize(
        np.asarray(im),
        (width, round(im.height * width / im.width)),
        interpolation=cv2.INTER_AREA,
    )
    lum = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    hue = cv2.subtract(np.minimum(a[:, :, 0], a[:, :, 1]), a[:, :, 2])
    light = cv2.addWeighted(lum, 0.8, hue, 1, 0)
    lines = cv2.HoughLinesP(
        cv2.Canny(light, 20, 45), 1, np.pi / 180, 32, minLineLength=53, maxLineGap=14
    )
    if lines is None:
        return []
    out = []
    for x, y, u, v in lines.reshape(-1, 4)[:60]:
        if u - x < 52 or abs(v - y) > 0.67 * (u - x):
            continue
        # Rectify the narrow band along its edge, look for an alternating
        # profile confined to the strip rather than extending down the road.
        xs = np.arange(max(0, x - 15), min(width, u + 16))
        ys = np.rint(y + (xs - x) * (v - y) / (u - x)).astype(int)
        if ys.min() < 17 or ys.max() + 17 >= len(light):
            continue
        rows = light[ys[None, :] + np.arange(-17, 18)[:, None], xs].astype(np.float32)
        rows = cv2.blur(rows, (3, 2))
        for pitch in (5, 7, 10, 14, 20, 28, 39, 53):
            if len(xs) < pitch * 4:
                break
            # Two adjoining high/low pairs and a quieter background.
            w = len(xs) - pitch * 4
            if not w:
                continue
            diff = rows[:, pitch:] - rows[:, :-pitch]
            # Preserve the original float32 accumulation order. Keep diff
            # intact for the transition test and reuse one temporary.
            alt = diff[:, :w] - diff[:, pitch:pitch+w]
            alt += diff[:, 2*pitch:2*pitch+w]
            alt -= diff[:, 3*pitch:3*pitch+w]
            alt *= .25
            bg = np.maximum(abs(alt[:5]).mean(0), abs(alt[-5:]).mean(0))
            score = abs(alt[6:-6]) - bg
            score = cv2.blur(score, (max(4, pitch), 2))
            _, val, _, (col, row) = cv2.minMaxLoc(score)
            if val < 18:
                continue
            # Reject a sustained brightness step between the two sides.
            flank = rows[:, col : col + 4 * pitch]
            if abs(flank[:5].mean() - flank[-5:].mean()) > 50:
                continue
            # A single shadow boundary can also give a large absolute
            # response. Require alternating transitions, not one strong edge.
            start = max(0, col - pitch // 2)
            stop = min(w, col + pitch // 2 + 1)
            transitions = np.stack(
                [
                    (-1) ** k
                    * diff[row + 5 : row + 8, start + k * pitch : stop + k * pitch]
                    for k in range(4)
                ]
            )
            if (transitions > 6).sum(0).max() >= 3 or (transitions < -6).sum(
                0
            ).max() >= 3:
                out.append(
                    (
                        round(val, 2),
                        int(xs[col]),
                        int(ys[col] + row - 11),
                        pitch,
                        round(float(v - y) / (u - x), 2),
                    )
                )
    ordered = sorted(out, reverse=True)
    if alternatives and ordered:
        best = ordered[0]
        center = best[1] + 2 * best[3]
        if center < width / 4 or center > width * 3 / 4:
            # Prefer a complete interior run with the same stripe spacing.
            interior = [
                p
                for p in ordered[1:]
                if p[0] >= 0.75 * best[0]
                and width / 4 <= p[1] + 2 * p[3] <= width * 3 / 4
            ]
            if interior:
                return [best, min(interior, key=lambda p: abs(p[3] - best[3]))]
    return ordered[:1]


def views(w, h):
    for x, y in [(0, 0.51), (0.12, 0.575), (0.38, 0.61), (0.64, 0.575), (0.76, 0.51)]:
        yield (round(w * x), round(h * y), round(w * (x + 0.24)), round(h * (y + 0.18)))
    for x, y in [(0, 0.6), (0.73, 0.6)]:
        yield (round(w * x), round(h * y), round(w * (x + 0.27)), round(h * (y + 0.16)))
    # Narrower windows for entrances approaching the vanishing point.
    for x, y in (
        (0.20, 0.55),
        (0.29, 0.565),
        (0.42, 0.50),
        (0.55, 0.565),
        (0.64, 0.55),
    ):
        yield (
            round(w * x),
            round(h * y),
            round(w * (x + 0.16)),
            round(h * (y + 0.128)),
        )


def focus(im, box, peak):
    x, y, u, v = box
    val, c, r, p, slope = peak
    scale = (u - x) / 480
    midx = x + (c + 2 * p) * scale
    midy = y + (r + 2 * p * slope) * scale
    size = min(u - x, max(0.45 * (u - x), p * scale * 12))
    w, h = im.size
    return [
        (
            max(0, int(midx - size * t)),
            max(0, int(midy - size * t * 0.4)),
            min(w, int(midx + size * t)),
            min(h, int(midy + size * t * 0.4)),
        )
        for t in (0.5, 0.83)
    ]


def local_views(im, box):
    from PIL import ImageOps

    x, y, u, v = box
    cx, cy = (x + u) / 2, (y + v) / 2
    w, h = im.size

    def crop(t):
        d = (u - x) * t
        return im.crop(
            (
                max(0, int(cx - d)),
                max(0, int(cy - d * 0.36)),
                min(w, int(cx + d)),
                min(h, int(cy + d * 0.36)),
            )
        )

    return [ImageOps.autocontrast(crop(t), cutoff=1) for t in (1.0, 1.4)]


def pattern(im, target_width=1920):
    import cv2
    import numpy as np

    w, h = im.size
    top = int(0.47 * h)
    a = np.asarray(im.crop((0, top, w, int(0.85 * h))))
    scale = min(1.0, target_width / w)
    if scale < 1:
        a = cv2.resize(a, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    r, g, b = cv2.split(a)
    color = np.minimum(r, g).astype(np.float32) - b
    gray = cv2.cvtColor(a, cv2.COLOR_RGB2GRAY)
    mask = (color - cv2.blur(color, (5, 41)) > 9).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((2, 3), np.uint8))
    peaks = []
    for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, u, v = cv2.boundingRect(c)
        if (
            4 <= u <= 85
            and 2 <= v <= 40
            and 0.75 <= u / v <= 9
            and cv2.contourArea(c) > 0.27 * u * v
        ):
            peaks.append((x + u / 2, y + v / 2, u, v))
    peaks.sort()
    out = []
    for k, (x, y, u, v) in enumerate(peaks):
        for j in range(k + 1, len(peaks)):
            X, Y, U, V = peaks[j]
            dx, dy = X - x, Y - y
            if dx > min(150, 3.6 * u):
                break
            if dx < 1.25 * u or abs(dy) > 0.7 * dx or not 0.5 * u <= U <= 2 * u:
                continue
            chain = [(x, y), (X, Y)]
            for p, q, l, t in peaks[j + 1 :]:
                d = (p - chain[-1][0]) / dx
                if d > 1.52:
                    break
                if (
                    0.60 < d
                    and abs(q - y - (p - x) * dy / dx) < max(2.5, 0.65 * v)
                    and 0.45 * u < l < 2.3 * u
                    and 0.34 * v < t < 2.6 * v
                ):
                    chain.append((p, q))
            if len(chain) < 4 or chain[-1][0] - x < 50:
                continue
            xs, ys = np.array(chain).T
            mx, my = ((xs[1:] + xs[:-1]) / 2).astype(int), (
                (ys[1:] + ys[:-1]) / 2
            ).astype(int)
            bright = gray[ys.astype(int), xs.astype(int)].astype(float)
            dark = gray[my, mx].astype(float)
            hue = color[ys.astype(int), xs.astype(int)]
            ch = np.minimum(hue[:-1], hue[1:]) - color[my, mx]
            if (
                np.median(ch) < 10
                or np.median(np.minimum(bright[:-1], bright[1:]) - dark) < 7
            ):
                continue
            pad = max(v, 0.23 * dx)
            box = (
                max(0, int((x - 0.8 * dx) / scale)),
                top + int((min(ys) - pad) / scale),
                min(w, int((xs[-1] + 0.8 * dx) / scale)),
                top + int((max(ys) + pad) / scale),
            )
            out.append((len(chain), box))
    return sorted(out, reverse=True)[:2]


def prepared_batches(m, crops):
    """Overlap the next CPU resize with IPC inference, in original batch order."""
    from perception_schedule import batches

    if not m.cfg.get("inference_service"):
        yield from batches(crops)
        return
    proc = m.proc.image_processor
    if (
        not proc.do_resize
        or proc.image_mean != [0.5] * 3
        or proc.image_std != [0.5] * 3
        or not proc.do_normalize
        or not proc.do_rescale
        or proc.rescale_factor != 1 / 255
    ):
        yield from batches(crops)
        return
    size = (proc.size["width"], proc.size["height"])
    if m.cfg.get("bump_stream") and all(im.size==size and im.mode=="RGB" for im in crops):
        # Keep the 24-region boundary and ordering used for dedup and inference.
        yield from batches(crops, 24)
        return
    with ThreadPoolExecutor(max_workers=3) as pool:
        pending = []
        for part in batches(crops, 24 if m.cfg.get("bump_stream") else 12):
            current = [pool.submit(im.resize, size, proc.resample) for im in part]
            if pending:
                yield [f.result() for f in pending]
            pending = current
        if pending:
            yield [f.result() for f in pending]


def scores(m, crops):
    import torch
    from perception_schedule import encode

    if not hasattr(m, "module_bank"):
        inputs = m.proc(text=TEXTS, padding="max_length", return_tensors="pt")
        with torch.inference_mode():
            m.module_bank = torch.nn.functional.normalize(
                m.model.get_text_features(
                    **{k: v.to(m.device) for k, v in inputs.items()}
                ).float(),
                dim=-1,
            )
    for part in prepared_batches(m, crops):
        if m.cfg.get("bump_stream"):
            from bump_stream import unique_regions

            unique, order = unique_regions(part)
            m.bump_saved = getattr(m, "bump_saved", 0) + len(part) - len(unique)
            m.bump_batches = getattr(m, "bump_batches", 0) + 1
            vectors = (encode(m, unique) @ m.module_bank.T).cpu().numpy()[order]
        else:
            vectors = (encode(m, part) @ m.module_bank.T).cpu().numpy()
        for vector in vectors:
            positive = float(vector[:5].max())
            yield positive, positive - float(vector[5:].max()), int(vector.argmax())


def multiscale_pattern(im):
    first = pattern(im)
    if first or im.width <= 1920:
        return first
    return pattern(im, 2176)


def detect(m, images, stats):
    fn = multiscale_pattern if getattr(m, "cfg", {}).get("bump_stream") else pattern
    with ThreadPoolExecutor(max_workers=2) as pool:
        patterns = [
            (getattr(im, "_pattern_future", None) or pool.submit(fn, im))
            if min(im.size) >= 64 else None for im in images
        ]
        return _detect(m, images, stats, patterns)


def active_windows(im):
    import cv2

    for b in views(*im.size):
        crop = im.crop(b)
        gray = cv2.cvtColor(
            cv2.resize(np.asarray(crop), (192, 80), interpolation=cv2.INTER_AREA),
            cv2.COLOR_RGB2GRAY,
        )
        if np.count_nonzero(cv2.Canny(gray, 18, 40)) >= 80:
            yield b, crop


def supported_generic_band(scores, margins, peak):
    """A single weaker view needs repeated modules and three positive margins."""
    if min(scores) >= .17:
        return True
    return (peak[0] >= 45 and min(margins) >= .004
            and min(scores) >= .16 and sum(scores)/3 >= .17)


def _detect(m, images, stats, patterns):
    from frame_road_objects import BUMP

    stream = getattr(m, "cfg", {}).get("bump_stream")
    windows = []
    crops = []
    for i, im in enumerate(images):
        if min(im.size) < 64:
            continue
        regions = getattr(im, "_bump_windows", None) if stream else None
        if regions is not None:
            del im._bump_windows
            if hasattr(im, "_bump_route"):
                from bump_router import VERSION

                scanned, selected, extra, digest = im._bump_route
                m.cfg["bump_router"] = VERSION
                m.cfg["router_sha256"] = digest
                stats["router_frames"] = stats.get("router_frames", 0) + 1
                stats["router_windows"] = stats.get("router_windows", 0) + scanned
                stats["router_temporal"] = stats.get("router_temporal", 0) + extra
                stats["router_skipped"] = (
                    stats.get("router_skipped", 0) + scanned - selected
                )
            stats["bump_prefetched"] = stats.get("bump_prefetched", 0) + len(regions)
        for b, crop in regions if regions is not None else active_windows(im):
            windows.append((i, b))
            crops.append(crop)
    stats["bump_windows"] = stats.get("bump_windows", 0) + len(crops)
    candidates = []
    details = []
    for (i, box), crop, (score, gap, cls) in zip(windows, crops, scores(m, crops)):
        if score < 0.14 or gap < 0.005:
            continue
        peaks = band(images[i].crop(box), True) if stream else band(crop)
        for peak in peaks:
            boxes = focus(images[i], box, peak)
            details.extend(images[i].crop(b) for b in boxes)
            candidates.append((i, box, score, gap, cls, peak))
    for i, im in enumerate(images):
        if min(im.size) < 64:
            continue
        for count, box in patterns[i].result()[:1]:
            details.extend(local_views(im, box))
            candidates.append((i, box, None, None, None, None))
    stats["bump_details"] = stats.get("bump_details", 0) + len(details)
    verified = scores(m, details)
    hits = {}
    backups = {}
    recovery = {}
    for i, box, p, gap, cls, peak in candidates:
        weak_generic = False
        a, ga, ca = next(verified)
        b, gb, cb = next(verified)
        if p is not None:
            # Reject patches, kerbs and shadows even if the generic hump prompt wins.
            if (
                min(a, b) < 0.14
                or min(ga, gb) < -0.006
                or max(ga, gb) < 0.005
                or max(ga, gb, gap) < 0.01
            ):
                continue
            weak_generic = cls == ca == cb == 2 and min(a,b,p) < .17
            if weak_generic and not supported_generic_band((a,b,p),(ga,gb,gap),peak):
                continue
            score = (a + b + p) / 3
            kind = "oriented-band"
        else:
            if min(a, b) < 0.14 or min(ga, gb) < 0 or max(ga, gb) < 0.01:
                continue
            score = (a + b) / 2
            kind = "modular-band"
        hit = dict(
            label=BUMP,
            box=box,
            score=round(score, 5),
            region=True,
            expanded=True,
            priority=False,
            structure=kind,
            scale="local-rubber",
            verification_margin=round(min(ga, gb), 5),
        )
        if stream and peak:
            hit["_band_peak"] = peak
        # A borderline generic proposal must never displace an existing
        # specialist or its alternate, even if its mean score is higher.
        if weak_generic:
            if i not in recovery or recovery[i]["score"] < score:
                recovery[i] = hit
            continue
        if i not in hits or hits[i]["score"] < score:
            if i in hits:
                backups[i] = hits[i]
            hits[i] = hit
        elif i not in backups or backups[i]["score"] < score:
            backups[i] = hit
    if stream:
        for i, alt in backups.items():
            hits[i]["_alternate"] = alt
    for i, hit in recovery.items():
        hits.setdefault(i, hit)
    if getattr(m, "cfg", {}).get("bump_stream"):
        stats["bump_reused_regions"] = getattr(m, "bump_saved", 0)
        stats["bump_encoder_batches"] = getattr(m, "bump_batches", 0)
    return hits
