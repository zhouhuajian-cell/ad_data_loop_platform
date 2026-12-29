"""Offline square-sign evidence on the delivered BGR frame."""

import math
from numbers import Real

import cv2


def _evidence(class_id, confidence, overlap):
    if any(isinstance(v, bool) or not isinstance(v, Real) for v in (class_id, confidence, overlap)):
        raise ValueError("expected numeric detector evidence")
    cid, score, overlap = map(float, (class_id, confidence, overlap))
    if not (cid.is_integer() and cid >= 0 and 0 <= score <= 1 and 0 <= overlap <= 1):
        raise ValueError("invalid detector evidence")
    return dict(class_id=int(cid), confidence=score, iou=overlap)


def _wide(image, bbox, model):
    # Same crop and inverse mapping as ro_square_qc.probe, production threshold only.
    x, y, r, b = map(float, bbox)
    height, width, channels = image.shape
    if channels != 3 or not (0 <= x < r <= width and 0 <= y < b <= height):
        raise ValueError("invalid frame or render box")
    pad = int(max(r - x, b - y) * 1.5)
    left, top = max(0, math.floor(x) - pad), max(0, math.floor(y) - pad)
    crop = image[top:math.ceil(b) + pad, left:math.ceil(r) + pad]
    h, w = crop.shape[:2]
    scale = max(1., 320 / max(h, w))
    rw, rh = max(1, round(w * scale)), max(1, round(h * scale))
    crop = cv2.resize(crop, (rw, rh), interpolation=cv2.INTER_CUBIC)
    sx, sy = rw / w, rh / h
    predict = getattr(model, "predict", model)
    result = predict(crop, conf=0.35, verbose=False)[0]
    best = None
    for det in result.boxes:
        a, c, d, e = map(float, det.xyxy[0].tolist())
        if not (all(map(math.isfinite, (a, c, d, e))) and a < d and c < e):
            raise ValueError("invalid detection")
        a, d = a / sx + left, d / sx + left
        c, e = c / sy + top, e / sy + top
        inter = max(0., min(r, d) - max(x, a)) * max(0., min(b, e) - max(y, c))
        union = (r - x) * (b - y) + (d - a) * (e - c) - inter
        hit = _evidence(det.cls.item(), det.conf.item(), inter / union)
        if hit["confidence"] >= 0.35 and hit["iou"] >= 0.5:
            if best is None or hit["confidence"] > best["confidence"]:
                best = hit
    return best


def evaluate(image, obj, record, model, defects):
    """Return detached evidence. The caller owns attachment to obj.square_qc."""
    out = dict(location="blocked", semantic="unverified", decision="blocked",
               defects=[], class_id=None, iou=None, confidence=None)
    if not isinstance(defects, list) or not all(isinstance(d, str) for d in defects):
        return out
    out["defects"] = list(defects)
    if not isinstance(obj, dict) or not isinstance(record, dict):
        return out
    pixel = record.get("pixel_check")
    if not isinstance(pixel, dict) or pixel.get("passed") is not True:
        return out
    rc = obj.get("rc10m_check")
    matched = isinstance(rc, dict) and rc.get("matched") is True
    square = obj.get("scene_shape") == "square"
    if record.get("status") == "passed":
        check = record.get("full_frame_check") or record.get("model_check")
        if not isinstance(check, dict):
            return out
        try:
            hit = _evidence(check["class_id"], check["confidence"], check["iou"])
        except (KeyError, TypeError, ValueError, OverflowError):
            return out
        if hit["confidence"] < 0.35 or hit["iou"] < 0.5:
            return out
        out.update(location="original", **hit)
    elif (square and record.get("status") == "unchecked"
          and record.get("reason") == "no_matching_detection"):
        out["location"] = "unavailable"
        if model is not None:
            try:
                hit = _wide(image, obj["bbox"], model)
            except Exception:
                # RPC, resize and malformed outputs are not negative detections.
                pass
            else:
                if hit is None:
                    out["location"] = "missing"
                else:
                    out.update(location="wide", **hit)
    else:
        return out

    if square and out["class_id"] == 2:
        out["semantic"] = "conflict"
    if defects:
        out["decision"] = "review_defect"
    elif matched and out["location"] == "original":
        out["decision"] = "original_pass"
    elif matched and out["location"] == "wide":
        out["decision"] = "review_located"
    else:
        out["decision"] = "review_missing"
    return out
