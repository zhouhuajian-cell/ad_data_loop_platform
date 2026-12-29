"""Additional visual risk flags only. Acceptance conveys no semantic judgement."""
import cv2
import numpy as np


def _image(a, channels):
    return (isinstance(a, np.ndarray) and a.dtype == np.uint8 and
            a.ndim == 3 and a.shape[2] == channels and min(a.shape[:2]) > 0)


def _box(b, frame):
    if not isinstance(b, (tuple, list, np.ndarray)) or np.shape(b) != (4,):
        return False
    if not all(isinstance(i, (int, np.integer)) for i in b):
        return False
    x, y, r, d = b
    return 0 <= x < r <= frame.shape[1] and 0 <= y < d <= frame.shape[0]


def _gray(a):
    return cv2.cvtColor(a, cv2.COLOR_BGR2GRAY).astype(np.float32)


def _edges(a):
    a = cv2.GaussianBlur(a, (5, 5), 1)
    return cv2.magnitude(cv2.Sobel(a, -1, 1, 0), cv2.Sobel(a, -1, 0, 1)) / 8


def _align(ref, target, mask):
    # Fit only modest viewpoint changes. Keep the original if ECC diverges.
    best = (float('-inf'), ref, mask)
    identity = np.eye(2, 3, dtype=np.float32)
    for matrix in (identity, identity.copy()):
        if matrix is not identity:
            try:
                _, matrix = cv2.findTransformECC(
                    ref, target, matrix, cv2.MOTION_AFFINE,
                    (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 30, .001))
            except cv2.error:
                break
            if (not np.isfinite(matrix).all() or
                    np.linalg.norm(matrix[:, :2] - identity[:, :2]) > .42 or
                    np.linalg.norm(matrix @ [40, 40, 1] - 40) > 10):
                break
        area = cv2.warpAffine(mask, matrix, (80, 80)) > 0
        warped = cv2.warpAffine(ref, matrix, (80, 80))
        a, b = warped[area], target[area]
        score = float(np.mean((a-a.mean())*(b-b.mean())) / max(1., a.std()*b.std()))
        if score > best[0]:
            best = score, warped, area
    return best


def inspect_edit(original, delivered, obj, asset):
    """Compare decoded uint8 BGR frames against BGRA artwork, using xyxy boxes."""
    reasons, metrics = [], {}

    def result(*extra):
        flags = reasons + list(extra)
        return dict(accepted=not flags, reasons=flags, metrics=metrics)

    if not (_image(original, 3) and _image(delivered, 3) and
            original.shape == delivered.shape and _image(asset, 4) and
            isinstance(obj, dict) and obj.get("shape") in ("square", "circle", "triangle")
            and all(_box(obj.get(k), original) for k in ("bbox", "source_bbox"))):
        return result("invalid_input")
    left, top, w, h = cv2.boundingRect((asset[:, :, 3] >= 128).astype(np.uint8))
    if min(w, h) < 4:
        return result("insufficient_asset")
    x, y, r, d = map(int, obj["bbox"])
    side = min(r-x, d-y)
    if side < 12:
        return result("insufficient_resolution")
    art = asset[top:top+h, left:left+w]
    size = (80, 80)
    alpha = cv2.resize(art[:, :, 3], size)
    distance = cv2.distanceTransform(np.pad((alpha >= 128).astype(np.uint8), 1),
                                     cv2.DIST_L2, 5)[1:-1, 1:-1]
    core = distance > 6
    if core.sum() < 400:
        return result("insufficient_asset")
    before, after = [cv2.resize(f[y:d, x:r], size, interpolation=cv2.INTER_AREA)
                     for f in (original, delivered)]
    delta = cv2.absdiff(cv2.blur(before, (5, 5)), cv2.blur(after, (5, 5))).mean(2)
    metrics["change_p95"] = float(np.percentile(delta[core], 95))
    if metrics["change_p95"] < 6 and delta[core].mean() < 3:
        reasons.append("almost_unchanged")
    aspect = (r-x)*h / ((d-y)*w)
    metrics["aspect_ratio_relative"] = aspect
    if not .48 <= aspect <= 2.08:
        reasons.append("severe_deformation")

    # Require new bright pixels exceeding the corresponding artwork as well.
    ref = _gray(cv2.resize(art[:, :, :3], size, interpolation=cv2.INTER_AREA))
    target = _gray(after)
    rim = (distance > 0) & (distance <= 4)
    bright = (target > 232) & (target-ref > 65) & (target-_gray(before) > 65)
    metrics["bright_rim"] = float(bright[rim].mean())
    # Include added fringes just outside the reported box. Existing bright
    # background and unchanged adjacent signs contribute no evidence.
    pad = max(2, round(side*.04))
    roi = np.s_[max(0, y-pad):d+pad, max(0, x-pad):r+pad]
    outer = _gray(delivered[roi])
    fringe = (outer > 232) & (outer-_gray(original[roi]) > 75)
    i, j = min(y, pad), min(x, pad)
    fringe[i:i+d-y, j:j+r-x] = False
    metrics["outer_bright_fraction"] = float(fringe.sum() / (2*pad*(r-x+d-y)))
    if (metrics["outer_bright_fraction"] > .55 or
            (metrics["bright_rim"] > .38 and bright[core].mean() < .12)):
        reasons.append("bright_halo")

    score, aligned, area = _align(ref, target, core.astype(np.uint8))
    expected, observed = _edges(aligned), _edges(target)
    strong = area & (expected > 16)
    metrics.update(correlation=score, strong_pixels=int(strong.sum()))
    if strong.sum() >= 100 and side >= 24:
        nearby = cv2.dilate(observed, np.ones((9, 9), np.uint8))
        missing = strong & (nearby < expected * .22)
        loss = float(missing.sum()/strong.sum())
        metrics["missing_edges"] = loss
        if loss > .74:
            reasons.append("texture_loss")
        if score < .18 and aligned[area].std() > 24 and target[area].std() > 12:
            reasons.append("structure_mismatch")
        # Local gaps in a detailed band with preserved features elsewhere.
        if side >= 40 and loss < .65 and score > .35:
            for axis in (0, 1):
                counts, gaps = [np.convolve(m.sum(axis), np.ones(12), "valid")
                                for m in (strong, missing)]
                if np.any((counts >= 70) & (gaps > .78*counts)):
                    reasons.append("broken_band")
                    break
    return result()
