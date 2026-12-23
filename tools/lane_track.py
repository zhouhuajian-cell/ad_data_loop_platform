"""Short-lived raw-frame evidence for timestamped 10 Hz cameras."""

from collections import OrderedDict
from pathlib import Path
import re
import cv2
import numpy as np
from PIL import Image

TIMESTAMP_OFFSETS_MS = tuple(sorted(range(-8, 9), key=abs))


def lateral_track(track, height):
    """Check the outer junction edge as dash visibility changes the inner edge."""
    if len(track) < 4 or min(h.get("gap_slope", 0) for _, h in track) < 0.8:
        return False
    if any(h.get("curb_support") or h.get("curb_contrast") for _, h in track):
        return False
    if any(
        h["box"][2] - h["box"][0] < 1.7 * (h["box"][3] - h["box"][1]) for _, h in track
    ):
        return False
    times = [t for t, _ in track]
    left = track[0][1].get("direction") == "left"
    xs = [h["box"][2] if left else -h["box"][0] for _, h in track]
    speeds = np.diff(xs) / np.diff(times)
    return bool(
        min(speeds) > 0.003 * height
        and max(speeds) < 2.6 * min(speeds)
        and xs[-1] - xs[0] > 0.045 * height
        and np.ptp([h["box"][3] for _, h in track]) < 0.035 * height
    )


def advancing_fork(track, height):
    """A noisy box edge can jump to a different dash within a valid track."""
    if all("gap_slope" not in h for _, h in track):
        return (
            len(track) >= 3
            and track[-1][1]["box"][3] - track[0][1]["box"][3] >= 0.019 * height
        )
    if (
        sum(bool(h.get("curb_contrast") or h.get("curb_support")) for _, h in track)
        >= len(track) / 2
    ):
        return False
    if len(track) < 4:
        return False
    slopes = [h.get("gap_slope", 0) for _, h in track]
    if np.median(slopes) < 0.32:
        return False
    edges = [h["box"][3] for _, h in track]
    # On an oblique turn most of the measured displacement can be horizontal.
    # Require consistent outward movement of the junction, not a growing box.
    if min(slopes) > 0.7 and "direction" in track[0][1]:
        outward = 1 if track[0][1]["direction"] == "left" else -1
        positions = np.array(
            [(o["box"][0] + o["box"][2]) * 0.5 * outward for _, o in track]
        )
        if (
            (np.diff(positions) > 0).all()
            and positions[-1] - positions[0] > 0.045 * height
            and edges[-1] > edges[0]
        ):
            return True
    if edges[-1] - edges[0] >= 0.019 * height:
        return True
    # A clearly diverging pair can survive partial occlusion at the last dash.
    return sum(s >= 0.9 for s in slopes) >= 2 and any(
        edges[j] - edges[i] >= 0.03 * height
        for i in range(len(edges))
        for j in range(i + 1, len(edges))
    )


class TrackWindow:
    def __init__(self, detector):
        self.detector = detector
        self.frames = OrderedDict()
        self.band_cache = OrderedDict()
        self.heats = OrderedDict()

    def read(self, path, im=None):
        if path in self.frames:
            self.frames.move_to_end(path)
            return self.frames[path]
        if im is None:
            if path.is_symlink() or not path.is_file():
                return None
            try:
                with Image.open(path) as source:
                    im = source.convert("RGB")
            except (OSError, ValueError):
                return None
        gray = cv2.resize(
            np.asarray(im.convert("L")), (960, 540), interpolation=cv2.INTER_AREA
        )
        item = (self.detector.source_hits(im), gray, im.size)
        self.frames[path] = item
        if len(self.frames) > 40:
            self.frames.popitem(last=False)
        return item

    def match(self, image, path):
        p = Path(path or "")
        if (
            not p.is_absolute()
            or p.suffix.lower() not in {".jpg", ".jpeg", ".png"}
            or not re.fullmatch(r"\d{10}\.\d{3}", p.stem)
        ):
            return self.detector.single_frame(image)
        cur = self.read(p, image)
        stamp = int(p.stem.replace(".", ""))
        frames = {0: cur}
        for step in range(1, 23):
            for sign in (-1, 1):
                if sign < 0 and step > 6:
                    continue
                delta = step * sign
                if delta - sign not in frames:
                    continue
                for jitter in TIMESTAMP_OFFSETS_MS:
                    sec, ms = divmod(stamp + delta * 100 + jitter, 1000)
                    other = self.read(p.with_name(f"{sec}.{ms:03d}{p.suffix}"))
                    if other is not None:
                        if other[2] == image.size:
                            frames[delta] = other
                        break
        best = {}

        def heatmaps(i):
            from lane_topology import infer

            gray = frames[i][1]
            k = id(gray)
            if k not in self.heats:
                image = Image.fromarray(gray)
                remote = getattr(self.detector, "heatmaps", None)
                self.heats[k] = (gray, remote(image) if remote else infer(self.detector, image))
                if len(self.heats) > 40:
                    self.heats.popitem(last=False)
            return self.heats[k][1]

        # Multiple synchronised rows on nearby frames indicate repetitive paint.
        from road_markings import repeated_bands, transverse_joint

        def speed_strips(t):
            votes = 0
            for u in range(t - 6, t + 7):
                if u not in frames:
                    continue
                gray = frames[u][1]
                key = id(gray)
                if key not in self.band_cache:
                    self.band_cache[key] = (gray, repeated_bands(gray))
                    if len(self.band_cache) > 40:
                        self.band_cache.popitem(last=False)
                votes += int(self.band_cache[key][1])
                if votes >= 4:
                    return True
            return False

        for t in sorted(frames, key=abs):
            for hit in frames[t][0]:
                key = hit["direction"]
                if key in best:
                    continue
                votes = {
                    u: o
                    for u, frame in frames.items()
                    if 0 < abs(t - u) <= 3
                    for o in frame[0]
                    if self.detector.aligned(hit, o, image.size)
                }
                track = sorted([*votes.items(), (t, hit)])
                lateral = lateral_track(track, image.height)
                if (
                    len(votes) < 2
                    or not lateral
                    and not any(
                        (o["box"][3] - hit["box"][3]) * np.sign(u - t)
                        > 0.006 * image.height
                        for u, o in votes.items()
                    )
                ):
                    continue
                if t < (-6 if lateral else 0) or t > 19:
                    continue
                # Require a track that advances, with sustained divergence.
                if not lateral and not advancing_fork(track, image.height):
                    continue
                if getattr(self.detector, "topology", None) is not None:
                    if not corroborated(track, heatmaps, image.size, lateral):
                        continue
                # Reject intermittent geometry along a long parallel painted axis.
                nearby = [
                    o.get("gap_slope", 0)
                    for u, frame in frames.items()
                    if abs(t - u) <= 12
                    for o in frame[0]
                    if o["direction"] == key
                ]
                if len(nearby) >= 9 and np.median(nearby) < 0.32:
                    continue
                if speed_strips(t) or transverse_joint(
                    frames[t][1], hit["box"], image.size
                ):
                    continue
                if t == 0:
                    best[key] = dict(
                        hit,
                        score=round(min(0.98, hit["score"] + 0.025 * len(votes)), 4),
                        neighbor_support=len(votes),
                    )
                else:
                    candidate = project(frames, t, hit)
                    if (
                        candidate is None
                        and t >= 6
                        and len(votes) >= 3
                        and getattr(self.detector, "topology", None) is not None
                    ):
                        candidate = reanchor(frames, t, hit)
                        if candidate and not junction_support(
                            heatmaps(0), candidate, image.size
                        ):
                            candidate = None
                    if (
                        candidate is None
                        and t > 0
                        and getattr(self.detector, "topology", None) is not None
                        and not any(
                            h.get("curb_support") or h.get("curb_contrast")
                            for _, h in track
                        )
                    ):
                        from lane_topology import follow

                        candidate = follow(heatmaps, t, hit, image.size)
                    if candidate is not None:
                        best[key] = dict(candidate, neighbor_support=len(votes))
        return sorted(best.values(), key=lambda h: -h["score"])


def corroborated(track, heatmaps, size, lateral):
    """Do not back-project an isolated arrow, curb or repeated shoulder stripe."""
    slopes = [obj.get("gap_slope", 0) for _, obj in track]
    wide = sum(
        (obj["box"][2] - obj["box"][0]) >= 2.1 * (obj["box"][3] - obj["box"][1])
        for _, obj in track
    )
    # A strongly foreshortened exit has weak response on the vertical lane head.
    outward = 1 if track[0][1]["direction"] == "left" else -1
    x = np.asarray([(o["box"][0] + o["box"][2]) * 0.5 * outward for _, o in track])
    moving = np.all(np.diff(x) > 0) and np.ptp(x) > 0.045 * size[1]
    if (
        (lateral or moving or wide >= len(track) - 1)
        and wide >= 2
        and 0.65 < np.median(slopes) < 2.8
    ):
        return True
    if np.median(slopes) > 3.5:
        return False
    votes = 0
    for i, obj in track:
        if junction_support(heatmaps(i), obj, size):
            votes += 1
            if votes >= 2:
                return True
    return False


def junction_support(maps, hit, size):
    """Reject flow extrapolation unsupported by the target frame."""
    w, h = size
    x, y, r, b = hit["box"]
    heat = maps[int(hit["direction"] == "right")]
    section = heat[
        max(0, int(y / h * 72 - 29) - 2) : max(0, int(b / h * 72 - 29) + 3),
        max(0, int(x / w * 128) - 2) : int(r / w * 128) + 3,
    ]
    return bool(section.size and section.max() >= 0.6)


def reanchor(frames, t, hit):
    """Reacquire paint corners before weak features disappear at long range."""
    if hit.get("curb_support") or hit.get("curb_contrast"):
        return
    mid = t // 2
    shifted = {i - mid: frames[i] for i in range(mid, t + 1)}
    bridge = project(shifted, t - mid, hit)
    if not bridge:
        return
    result = project(frames, mid, bridge)
    if not result:
        return
    # A second, independent split must land on the same patch of paint.
    alt = mid + 2
    shifted = {i - alt: frames[i] for i in range(alt, t + 1)}
    bridge = project(shifted, t - alt, hit)
    other = project(frames, alt, bridge) if bridge else None
    if other is None:
        return
    l, u, r, b = result["box"]
    tolerance = np.array([r - l, b - u] * 2) * 0.22
    if np.any(abs(np.subtract(result["box"], other["box"])) > tolerance):
        return
    return dict(result, verification="flow-reanchor", offset_ms=t * 100)


def project(frames, t, hit):
    # Follow paint corners with a forward/backward consistency check.
    _, gray, (w, h) = frames[t]
    scale = np.array([960 / w, 540 / h])
    box = np.array(hit["box"]).reshape(2, 2) * scale
    (x, y), (r, b) = np.rint(box).astype(int)
    mask = np.zeros_like(gray)
    mask[y:b, x:r] = 255
    points = cv2.goodFeaturesToTrack(gray, 48, 0.015, 3, mask=mask, blockSize=3)
    if points is None or len(points) < 5:
        return
    original = points.copy()
    step = -1 if t > 0 else 1
    for i in range(t, 0, step):
        target = frames[i + step][1]
        opts = dict(winSize=(19, 19), maxLevel=2)
        moved, ok, err = cv2.calcOpticalFlowPyrLK(gray, target, points, None, **opts)
        back, ok2, _ = cv2.calcOpticalFlowPyrLK(target, gray, moved, None, **opts)
        keep = (
            ((ok * ok2).ravel() > 0)
            & (err.ravel() < 20)
            & (np.linalg.norm((back - points)[:, 0], axis=1) < 1.4)
        )
        if keep.sum() < 4:
            return
        points = moved[keep]
        original = original[keep]
        gray = target
    mat, good = cv2.estimateAffinePartial2D(original, points, ransacReprojThreshold=3)
    if mat is None or good.sum() < 4 or good.mean() < 0.55:
        return
    pts = points[good.ravel() > 0, 0]
    if np.ptp(pts[:, 0]) < 9 or np.ptp(pts[:, 1]) < 6:
        return
    zoom = np.linalg.norm(mat[0, :2])
    if not 0.34 < zoom < 1.5 or abs(mat[1, 0]) > 0.35:
        return
    if t >= 3 and zoom > 1.04:
        return
    mapped = box @ mat[:, :2].T + mat[:, 2]
    (l, u), (r, b) = np.maximum(0, np.minimum(mapped, [960, 540])).astype(int)
    if b - u < 12 or r - l < 16 or u < 195 or b > 518:
        return
    if (mapped[1, 1] - box[1, 1]) * np.sign(t) > 4:
        return
    # Require visible stripe fragments at the tracked location, not road texture alone.
    roi = gray[u:b, l:r]
    bright = (
        cv2.subtract(
            roi, cv2.morphologyEx(roi, cv2.MORPH_OPEN, np.ones((1, 25), np.uint8))
        )
        > 16
    )
    if (bright.sum(axis=1) > 1).mean() < 0.32:
        return
    if (
        np.mean(
            np.count_nonzero(np.diff(bright.astype(np.int8), axis=1) == 1, axis=1) >= 2
        )
        < 0.10
    ):
        return
    return dict(
        hit,
        verification="flow-roundtrip",
        offset_ms=t * 100,
        box=np.rint(np.array([[l, u], [r, b]]) / scale).astype(int).ravel().tolist(),
        score=round(hit["score"] * 0.88 ** (1 + abs(t) / 5), 4),
    )
