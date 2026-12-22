"""Camera-only solid to dashed lane forks. Coordinates in the original frame."""

import cv2
import numpy as np

LABEL = "实线分叉虚线"
VERSION = "lane-fork-raw-1.0-rc6"
WIDTH = 960


def components(gray, contrast=20):
    # Local contrast removes most illumination changes on wet and night roads.
    back = cv2.morphologyEx(gray, cv2.MORPH_OPEN, np.ones((1, 51), np.uint8))
    mask = ((cv2.subtract(gray, back) > contrast) & (gray > 60)).astype(np.uint8)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
    out = []
    for k, (x, y, w, h, area) in enumerate(stats[1:], 1):
        if h < 4 or area < 14 or w > h * 3.8 + 4 or area / h > 55:
            continue
        yy, xx = np.where(labels[y : y + h, x : x + w] == k)
        widths = np.bincount(yy)
        xs = np.bincount(yy, weights=xx) / widths + x
        ys = np.arange(y, y + h)
        out.append((ys, xs, widths))
    return out


def coherent_strokes(a, b):
    """Perspective should preserve dash order and local direction."""
    near, far = b[0], a[0]
    if len(near) < 0.7 * len(far) or near[0] - far[-1] > 2.5 * len(far):
        return False
    if not 0.6 <= b[3].mean() / a[3].mean() <= 3:
        return False
    axis = (b[1].mean() - a[1].mean()) / (near.mean() - far.mean())
    for y, x, _, width in (a, b):
        # Short segments can be uncertain by approximately one stroke width.
        if abs((x[-1] - x[0]) - axis * (y[-1] - y[0])) > width.mean() + 0.55 * len(y):
            return False
    return True


def candidates(parts):
    for j, (ys, xs, widths) in enumerate(parts):
        if (
            ys[0] < 22
            or len(ys) < 64
            or ys[-1] < 132
            or np.median(widths) < 3
            or np.median(widths) > 35
        ):
            continue
        for side in (-1, 1):
            # The outer border stays continuous when the first dash touches the solid.
            outer = xs - side * widths * 0.5
            keep = widths < np.median(widths) * 2.5 + 5
            for _ in range(3):
                if keep.sum() < 0.50 * len(ys):
                    break
                curve = np.polyfit(ys[keep], outer[keep], 2)
                keep = np.abs(outer - np.polyval(curve, ys)) < 7
            if keep.sum() < 0.51 * len(ys) or abs(curve[0]) > 0.012:
                continue
            wid = np.polyfit(
                ys[keep], np.minimum(widths[keep], np.median(widths) * 1.55), 1
            )
            curve[1:] += side * 0.5 * wid
            slope = np.polyval(np.polyder(curve), np.mean(ys))
            if abs(slope) > 3.4 or abs(slope) < 0.12:
                continue
            dashes = []
            for k, (y, x, w) in enumerate(parts):
                if (
                    j == k
                    or y[0] < max(56, ys[0] - 8)
                    or y[-1] > ys[-1] + 6
                    or len(y) > len(ys) * 0.54
                ):
                    continue
                gap = (x - np.polyval(curve, y)) * side
                sw = max(3, np.polyval(wid, y.mean()))
                if (
                    not 5 < gap.mean() < 125
                    or not max(2.5, 0.35 * sw) <= np.median(w) <= sw * 3.2 + 2
                ):
                    continue
                if gap.min() < 1 or np.std(w) > np.median(w) * 0.85 + 1:
                    continue
                dashes.append((y, x, gap, w))
            for first in dashes:
                for second in dashes:
                    if second[0][0] < first[0][-1] + 3:
                        continue
                    if second[0][0] - first[0][-1] > max(12, 4 * len(first[0])):
                        continue
                    sep1, sep2 = first[2].mean(), second[2].mean()
                    if sep1 - sep2 < 3 and not (
                        sep1 >= 0.92 * sep2
                        and np.median(second[3]) > 1.18 * np.median(first[3])
                        and sep1 >= np.median(first[3]) * 1.8
                    ):
                        continue
                    if not 0.90 < len(second[0]) / len(first[0]) < 4:
                        continue
                    if not 0.65 < np.median(second[3]) / np.median(first[3]) < 3:
                        continue
                    y = np.concatenate((first[0], second[0]))
                    gaps = np.concatenate((first[2], second[2]))
                    line = np.polyfit(y, gaps, 1)
                    if not -1.45 < line[0] < 0.18:
                        continue
                    if np.mean(abs(gaps - np.polyval(line, y))) > max(
                        3, 0.22 * np.median(second[3])
                    ):
                        continue
                    # Estimate first paint contact, allowing for perspective growth.
                    half = (np.median(second[3]) + max(3, np.polyval(wid, y[-1]))) / 2
                    growth = max(
                        0,
                        wid[0],
                        min(
                            0.65,
                            (np.median(second[3]) - np.median(first[3]))
                            / (second[0].mean() - first[0].mean()),
                        ),
                    )
                    if growth - line[0] < 0.12:
                        continue
                    join = y[-1] + (np.polyval(line, y[-1]) - half) / (growth - line[0])
                    if (
                        join > ys[-1] + 15
                        or join < y[-1] - 15
                        or join - y[-1] > max(36, 1.2 * np.ptp(y))
                    ):
                        continue
                    if np.ptp(y) < 15 or np.polyval(line, y[0]) < 12:
                        continue
                    if coherent_strokes(first, second):
                        yield (side, curve, line, join, ys, first, second)


def semantic_support(prob, channel, y, x, ratio):
    # A nearby line inside the box cannot vouch for a different stroke.
    rows = np.rint(y * ratio).astype(int)
    valid = (rows >= 0) & (rows < prob.shape[1])
    if valid.mean() < 0.75:
        return 0.0
    cols = np.rint(x[valid]).astype(int)[:, None] + np.arange(-4, 5)
    return float(
        prob[channel, rows[valid, None], cols.clip(0, WIDTH - 1)].max(axis=1).mean()
    )


def raw_forks(image, prob=None):
    if min(image.size) < 64 or image.width > 8 * image.height:
        return
    gray = np.asarray(image.convert("L"))
    h, w = gray.shape
    top = int(h * 0.40)
    scale = w / WIDTH
    view = cv2.resize(
        gray[top : int(0.95 * h)],
        (WIDTH, round(0.55 * h / scale)),
        interpolation=cv2.INTER_AREA,
    )
    # Glare can join adjacent stripes. Retry with stronger local contrast.
    proposals = list(candidates(components(view)))
    if not proposals:
        proposals = candidates(components(view, contrast=32))
    for side, curve, line, join, ys, a, b in proposals:
        if prob is not None:
            ratio = 540 * w / (WIDTH * h)
            axis = np.arange(a[0][0], b[0][-1] + 1)
            parent = semantic_support(prob, 1, axis, np.polyval(curve, axis), ratio)
            dash = [semantic_support(prob, 2, q[0], q[1], ratio) for q in (a, b)]
            if parent < 0.15 or min(dash) < 0.10 or parent + min(dash) < 0.50:
                continue
        start = a[0][0]
        end = min(ys[-1], round(join) + 12)
        y = np.arange(start, end + 1)
        x = np.concatenate((np.polyval(curve, y), a[1], b[1]))
        box = [
            max(0, round((x.min() - 9) * scale)),
            round((start - 5) * scale) + top,
            min(w, round((x.max() + 9) * scale)),
            min(h, round((end + 4) * scale) + top),
        ]
        yield make_hit(
            box, side, 0.55 + min(0.22, len(y) / 300), "rgb", float(-line[0])
        )


def mask_pairs(solid, dashed):
    # Fit separation against scanline, not absolute x: the underlying road may bend.
    for sy, sx, sw in solid:
        if len(sy) < 52:
            continue
        for side in (-1, 1):
            seq = []
            for y, x, w in dashed:
                if y.mean() < sy[0] - 6 or y.mean() > sy[-1] or len(y) < 2:
                    continue
                gap = side * (x - np.interp(y, sy, sx))
                if not 3 < gap.mean() < 125:
                    continue
                seq.append((y, x, gap, w))
            seq.sort(key=lambda a: a[0][0])
            for a, b in (
                (a, b) for ix, a in enumerate(seq) for b in seq[ix + 1 : ix + 3]
            ):
                y1, y2 = a[0].mean(), b[0].mean()
                if (
                    b[0][0] - a[0][-1] < 2
                    or len(b[0]) < 0.25 * len(a[0])
                    or len(b[0]) > 5 * len(a[0])
                ):
                    continue
                if y2 - y1 < 4 or y2 - y1 > 9 * len(a[0]):
                    continue
                g1, g2 = a[2].mean(), b[2].mean()
                rate = (g1 - g2) / (y2 - y1)
                if g1 < 12 or g1 - g2 < 4 or not 0.13 < rate < 5.5:
                    continue
                if g2 > max(46, 3 * b[3].mean()):
                    continue
                # Estimate where the two paint boundaries touch in image coordinates.
                half = (np.interp(y2, sy, sw) + b[3].mean()) * 0.5
                join = y2 + (g2 - half) / (rate + 0.12)
                if join > sy[-1] + 14 or join - y2 > max(48, 2.3 * (y2 - y1)):
                    continue
                if abs(a[1].mean() - b[1].mean()) > 3.2 * (y2 - y1):
                    continue
                if min(a[2].min(), b[2].min()) < -4:
                    continue
                yield side, sy, sx, sw, a, b, join, rate


def segments(mask):
    groups = []
    for binary in [
        (mask[:, :, 1] > 220) & (mask[:, :, 2] < 45),
        (mask[:, :, 2] > 210) & (mask[:, :, 0] > 200) & (mask[:, :, 1] < 65),
    ]:
        _, labels, stats, _ = cv2.connectedComponentsWithStats(binary.astype(np.uint8))
        lines = []
        for k, (x, y, w, h, n) in enumerate(stats[1:], 1):
            if h < 2 or n < 4:
                continue
            r, c = np.where(labels[y : y + h, x : x + w] == k)
            widths = np.bincount(r)
            lines.append(
                (np.arange(y, y + h), x + np.bincount(r, weights=c) / widths, widths)
            )
        groups.append(lines)
    return groups


def make_hit(box, side, score, method, rate, neighbors=0):
    return dict(
        label=LABEL,
        box=list(map(int, box)),
        direction="left" if side < 0 else "right",
        score=round(score, 4),
        structure="solid-dash-fork",
        verification=method,
        neighbor_support=neighbors,
        gap_slope=round(rate, 4),
        version=VERSION,
        priority=True,
        region=True,
    )


class ForkDetector:
    """Run on the actual decoded image. Only timestamped sibling images can supply temporal support."""

    def __init__(self, weights=None):
        import os

        self.net = None
        weights = weights or os.getenv("UE5_LANE_FORK_WEIGHTS")
        if weights:
            import hashlib
            import io
            from pathlib import Path
            import torch
            from lane_net import model

            raw = Path(weights).read_bytes()
            self.digest = hashlib.sha256(raw).hexdigest()
            self.net = model()
            self.net.load_state_dict(
                torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
            )
            self.net.eval().to(memory_format=torch.channels_last)

    def match_batch(self, images, *, include_geometry=False):
        if self.net is None:
            return [
                sorted(raw_forks(im), key=lambda h: -h["score"])[:1] for im in images
            ]
        from lane_net import probabilities, proposals

        result = []
        for start in range(0, len(images), 16):
            batch = images[start : start + 16]
            frames = [np.asarray(im.convert("L")) for im in batch]
            for image, frame, prob in zip(
                batch, frames, probabilities(self.net, frames)
            ):
                h, w = frame.shape
                hits = {}
                for side, x, y, r, b, rate, support in proposals(
                    cv2.resize(frame, (960, 540)), prob
                ):
                    box = [x * w // 960, y * h // 540, r * w // 960, b * h // 540]
                    score = min(0.93, 0.5 + support / 350 + (b - y) / 700)
                    if side not in hits or hits[side]["score"] < score:
                        hits[side] = make_hit(box, side, score, "source-lane-net", rate)
                if include_geometry:
                    for h0 in raw_forks(image, prob):
                        key = -1 if h0["direction"] == "left" else 1
                        if key not in hits:
                            hits[key] = h0
                result.append(sorted(hits.values(), key=lambda h: -h["score"]))
        return result

    @staticmethod
    def aligned(hit, other, size):
        if hit["direction"] != other["direction"]:
            return False
        a, b = hit["box"], other["box"]
        return (
            abs((a[0] + a[2] - b[0] - b[2]) / 2) < size[0] * 0.065
            and abs(a[3] - b[3]) < size[1] * 0.11
        )

    def source_hits(self, im):
        return self.match_batch([im], include_geometry=True)[0]

    def match(self, image, path=None):
        hits = self.source_hits(image)
        if not hits or self.net is None:
            return hits
        from pathlib import Path
        import re
        from PIL import Image

        p = Path(path or "")
        if (
            not p.is_absolute()
            or p.suffix.lower() not in (".jpg", ".jpeg", ".png")
            or not re.fullmatch(r"\d{10}\.\d{3}", p.stem)
        ):
            return [
                h
                for h in hits
                if h["verification"] == "source-lane-net"
                and any(self.aligned(h, v, image.size) for v in raw_forks(image))
            ]
        stamp = int(p.stem.replace(".", ""))
        evidence = []
        for delta in (-100, 100, -200, 200, -300, 300):
            for jitter in (0, -1, 1, -2, 2):
                sec, ms = divmod(stamp + delta + jitter, 1000)
                neighbor = p.with_name(f"{sec}.{ms:03d}{p.suffix}")
                if neighbor.is_symlink() or not neighbor.is_file():
                    continue
                try:
                    with Image.open(neighbor) as im:
                        if im.size == image.size:
                            evidence.append(
                                (delta, self.source_hits(im.convert("RGB")))
                            )
                except (OSError, ValueError):
                    pass
                break
        accepted = {}
        for h in hits:
            supporting = [
                (t, o)
                for t, others in evidence
                for o in others
                if self.aligned(h, o, image.size)
            ]
            votes = len({t for t, o in supporting})
            if votes < 2:
                continue
            # Stationary repeated line fragments do not track an approaching fork.
            if not any(
                (o["box"][3] - h["box"][3]) * np.sign(t) > image.height * 0.006
                for t, o in supporting
            ):
                continue
            h = dict(
                h,
                neighbor_support=votes,
                score=round(min(0.98, h["score"] + 0.025 * votes), 4),
            )
            if (
                h["direction"] not in accepted
                or h["score"] > accepted[h["direction"]]["score"]
            ):
                accepted[h["direction"]] = h
        return sorted(accepted.values(), key=lambda h: -h["score"])
