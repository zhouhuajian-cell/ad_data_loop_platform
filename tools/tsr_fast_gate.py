"""Cheap evidence for TSR pool selection. Render QC stays authoritative."""
import json
import re
from collections import Counter
from pathlib import Path

import cv2
from batch_replace import list_signs, std_shape
from batch_walk import color_consistent
from tsr_semantics import valid_box
from tsr_shape_guard import asset_geometry, source_triangle_orientation

FAMILIES = {
    "speed_limit": ("circle",),
    "mandatory": ("circle", "square"),
    "prohibition": ("circle", "square"),
    "warning": ("triangle", "square"),
    "crosswalk": ("square", "triangle"),
    "guide": ("square",),
}


def inventory(country, root=None):
    if not re.fullmatch("[A-Z]{2}", country):
        raise ValueError("请选择具体的目标素材国家")
    if root is None:
        config = Path(__file__).resolve().parents[1] / "dashboard/config.json"
        root = json.loads(config.read_text(encoding="utf8"))["tsr_library"]
    counts = Counter()
    for path in list_signs(root, country).values():
        shape, direction = asset_geometry(path)
        if shape in ("circle", "square") or (shape == "triangle" and direction):
            counts[shape, direction] += 1
    if not counts:
        raise ValueError("%s 无可用的单牌素材，请重新选择目标国家" % country)
    return counts


def night_detail(gray):
    """Check local detail on a contrast-enhanced copy only. Reject one-axis streaks."""
    enhanced = cv2.createCLAHE(clipLimit=1.8, tileGridSize=(2, 2)).apply(gray)
    edges = cv2.Canny(enhanced, 60, 140)
    return bool((edges.any(axis=0)).mean() >= .5 and (edges.any(axis=1)).mean() >= .5
                and .06 <= cv2.countNonZero(edges) / edges.size <= .45)


def evidence(item, result, names):
    image = item["_bgr"]
    boxes = []
    for x, y, r, b, score, cls in result.boxes.data.cpu().tolist():
        label = names[int(cls)]
        if label not in FAMILIES:
            continue
        box = [v * s for v, s in zip((x, y, r, b), (item["_sx"], item["_sy"]) * 2)]
        roi = image[max(0, int(y)):int(b), max(0, int(x)):int(r)]
        if min(roi.shape[:2]) < 5:
            continue
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        sharp = float(cv2.Laplacian(gray, cv2.CV_32F).var())
        shape = std_shape(image, (x, y, r, b))
        direction = None
        if "triangle" in FAMILIES[label] and shape in ("triangle", "unknown"):
            direction = source_triangle_orientation(image, (x, y, r, b))
        color_ok = label not in ("speed_limit", "crosswalk") or color_consistent(
            roi, roi, label, min_red=.04, min_blue=.06)[0]
        detail = item["time_tag"] == "夜晚" and night_detail(gray)
        boxes.append(dict(night_detail=detail, engine="tsr_sign", label=label, confidence=score, box=box,
                          sharpness=sharp, observed=shape, direction=direction,
                          contrast=float(gray.std()), color_ok=bool(color_ok)))
    return boxes


def select(item, boxes, assets, preset, min_side, reasons):
    night = item["time_tag"] == "夜晚"
    floor = preset["night_conf" if night else "min_conf"]
    w, h = item["width"], item["height"]
    for det in boxes:
        label = det["label"]
        x, y, r, b = det["box"]
        if det["confidence"] < max(floor, .40 if label == "speed_limit" else 0):
            reasons["confidence"] += 1
            continue
        if (not valid_box(det["box"], (h, w), min_side)
                or min(x, y, w-r, h-b) < max(3, .04 * min(r-x, b-y))):
            reasons["geometry"] += 1
            continue
        if not det["color_ok"] or det["sharpness"] < preset["min_sharp"] * (.65 if night else 1):
            reasons["appearance"] += 1
            continue
        standard = True
        shape = det["observed"]
        if shape == "unknown":
            ratio = (r-x)/(b-y)
            standard = .70 <= ratio <= 1.43 and det["contrast"] >= (10 if night else 15)
            recovered = (night and det["night_detail"] and det["contrast"] >= 8
                         and det["confidence"] >= max(.50, floor) and .60 <= ratio <= 1.65)
            if not (standard or recovered):
                reasons["uncertain"] += 1
                continue
            shapes = FAMILIES[label]
        else:
            shapes = (shape,)
        matches = {s: assets[s, det["direction"] if s == "triangle" else None]
                   for s in shapes if s in FAMILIES[label]}
        matches = {s: n for s, n in matches.items() if n}
        if not matches:
            reasons["asset"] += 1
            continue
        yield dict(det, asset_candidates=matches, shape_review=shape == "unknown",
                   night_recovered=shape == "unknown" and not standard)
