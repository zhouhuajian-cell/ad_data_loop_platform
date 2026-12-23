"""Physical checks for portable warning triangles and speed humps. No per-project rules."""

import re
from pathlib import Path
import numpy as np
from frame_road_objects import TRI, BUMP

VERSION = "road-evidence-3"
PROMPTS = [
    "a raised yellow diagonally striped speed hump across the lane",
    "a bolted black and yellow rubber speed bump at an entrance",
    "a speed table marked with triangular white ramp teeth and a raised crosswalk",
    "a worn speed hump with faded yellow paint on the pavement",
    "a yellow crisscross box junction painted flat on the road",
    "a flat road covered by dark shadows of trees and a bridge",
    "painted diagonal lines in a traffic island beside the lane",
    "a normal flat zebra crossing with white stripes",
    "a joint or crack in a concrete highway",
    "a flat road with a yellow center line",
    "a row of lane divider reflectors and red traffic posts",
    "a vehicle in traffic on an ordinary street",
    "a road sign warning about bumps next to a flat road",
    "alternating black and yellow curb stones",
]


def contrasts(m, images):
    import torch
    from perception_schedule import encode, batches

    if not hasattr(m, "structure_bank"):
        text = m.proc(text=PROMPTS, padding="max_length", return_tensors="pt")
        with torch.inference_mode():
            m.structure_bank = torch.nn.functional.normalize(
                m.model.get_text_features(**{k: v.to(m.device) for k, v in text.items()}).float(), dim=-1
            )
    crops = []
    for im in images:
        w, h = im.size
        for a, b, c, d in ((0.04, 0.45, 0.96, 0.87), (0.18, 0.55, 0.82, 0.84)):
            crops.append(im.crop((int(w * a), int(h * b), int(w * c), int(h * d))))
    return np.concatenate(
        [(encode(m, part) @ m.structure_bank.T).cpu().numpy() for part in batches(crops)]
    ).reshape(len(images), 2, -1)


def neighbors(path, im, extended=False):
    # Virtual frame names are not files. Keep the source and version fixed.
    from perception_objects import read_image
    import source_frames

    if source_frames.is_reference(path):
        src, tail = str(path).rsplit(source_frames.MARK, 1)
        fields = tail.split("/", 2)
        if len(fields) != 3 or not fields[1].isdigit() or fields[0] == "image":
            return
        stamp, index, _ = fields
        reader = source_frames.reader()
        key = reader.source_id(src)
        for delta in (-1, 1):
            n = int(index) + delta
            if n < 0:
                continue
            ref = reader.video_ref(src, stamp, n, f"{key}_{n:010d}.jpg")
            try:
                from bump_stream import adjacent
                other = adjacent(path, ref, read_image)
            except (OSError, ValueError, RuntimeError):
                continue
            if other.size == im.size:
                yield delta, other
        return

    p = Path(path)
    match = re.fullmatch(r"(.+[_-])(\d{4,9})", p.stem)
    if not match or not p.is_absolute() or p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
        return
    prefix, num = match.groups()
    found = set()
    for n in (1, 5, 10):
        for sign in (-1, 1):
            if not extended and sign in found:
                continue
            idx = int(num) + sign * n
            if idx < 0:
                continue
            q = p.with_name(prefix + str(idx).zfill(len(num)) + p.suffix)
            if q.is_symlink() or not q.is_file():
                continue
            try:
                _, other, _ = read_image(str(q))
            except (OSError, ValueError, RuntimeError):
                continue
            if other.size == im.size:
                found.add(sign)
                yield sign * n, other


def attached(box, vehicles):
    x, y, u, v = box
    return any(
        a <= (x + u) / 2 <= c and b <= (y + v) / 2 <= d and v < d - 0.04 * (d - b)
        for a, b, c, d in vehicles
    )


def triangle(im, box):
    from perception_schedule import hollow

    x, y, u, v = box
    if not (
        0.65 < (u - x) / max(1, v - y) < 1.55
        and v > 0.5 * im.height
        and min(u - x, v - y) >= 12
        and hollow(im, box)
    ):
        return False
    rgb = np.asarray(im.crop(box).resize((30, 30)), dtype=np.int16)
    red = rgb[:, :, 0] - rgb[:, :, 1:].max(2)
    mask = red > max(10, np.percentile(red, 90) * 0.45)
    # Top vertex, two sloping sides, reflective base and open interior.
    return (
        mask[:10, 9:21].mean() > 0.10
        and mask[20:, :].mean() > 0.18
        and min(mask[10:21, :12].mean(), mask[10:21, 18:].mean()) > 0.12
        and mask[12:18, 13:17].mean() < 0.45
    )


def triangle_track(im, box, adjacent):
    from perception_schedule import triangle_regions

    x, y, u, v = box
    for delta, other in adjacent:
        for candidate in triangle_regions(other):
            a, b, c, d = candidate
            scale = (c - a) / (u - x)
            if (
                0.35 < scale < 2.8
                and abs(a + c - x - u) < 0.38 * im.width
                and abs(d - v) < 0.22 * im.height
                and red_match(im, box, other, candidate)
            ):
                return delta
    return None


def blocks(im):
    import cv2

    w, h = im.size
    rgb = np.asarray(im.crop((0, int(0.53 * h), w, int(0.86 * h))).resize((640, 150)))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    shadow = cv2.blur(gray, (1, 35)).astype(float) - gray
    mask = ((shadow > 30) & (gray < 115)).astype(np.uint8)
    parts = []
    for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, a, b = cv2.boundingRect(c)
        if 6 <= a <= 65 and 3 <= b <= 22 and 1.1 < a / b < 6 and cv2.contourArea(c) > 0.35 * a * b:
            parts.append((x + a * 0.5, y + b * 0.5, a, b))
    if len(parts) > 150:
        return False
    for x, y, a, b in parts:
        for u, v, d, e in parts:
            if not (1.3 * a < u - x < 3.2 * a and abs(v - y) < 0.6 * (u - x) and 0.5 * a < d < 2 * a):
                continue
            aligned = sum(
                1
                for k, l, m, n in parts
                if u < k < x + 6 * (u - x)
                and 0.45 * a < m < 2 * a
                and abs(l - y - (k - x) * (v - y) / (u - x)) < max(4, b)
                and abs(round((k - x) / (u - x)) - (k - x) / (u - x)) < 0.28
            )
            if aligned >= 2:
                return True
    return False


def modular(im):
    # Detect repeated raised dark elements at two sampling resolutions.
    return blocks(im) or blocks(im.resize((640, 360)))


def consistent_motion(im, other):
    """Track contrast edges on the road with forward/backward error rejection."""
    import cv2

    def view(image):
        return cv2.cvtColor(np.asarray(image.resize((640, 360))), cv2.COLOR_RGB2GRAY)

    left, right = view(im), view(other)
    gate = np.zeros_like(left)
    gate[190:308, 25:615] = 255
    pts = cv2.goodFeaturesToTrack(left, 150, 0.01, 6, mask=gate)
    if pts is None:
        return False
    opt = dict(winSize=(23, 23), maxLevel=3)
    dest, ok, err = cv2.calcOpticalFlowPyrLK(left, right, pts, None, **opt)
    back, ok2, _ = cv2.calcOpticalFlowPyrLK(right, left, dest, None, **opt)
    valid = (
        (ok & ok2).ravel().astype(bool)
        & (err.ravel() < 18)
        & (np.linalg.norm(back - pts, axis=2).ravel() < 1.5)
    )
    src = pts[valid, 0]
    dst = dest[valid, 0]
    if len(src) < 6:
        return False
    _, support = cv2.findHomography(src, dst, cv2.RANSAC, 3.0)
    if support is None:
        return False
    kept = src[support.ravel() > 0]
    return len(kept) >= 6 and np.ptp(kept[:, 0]) > 100


def red_match(im, box, other, candidate):
    def pattern(frame, b):
        rgb = np.asarray(frame.crop(b).resize((22, 22)), dtype=float)
        x = rgb[:, :, 0] - rgb[:, :, 1:].max(2)
        x -= x.mean()
        return x / max(np.linalg.norm(x), 1e-6)

    return float((pattern(im, box) * pattern(other, candidate)).sum()) > 0.55


def hump_sign(im):
    """Black low mound on a yellow roadside panel. Never sufficient on its own."""
    if hasattr(im, "_bump_sign"):
        return im._bump_sign
    import cv2

    rgb = np.asarray(im.resize((960, 540)))[60:307]
    r, g, b = cv2.split(rgb.astype(np.int16))
    yellow = (r - b > 45) & (g - b > 16) & (r >= g - 4) & (r > 90) & (g * 2 > r)
    dark = ((r < 100) & (g < 95) & (b < 95)).astype(np.uint8)
    for c in cv2.findContours(dark, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv2.boundingRect(c)
        if (
            w < 9
            or w > 115
            or h < 3
            or not 2 < w / h < 6
            or 325 < x < 635
            or y < h
            or y + 2 * h >= len(dark)
        ):
            continue
        if min(yellow[y - h : y, x : x + w].mean(), yellow[y + h : y + 2 * h, x : x + w].mean()) < 0.52:
            continue
        mask = cv2.resize(
            dark[y : y + h, x : x + w].astype("float32"), (12, 6), interpolation=cv2.INTER_AREA
        )
        if (
            mask[-2:].mean() > 0.54
            and mask[:2, 4:8].mean() > 0.48
            and mask[:2, :3].mean() + mask[:2, -3:].mean() < 0.62
        ):
            return True
    return False


def _ramp(im):
    prior = getattr(im, "_bump_proposal", None)
    if prior is not None:
        return prior[1]
    from perception_schedule import raised_crossing
    return raised_crossing(im)


def _transverse(im):
    prior = getattr(im, "_bump_proposal", None)
    if prior is not None:
        return prior[0]
    from frame_road_objects import transverse
    return transverse(im)


def structure(im):
    """Locate a transverse band of substantial paint. Thin box-junction lines are not enough."""
    import cv2
    from perception_schedule import striped_hump

    w, h = im.size
    rgb = np.asarray(
        im.crop((int(0.08 * w), int(0.50 * h), int(0.92 * w), int(0.87 * h))).resize((480, 160))
    )
    r, g, b = cv2.split(rgb.astype(np.int16))
    yellow = (r - b > 22) & (g - b > 13) & (r >= g - 2) & (r > 75) & (g * 4 > r * 3)
    spread = cv2.blur(yellow.astype("float32"), (7, 7))
    cover = (spread > 0.5).reshape(160, 12, 40).sum(2)
    area = yellow.sum(1)
    y = int(area.argmax())
    length = int((cover >= 5).sum(1).max())
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    diff = cv2.blur(gray, (1, 25)).astype(float) - gray
    pair = yellow & (cv2.dilate((diff > 25).astype("uint8"), np.ones((5, 35), np.uint8)) > 0)
    # Local contrast along a raised rubber strip, even at a side entrance.
    edge = pair.sum(1).max() >= 45 and (diff > 25).sum(1).max() >= 40
    return dict(
        wide=length >= 7, diagonal=striped_hump(im), ramp=_ramp(im), edge=bool(edge), level=y
    )


def viable(s):
    # Every decision below (including signed bands) needs one of these.
    return s["ramp"] or s["wide"] or s["edge"]


def kind(s, values):
    gaps = values[:, :4] - values[:, 4:].max(1, keepdims=True)
    stripe, rubber, ramp, worn = gaps.T
    if s["ramp"] and ramp.min() > 0.01:
        return "ramp"
    if s["wide"] and (stripe.mean() > 0.006 or (s["diagonal"] and stripe.max() > 0.01)):
        return "band"
    if s["edge"] and rubber.max() > 0.015 and rubber.mean() > 0:
        return "rubber"
    if s["edge"] and max(worn.min(), stripe.min()) > 0.01:
        return "worn"
    return None


def verify(m, images, metadata, rows):
    from perception_engine import detector
    from perception_pipeline import OBJECT_MODEL

    if not len(images) == len(rows) == len(metadata):
        raise ValueError("road evidence alignment")
    labels = set(m.cfg["labels"])
    bumps = []
    for i, (im, info, row) in enumerate(zip(images, metadata, rows)):
        tri = [h for h in row if h["label"] == TRI and triangle(im, h["box"])]
        # Keep rejected local proposals out of the generic fallback too.
        local = [h for h in row if h["label"] == BUMP and h.get("scale") == "local-rubber"]
        bump = next((h for h in row if h["label"] == BUMP), None)
        row[:] = [h for h in row if h["label"] not in (BUMP, TRI)]
        for candidate in local:
            from bump_context import verify_local
            alternate = candidate.pop("_alternate", None)
            checked = verify_local(m, im, candidate, lambda: neighbors(info["path"], im))
            if not checked and alternate:
                checked = verify_local(m, im, alternate, lambda: neighbors(info["path"], im))
            if checked:
                row.append(checked)
        if tri:
            if not hasattr(m, "vehicle_check"):
                m.vehicle_check = detector(OBJECT_MODEL)
            result = m.vehicle_check.predict(
                im, imgsz=960, conf=0.2, classes=[2, 3, 5, 7], verbose=False
            )[0]
            vehicles = result.boxes.xyxy.cpu().tolist()
            for hit in tri:
                box = hit["box"]
                if attached(box, vehicles):
                    continue
                delta = triangle_track(im, box, neighbors(info["path"], im))
                if delta is not None:
                    row.append(dict(hit, structure="hollow-detached", neighbor_delta=delta))
        if not local and BUMP in labels and (bump or _transverse(im) >= 7 or _ramp(im)):
            s = getattr(im, "_bump_structure", None)
            if s is None or viable(s):
                bumps.append((i, bump, s or structure(im)))
    if not bumps:
        return
    scores = contrasts(m, [images[i] for i, _, _ in bumps])
    for (i, hit, s), values in zip(bumps, scores):
        decision = kind(s, values)
        if hit and s["edge"] and not s["wide"] and modular(images[i]):
            decision = "rubber"
        if not decision and hit and s["wide"] and s["diagonal"]:
            decision = "band"
        # An independent roadside symbol must be corroborated on the pavement.
        signed = s["edge"] and _transverse(images[i]) >= 7 and hump_sign(images[i])
        if not decision and signed:
            decision = "signed-band"
        if not decision:
            continue
        for delta, other in neighbors(metadata[i]["path"], images[i], extended=decision == "rubber"):
            t = structure(other)

            dy = (t["level"] - s["level"]) * (1 if delta > 0 else -1)
            corroborated = (
                signed
                and 1 <= dy <= 70
                and _transverse(other) >= 7
                and (t["wide"] or (t["edge"] and hump_sign(other)))
            )
            if decision == "signed-band" and not corroborated:
                continue
            if corroborated:
                decision = "signed-band"
            elif decision == "rubber":
                if not (
                    (t["edge"] and consistent_motion(images[i], other))
                    or (modular(other) and modular(images[i]))
                ):
                    continue
            elif decision == "ramp":
                if not t["ramp"]:
                    continue
            else:
                if not (
                    t["wide"]
                    or t["diagonal"]
                    or (s["wide"] and t["edge"] and consistent_motion(images[i], other))
                ):
                    continue
                if not (
                    s["diagonal"] or t["diagonal"] or (s["wide"] and abs(s["level"] - t["level"]) < 85)
                ):
                    continue
            if hit is None:
                w, h = images[i].size
                positive = values[:, :4].max(1)
                margin = positive - values[:, 4:].max(1)
                if positive.min() < 0.14 or margin.min() <= 0 or margin.mean() < 0.01:
                    if not corroborated:
                        continue
                    # Require independent context in a second frame and a local
                    # raised-band preference over flat markings in both frames.
                    ctx = contrasts(m, [other])[0]
                    votes = np.stack([values, ctx])
                    scores2 = votes[:, :, :4].max(2)
                    gaps = scores2 - votes[:, :, 4:].max(2)
                    if scores2.max(1).min() < 0.14 or gaps.max(1).min() < 0.01 or gaps.mean() <= 0:
                        continue
                hit = dict(
                    label=BUMP,
                    score=float(positive.max()),
                    verification_margin=float(margin.min()),
                    box=(w // 12, h // 2, 11 * w // 12, int(0.87 * h)),
                    region=True,
                    expanded=True,
                    priority=False,
                    scale="road-context",
                )
            rows[i].append(dict(hit, structure=decision, neighbor_delta=delta))
            break
