"""Independent BGR sign outline proposals. Coordinates use pixel centres and half-open boxes."""
import cv2
import numpy as np


def _length(a):
    return np.linalg.norm(a, axis=-1)


def _polygon(p):
    if cv2.contourArea(p, oriented=True) < 0:
        p = p[::-1]
    start = p[:, 1].argmin() if len(p) == 3 else p.sum(axis=1).argmin()
    return np.roll(p, -start, axis=0)


def _ellipse(p):
    (x, y), (a, b), angle = cv2.fitEllipse(p.astype(np.float32))
    if not (0 < a <= 200 and 0 < b <= 200 and min(a, b) >= .78 * max(a, b)):
        return None
    theta = np.arange(64) * (np.pi / 32)
    rot = cv2.getRotationMatrix2D((0, 0), -angle, 1)[:, :2]
    pts = np.column_stack((a*np.cos(theta), b*np.sin(theta))) @ rot.T / 2 + (x, y)
    return np.roll(pts, -pts[:, 1].argmin(), axis=0)


def _valid(p, size):
    if p is None or not np.isfinite(p).all():
        return False
    lo, hi = p.min(0), p.max(0)
    span = hi - lo
    if (np.any(abs((hi+lo)/2 - 96) > size*.14) or
            np.any(span < .78*size) or np.any(span > 1.21*size)):
        return False
    if len(p) == 64:
        return True
    edges = np.roll(p, -1, axis=0) - p
    lengths = _length(edges)
    if lengths.min() < .74*lengths.max():
        return False
    unit = edges / lengths[:, None]
    cosine = (unit*np.roll(unit, 1, axis=0)).sum(1)
    if len(p) == 3:
        return (np.max(abs(cosine+.5)) < .24 and unit[0, 1] > .65 and
                unit[2, 1] < -.65 and unit[1, 0] < -.96)
    return (np.max(abs(cosine)) < .29 and unit[0, 0] > .95 and
            np.max(_length(unit + np.roll(unit, 2, axis=0))) < .24)


def _profiles(im, p):
    # Outward normals in image coordinates. Avoid rounding at polygon vertices.
    if len(p) == 64:
        samples = p
        tangent = np.roll(p, -1, 0) - np.roll(p, 1, 0)
    else:
        e = np.roll(p, -1, 0) - p
        samples = (p[:, None] + e[:, None]*np.linspace(.09, .91, 20)[:, None]).reshape(-1, 2)
        tangent = np.repeat(e, 20, axis=0)
    n = tangent[:, ::-1] * [1, -1] / _length(tangent)[:, None]
    grid = samples[:, None] + n[:, None]*np.arange(-9, 17)[:, None]
    pixels = cv2.remap(im, grid.astype(np.float32), None, cv2.INTER_LINEAR)
    # Two-sided colour difference over four normalized pixels.
    strength = np.max(abs(pixels[:, 4:] - pixels[:, :-4]), axis=2)
    k = strength[:, 2:13].argmax(1) + 2
    a, b, c = strength[np.arange(len(k))[:, None], k[:, None]+[-1, 0, 1]].T
    delta = np.clip(.5*(c-a)/np.maximum(2*b-a-c, .001), -.5, .5)
    offset = k-7+delta
    outer = strength[:, 14:].max(1)
    return samples + n*offset[:, None], offset, b, outer


def _refine(im, p):
    pts, off, strength, _ = _profiles(im, p)
    good = (strength >= 21) & (abs(off) <= 4.8)
    if good.mean() < .68:
        return None
    if len(p) == 64:
        return _ellipse(pts[good])
    lines = []
    for i in range(len(p)):
        sl = slice(i*20, (i+1)*20)
        if good[sl].sum() < 10:
            return None
        dx, dy, x, y = cv2.fitLine(pts[sl][good[sl]], cv2.DIST_HUBER, 0, .01, .01).ravel()
        lines.append([-dy, dx, x*dy-y*dx])
    cross = np.cross(np.roll(lines, 1, axis=0), lines)
    if np.min(abs(cross[:, 2])) < .5:
        return None
    return cross[:, :2] / cross[:, 2:]


def _seeds(im, size):
    gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    b, g, r = cv2.split(im.astype(np.int16))
    planes = [gray, np.clip(128+r-g, 0, 255).astype('uint8'),
              np.clip(128+b-r, 0, 255).astype('uint8'), im.max(2)-im.min(2)]
    kernel = np.ones((3, 3), np.uint8)
    for j, plane in enumerate(planes):
        _, mask = cv2.threshold(plane, 0, 255, cv2.THRESH_OTSU)
        for method, binary in [('edge', cv2.Canny(plane, 25, 65)), ('mask', mask)]:
            binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)
            for contour in cv2.findContours(binary, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)[-2]:
                x, y, w, h = cv2.boundingRect(contour)
                if np.any(abs(np.array([w, h])/size-1) > .25):
                    continue
                hull = cv2.convexHull(contour)
                area = cv2.contourArea(hull)
                if area < .36*w*h or cv2.contourArea(contour) < .82*area:
                    continue
                source = ('gray', 'red_green', 'blue_red', 'chroma')[j] + '_' + method
                poly = cv2.approxPolyDP(hull, .035*cv2.arcLength(hull, True), True)
                if len(poly) in (3, 4):
                    yield source, _polygon(poly[:, 0].astype(np.float32))
                if len(hull) >= 8 and .68 < area/(w*h) < .86:
                    yield source, _ellipse(hull)


def propose(image, box):
    """Return a geometry hypothesis or None. No model, rendering or QC decisions."""
    if (not isinstance(image, np.ndarray) or image.dtype != np.uint8 or
            image.ndim != 3 or image.shape[2] != 3):
        return None
    box = np.asarray(box, dtype=float)
    if box.shape != (4,) or not np.isfinite(box).all():
        return None
    dims = np.array(image.shape[1::-1])
    size = box[2:] - box[:2]
    if (np.any(box[:2] < 0) or np.any(box[2:] > dims) or
            size.min() < max(20, .66*size.max())):
        return None
    scale = 112 / size.max()
    center = (box[:2]+box[2:]-1)/2
    transform = np.column_stack((np.eye(2)*scale, 96-scale*center))
    roi = cv2.warpAffine(image, transform, (192, 192), borderMode=cv2.BORDER_REPLICATE)
    roi = cv2.GaussianBlur(roi, (5, 5), 1)
    fp = roi.astype(np.float32)
    options = []
    for source, seed in _seeds(roi, size*scale):
        if not _valid(seed, size*scale):
            continue
        p = _refine(fp, seed)
        if not _valid(p, size*scale):
            continue
        original = (p-96)/scale + center
        if np.any(original < 2) or np.any(original > dims-3):
            continue
        _, offset, contrast, outer = _profiles(fp, p)
        hit = (abs(offset) <= 2.6) & (contrast >= 23)
        weakest = float(hit.reshape(8 if len(p) == 64 else len(p), -1).mean(1).min())
        support = float(hit.mean())
        competing = float((outer > np.maximum(30, contrast*.8)).mean())
        if support < .80 or weakest < .60 or competing > .36:
            continue
        # A regular octagon can support nearly all ellipse samples. Its
        # radial residual repeats eight times per revolution.
        ripple = 0.0
        if len(p) == 64:
            spectrum = np.fft.rfft(np.clip(offset, -3, 3))
            ripple = float(abs(spectrum[5:10]).max()/32)
            if ripple > .95:
                continue
        error = float(np.median(abs(offset)))
        if error > 1.55:
            continue
        score = .52*support+.20*weakest+.16*(1-error/2)+.12*(1-competing)
        bounds = np.r_[np.floor(original.min(0)), np.floor(original.max(0))+1].astype(int)
        options.append(dict(shape={64:'circle', 3:'triangle', 4:'square'}[len(p)],
                            box=bounds.tolist(), points=original.tolist(), confidence=score,
                            evidence=dict(source=source, support=support, weakest=weakest,
                                          competing=competing, median_error_px=float(error/scale), ripple=ripple,
                                          median_contrast=float(np.median(contrast)))))
    if not options:
        return None
    best = max(options, key=lambda o: o['confidence'])
    for other in options:
        if best['confidence']-other['confidence'] < .07 and (
                best['shape'] != other['shape'] or
                np.max(abs(np.subtract(best['box'], other['box']))) > .09*size.max()):
            return None
    return best
