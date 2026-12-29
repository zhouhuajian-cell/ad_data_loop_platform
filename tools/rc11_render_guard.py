"""Read-only, per-object RO render warnings. No file access, detector calls or approvals."""
import math
import re

import cv2
import numpy as np


# Exact RO identities, consistent with tsr_p2_scene. Unlisted assets stay unknown.
_CROSSING = {"ro_road_sign_g01", "ro_road_sign_g02"}
_OTHER = {"ro_road_sign_" + code for code in ("f26", "g04", "g09", "g66", "g67", "g83")}
_OTHER.update({"warning_crossroad", "warning_roadwork", "warning_slippery",
               "warning_steep", "warning_steep_v2", "mandatory_go_straight"})


def _replacement(obj):
    names = []
    for field in ("class", "material"):
        raw = obj.get(field)
        if raw is None or (isinstance(raw, str) and not raw):
            continue
        if not isinstance(raw, str):
            return "unknown"
        name = raw.strip().lower()
        names.append(name[:-4] if name.endswith(".png") else name)
    if len(set(names)) != 1:
        return "conflict" if names else "unknown"
    name = names[0]
    if name in _CROSSING:
        return "crossing"
    if name in _OTHER or re.fullmatch(r"speed_limit_[1-9][0-9]{0,2}", name):
        return "other"
    return "unknown"


def _number(value):
    return type(value) is int or (type(value) is float and math.isfinite(value))


def _box(values, image):
    if not isinstance(values, (tuple, list)) or len(values) != 4 or not all(map(_number, values)):
        raise ValueError("invalid_box")
    x, y, r, b = values
    h, w = image.shape[:2]
    if not (0 <= x < r <= w and 0 <= y < b <= h):
        raise ValueError("invalid_box")
    return x, y, r, b


def _crop(image, box):
    x, y, r, b = box
    return image[math.floor(y):math.ceil(b), math.floor(x):math.ceil(r)]


def _matches(a, b):
    x, y, r, u = a
    l, t, w, h = b
    common = max(0, min(r, w) - max(x, l)) * max(0, min(u, h) - max(y, t))
    return common > 0 and common >= .5 * ((r - x) * (u - y) + (w - l) * (h - t) - common)


def _levels(gray, white, blue):
    light = gray[white]
    return dict(white=float(np.median(light)), blue=float(np.median(gray[blue])),
                highlights=float(np.mean(light >= 245)))


def _brightened(before, after):
    delta = after["white"] - before["white"]
    return (delta >= 24 and after["highlights"] - before["highlights"] >= .30
            and delta - (after["blue"] - before["blue"]) >= 30)


def _palette(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    h, s, v = cv2.split(cv2.cvtColor(image, cv2.COLOR_BGR2HSV))
    white = (s < 50) & (v > 155)
    blue = (h >= 90) & (h <= 140) & (s >= 60) & (v >= 30)
    return gray, white, blue


def _exposure(before, after):
    # Same coordinates in decoded images. Discard the rim and require substantial
    # color groups AND repeated evidence at individual like-for-like sites.
    h, w = before.shape[:2]
    y, x = int(.05 * h + .5), int(.05 * w + .5)
    core = np.s_[y:h-y, x:w-x]
    a, wa, ba = _palette(before[core])
    b, wb, bb = _palette(after[core])
    white, blue = wa & wb, ba & bb
    counts = [int(m.sum()) for m in (wa, wb, ba, bb, white, blue)]
    support = dict(white=counts[:2], blue=counts[2:4], paired_white=counts[4], paired_blue=counts[5])
    result = dict(comparable=False, warning=False, area=a.size, counts=support)
    if (min(counts[:2]) < max(30, .06 * a.size) or min(counts[2:4]) < max(30, .35 * a.size)
            or min(counts[4:]) < max(20, .01 * a.size)):
        return result
    colors = [_levels(a, wa, ba), _levels(b, wb, bb)]
    paired = [_levels(image, white, blue) for image in (a, b)]
    result.update(comparable=True, colors=colors, paired=paired,
                  warning=_brightened(*colors) and _brightened(*paired))
    return result


def _stencil():
    """Analytic crossing pictogram, with a light triangle, walker and stripes."""
    panel = np.full((48, 48), 60, np.uint8)
    cv2.fillConvexPoly(panel, np.array([[24, 3], [45, 43], [3, 43]], np.int32), 220)
    cv2.circle(panel, (24, 12), 2, 18, -1)
    cv2.line(panel, (24, 16), (24, 27), 20, 2)
    for side in (-1, 1):
        cv2.line(panel, (24, 16), (24 + 6 * side, 23), 20, 2)
        cv2.line(panel, (24, 26), (24 + 5 * side, 37), 20, 2)
    for x in (10, 17, 24, 31, 38):
        cv2.line(panel, (round(x * .8 + 4.8), 33), (x, 40), 30, 2)
    return cv2.GaussianBlur(panel, (5, 5), 1.)


_STENCIL = _stencil()
_Y, _X = np.indices(_STENCIL.shape)
_INNER = (_Y >= 12) & (_Y <= 40) & (np.abs(_X - 24) <= (_Y - 8) * .5)
_FIGURE = _STENCIL[_INNER]


def _crossing_pattern(source, shape):
    """Original pixels only. Require internal structure, not just the sign outline."""
    if shape not in ("square", "triangle") or min(source.shape[:2]) < 24:
        return None
    h, s, v = cv2.split(cv2.cvtColor(source, cv2.COLOR_BGR2HSV))
    if shape == "square":
        if np.mean((h >= 90) & (h <= 140) & (s >= 25) & (v >= 30)) < .25:
            return None
        sizes = (40, 44, 48, 52, 56)
    else:
        if np.mean(((h <= 12) | (h >= 168)) & (s >= 75) & (v >= 35)) < .10:
            return None
        sizes = (26, 30, 34, 38, 42, 46)
    gray = cv2.resize(cv2.cvtColor(source, cv2.COLOR_BGR2GRAY), (48, 48))
    padded = cv2.copyMakeBorder(gray, 6, 6, 6, 6, cv2.BORDER_REPLICATE)
    for size in sizes:
        stencil = cv2.resize(_STENCIL, (size, size))
        scores = cv2.matchTemplate(padded, stencil, cv2.TM_CCOEFF_NORMED)
        _, score, _, (x, y) = cv2.minMaxLoc(scores)
        if score < .35:
            continue
        panel = cv2.resize(padded[y:y+size, x:x+size], (48, 48))
        core = panel[_INNER]
        inner = float(cv2.matchTemplate(core, _FIGURE, cv2.TM_CCOEFF_NORMED)[0, 0])
        contrast = float(core[_FIGURE > 165].mean() - core[_FIGURE < 75].mean())
        if inner < .30 or contrast < 16:
            continue
        bottom = panel[33:39, 11:38].mean(axis=0)
        low, high = np.percentile(core, [20, 80])
        transitions = np.diff(bottom > (low + high) / 2)
        # Require real dark bars on both sides of the walker. Weak variations
        # around a single vertical mark can otherwise mimic a striped base.
        sides = max(bottom[:10].min(), bottom[-10:].min())
        if transitions.sum() >= 6 and sides <= low + .20 * (high - low):
            return dict(size=size, correlation=score, inner=inner, contrast=contrast,
                        transitions=int(transitions.sum()))
    return None


def _source_cues(obj, image, reference, confirmation):
    cues = []
    for key in ("orig_class", "source_class", "detected_as"):
        name = obj.get(key)
        if isinstance(name, str) and name.lower() in {"crosswalk", "crossing", *_CROSSING}:
            score = obj.get("orig_conf")
            if score is None or (_number(score) and .35 <= score <= 1):
                cues.append(key)
    if confirmation is not None:
        if not isinstance(confirmation, dict):
            raise ValueError("invalid_source_confirmation")
        score, iou = confirmation.get("conf"), confirmation.get("iou")
        category = confirmation.get("category")
        if (type(category) is not int or category not in range(7)
                or not _number(score) or not 0 <= score <= 1
                or not _number(iou) or not 0 <= iou <= 1):
            raise ValueError("invalid_source_confirmation")
        matched = _matches(_box(confirmation.get("box"), image), reference)
        if category == 6 and score >= .35 and iou >= .50 and matched:
            cues.append("source_confirmation")
    return cues


def assess_render(original, delivered, obj, *, measured_source=None, source_confirmation=None):
    """Advise on one target using its original BGR frame and final decoded JPEG.

    The caller must supply the correct original/asset pair and RO metadata.
    Neither input nor earlier QC decisions are modified. A 'no_signal' result
    confers no approval. Preserve the original on 'hold' or a processing error.
    """
    result = dict(advice="hold", reasons=[], semantic_verified=False, source_cues=[],
                  replacement="unknown", pattern=None, exposure=None)
    try:
        if (not isinstance(obj, dict) or not all(isinstance(im, np.ndarray)
                and im.ndim == 3 and im.shape[2] == 3 and im.dtype == np.uint8
                for im in (original, delivered)) or original.shape != delivered.shape):
            raise ValueError("invalid_input")
        src = _box(obj.get("source_bbox"), original)
        dst = _box(obj.get("bbox"), original)
        reference = src if measured_source is None else _box(measured_source, original)
        if not _matches(src, reference) or not _matches(reference, dst):
            raise ValueError("misaligned_boxes")
        shape = obj.get("scene_shape") or obj.get("shape")
        if not isinstance(shape, str) or not shape:
            raise ValueError("invalid_shape")
        try:
            cues = _source_cues(obj, original, reference, source_confirmation)
        except ValueError:
            # Preserve independent image warnings even when the optional proof is corrupt.
            result["reasons"].append("invalid_source_confirmation")
            cues = _source_cues(obj, original, reference, None)
        target = _replacement(obj)
        pattern = _crossing_pattern(_crop(original, src), shape)
        if pattern is not None:
            cues.append("source_pattern")
        result.update(replacement=target, source_cues=cues, pattern=pattern)
        if cues and target != "crossing":
            result["reasons"].append("crossing_loss_risk" if target == "other"
                                     else "crossing_replacement_unknown")
        if shape == "square":
            exposure = _exposure(_crop(original, dst), _crop(delivered, dst))
            result["exposure"] = exposure
            if exposure["warning"]:
                result["reasons"].append("blue_white_overexposure")
    except ValueError as exc:
        result["reasons"].append(str(exc))
    if not result["reasons"]:
        result["advice"] = "no_signal"
    return result
