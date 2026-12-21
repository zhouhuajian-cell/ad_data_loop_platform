"""Shared TSR geometry, projection, local illumination and compositing."""
import cv2
import numpy as np

VERSION="1.10.0"
FAMILY = dict(
    rect="rect_or_square",
    rectangle="rect_or_square",
    square="rect_or_square",
    circle="circle",
    triangle="triangle_up",
    octagon="octagon",
    hexagon="hexagon",
    diamond="diamond",
)
KEEP = {"guide", "signal", "crosswalk", "aux", "supplement"}


def quad_sane(q, max_angle_dev=10.0, max_tilt=4.0, max_shear_diff=0.08):
    """Reject noisy/warped corner quads before homography (fallback axis-aligned)."""
    try:
        pts = np.asarray(q, dtype=np.float32).reshape(4, 2)
        tl, tr, br, bl = pts
        def angle(a, b, c):
            v1, v2 = a - b, c - b
            cs = np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-6)
            return np.degrees(np.arccos(np.clip(cs, -1.0, 1.0)))
        ang = [angle(bl, tl, tr), angle(tl, tr, br), angle(tr, br, bl), angle(br, bl, tl)]
        if max(abs(a - 90.0) for a in ang) > max_angle_dev:
            return False
        def slope(p, q2):
            dx = float(q2[0] - p[0])
            if abs(dx) < 1e-3:
                return (1e6 if q2[1] < p[1] else -1e6)
            return float(q2[1] - p[1]) / dx
        if abs(slope(tl, tr) + slope(bl, br)) > max_shear_diff:
            return False
        def tilt(top, bot):
            dx = float(bot[0] - top[0]); dy = float(bot[1] - top[1])
            return abs(np.degrees(np.arctan2(dx, dy + 1e-6)))
        if tilt(tl, bl) > max_tilt or tilt(tr, br) > max_tilt:
            return False
        return True
    except Exception:
        return False


def corners(contour, n):
    if n == 3:
        _, tri = cv2.minEnclosingTriangle(contour)
        if tri is None:
            return None
        pts = tri.reshape(3, 2)
        top, l, r = pts[pts[:, 1].argsort()]
        if min(l[1], r[1]) - top[1] < 0.65 * np.ptp(pts[:, 1]):
            return None
        return np.array([top, *sorted([l, r], key=lambda a: a[0])])
    for eps in (0.025, 0.035, 0.045, 0.055, 0.065):
        pts = cv2.approxPolyDP(contour, eps * cv2.arcLength(contour, True), True)
        if len(pts) == n and cv2.isContourConvex(pts):
            pts = pts[:, 0].astype("float32")
            s, d = pts.sum(1), pts[:, 1] - pts[:, 0]
            ids = [s.argmin(), d.argmin(), s.argmax(), d.argmax()]
            if len(set(ids)) == 4:
                return pts[ids]
    return None


def panel_edges(patch, x, y, w, h):
    """Estimate each of four independent sides near the VLM slot."""
    edges = cv2.Canny(patch, 35, 100)

    def sides(grid, start, length, across, span):
        margin = max(2, round(0.12 * length))
        samples = np.arange(across + round(0.10 * span), across + round(0.90 * span))
        if len(samples) < 10 or samples[-1] >= grid.shape[0]:
            return
        responses = cv2.dilate(grid, np.ones((1, 3), "uint8"))[samples] > 0
        result = []
        for anchor in (start, start + length - 1):
            mid, slope = np.meshgrid(
                np.arange(anchor - margin, anchor + margin + 1),
                np.linspace(-0.16, 0.16, 13),
            )
            line = np.rint(
                mid.ravel()[:, None]
                + slope.ravel()[:, None] * (samples - across - span / 2)
            ).astype(int)
            valid = (line.min(1) > 0) & (line.max(1) < grid.shape[1] - 1)
            support = responses[
                np.arange(len(samples)), line.clip(0, grid.shape[1] - 1)
            ]
            score = support.mean(1) - 0.1 * abs(mid.ravel() - anchor) / margin
            score[~valid] = -1
            k = score.argmax()
            if (
                score[k] < 0.78
                or min(chunk.mean() for chunk in np.array_split(support[k], 4)) < 0.55
            ):
                return
            result.append(
                (
                    slope.ravel()[k],
                    mid.ravel()[k] - slope.ravel()[k] * (across + span / 2),
                )
            )
        return result

    vertical = sides(edges, x, w, y, h)
    horizontal = sides(edges.T, y, h, x, w)
    if not vertical or not horizontal:
        return
    points = []
    for i, j in [(0, 0), (1, 0), (1, 1), (0, 1)]:
        a, b = vertical[i]
        c, d = horizontal[j]
        u = (a * d + b) / (1 - a * c)
        points.append([round(u), round(c * u + d)])
    return np.array(points, np.int32).reshape(-1, 1, 2)


def fit(img, box, family, asset, refine=False):
    x, y, r, b = map(round, box)
    w, h = r - x, b - y
    if min(w, h) < 16 or min(x, y, img.shape[1] - r, img.shape[0] - b) < 3:
        return
    pad = max(3, round(min(w, h) * 0.18))
    X, Y = max(0, x - pad), max(0, y - pad)
    patch = img[Y : b + pad, X : r + pad]
    H, W = patch.shape[:2]
    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
    hue, sat, val = cv2.split(hsv)
    color = (sat > 48) & (val > 35)
    red = ((hue < 12) | (hue > 168)) & color
    blue = (hue >= 85) & (hue <= 138) & color
    other = color & ~red & ~blue

    candidates = []
    if family == "rect_or_square" and refine:
        # A circular symbol inside a yellow square is not the board outline.
        # Require a large, centered, independently measured four-sided plate.
        yellow = ((hue >= 12) & (hue <= 42) & (sat > 60) & (val > 50)).astype("uint8")
        for contour in cv2.findContours(
            yellow, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )[0]:
            hull = cv2.convexHull(contour)
            u, v, a, d = cv2.boundingRect(hull)
            if min(u, v, W - u - a, H - v - d) < 1 or a < 0.93 * w or d < 0.93 * h:
                continue
            if cv2.contourArea(hull) < 0.92 * cv2.contourArea(
                cv2.boxPoints(cv2.minAreaRect(hull))
            ):
                continue
            if (
                cv2.contourArea(contour) < 0.65 * cv2.contourArea(hull)
                or corners(hull, 4) is None
            ):
                continue
            plan = project(patch, hull, red, blue, asset, (X, Y, x, y, w, h), family)
            if plan:
                return plan
    if family == "rect_or_square":
        # A filled red octagon can produce a spurious rectangular hull when
        # its post or backing plate is joined to it by thresholding.
        zone = np.s_[y - Y : y - Y + h, x - X : x - X + w]
        if red[zone].mean() > 0.36 and blue[zone].mean() < 0.08:
            return
        edges = panel_edges(patch, x - X, y - Y, w, h)
        for plane in [red, blue]:
            for contour in cv2.findContours(
                plane.astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
            )[0]:
                hull = cv2.convexHull(contour)
                l, t, rh, rw = cv2.boundingRect(hull)
                fill = cv2.contourArea(hull) / max(1, (rh - 1) * (rw - 1))
                vertices = len(
                    cv2.approxPolyDP(hull, 0.022 * cv2.arcLength(hull, True), True)
                )
                if (
                    0.84 * w <= rh <= 1.13 * w
                    and 0.84 * h <= rw <= 1.13 * h
                    and vertices >= 6
                    and (
                        edges is None
                        or cv2.contourArea(edges) < 1.13 * cv2.contourArea(hull)
                    )
                    and 0.69 < fill < 0.875
                    and abs(l + rh / 2 - (x - X + w / 2)) < 0.08 * w
                    and abs(t + rw / 2 - (y - Y + h / 2)) < 0.08 * h
                ):
                    return
    parts = [red, blue, other, color]
    if family == "octagon":
        parts.append(
            (patch[:, :, 2].astype(float) > 1.3 * patch[:, :, 1])
            & (val > 28)
            & (sat > 40)
        )
    if family == "rect_or_square":
        # Recover the plate outline independently of the inner symbol.
        if refine:
            # Search individual channels for low contrast or reflective borders.
            for channel in cv2.split(patch):
                equal = cv2.createCLAHE(2.0, (4, 4)).apply(channel)
                parts.append(cv2.Canny(equal, 60, 150))
                for level in (48, 96, 144, 192):
                    parts.extend([channel > level, channel < level])
        for threshold in [65, 110, 160]:
            parts.append(val > threshold)
            parts.append(val < threshold)
        parts.extend([cv2.Canny(patch, 45, 115), (sat < 60) & (val > 140)])
    for part in parts:
        closed = cv2.morphologyEx(
            part.astype("uint8"), cv2.MORPH_CLOSE, np.ones((3, 3), "uint8")
        )
        for contour in cv2.findContours(
            closed, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )[0]:
            hull = cv2.convexHull(contour)
            u, v, a, d = cv2.boundingRect(hull)
            if a < 0.7 * w or d < 0.7 * h:
                continue
            score = (
                abs(a / w - 1)
                + abs(d / h - 1)
                + abs(X + u - x) / w
                + abs(Y + v - y) / h
            )
            candidates.append((score, hull))
    if family == "rect_or_square":
        if edges is not None:
            candidates.append((-1, edges))
    for _, c in sorted(candidates, key=lambda z: z[0]):
        plan = project(patch, c, red, blue, asset, (X, Y, x, y, w, h), family)
        if plan:
            return plan


def project(patch, c, red, blue, asset, coords, family):
    X, Y, x, y, w, h = coords
    H, W = patch.shape[:2]
    binary = red.astype("uint8")
    u, v, a, d = cv2.boundingRect(c)
    if not (0.8 * w <= a <= 1.15 * w and 0.8 * h <= d <= 1.15 * h):
        return
    if (
        abs(X + u + a / 2 - x - w / 2) > 0.1 * w
        or abs(Y + v + d / 2 - y - h / 2) > 0.1 * h
    ):
        return
    ah, aw = asset.shape[:2]
    if not 0.68 < (a / d) / (aw / ah) < 1.42:
        return
    if family in ("triangle_up", "rect_or_square"):
        n = 3 if family == "triangle_up" else 4
        src = max(
            cv2.findContours(
                (asset[:, :, 3] > 0.5).astype("uint8"),
                cv2.RETR_EXTERNAL,
                cv2.CHAIN_APPROX_SIMPLE,
            )[0],
            key=cv2.contourArea,
        )
        p, q = corners(cv2.convexHull(src), n), corners(c, n)
        if p is None or q is None:
            return
        if n == 3:
            fg = cv2.warpAffine(asset, cv2.getAffineTransform(p, q), (W, H))
        else:
            # Use intersections of fitted sides, not the rounded corner pixels.
            def box_points(hull):
                rect = cv2.minAreaRect(hull)
                return corners(cv2.convexHull(cv2.boxPoints(rect)), 4)

            p = box_points(src)
            rect_q = box_points(c)
            if p is None or rect_q is None:
                return
            if cv2.contourArea(c) < 0.86 * cv2.contourArea(rect_q):
                return
            if len(c) > 4:
                q = 0.35 * q + 0.65 * rect_q
            # Extend the erase region to include the outer trim, including
            # low saturation outlines which are invisible in the color mask.
            q = q.mean(0) + (q - q.mean(0)) * (1 + min(0.05, 1.6 / min(w, h)))
            if min(w, h) < 26:
                q = q.mean(0) + (q - q.mean(0)) * 1.025
            if quad_sane(q):
                fg = cv2.warpPerspective(asset, cv2.getPerspectiveTransform(p, q), (W, H))
            else:
                fg = np.zeros((H, W, 4), 'float32')
                fg[v:v + d, u:u + a] = cv2.resize(asset, (a, d), interpolation=cv2.INTER_AREA)
    else:
        fill = cv2.contourArea(c) / ((a - 1) * (d - 1))
        if not 0.69 < fill < 0.89:
            return
        if (
            family == "octagon"
            and not 7
            <= len(cv2.approxPolyDP(c, 0.018 * cv2.arcLength(c, True), True))
            <= 9
        ):
            return
        fg = np.zeros((H, W, 4), "float32")
        fg[v : v + d, u : u + a] = cv2.resize(
            asset, (a, d), interpolation=cv2.INTER_AREA
        )
    old = cv2.drawContours(np.zeros_like(binary), [c], -1, 1, -1).astype(bool)
    red_ratio = red[old].mean()
    if family == "octagon" and (red_ratio < 0.48 or blue[old].mean() > 0.04):
        return
    if family == "circle" and red_ratio > 0.52 and blue[old].mean() < 0.05:
        return
    new = fg[:, :, 3] > 0.5
    iou = (old & new).sum() / max(1, (old | new).sum())
    if new[0].any() or new[-1].any() or new[:, 0].any() or new[:, -1].any():
        return
    if iou < 0.87 or (old & new).sum() < 0.92 * old.sum():
        return
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
    lo, hi = np.percentile(gray[old], [4, 96])
    if hi - lo < 24:
        return
    alpha = fg[:, :, 3:]
    rgb = fg[:, :, :3] / np.maximum(alpha, 0.001)
    lum = cv2.cvtColor(rgb, cv2.COLOR_BGR2GRAY)
    low, high = np.percentile(lum[new], [3, 97])
    gain = np.clip((hi - lo) / max(high - low, 1), 0.35, 1.05)
    rgb = np.clip((rgb - high) * gain + hi, 0, 255).astype(np.float32)
    # Match the local chroma ceiling and sensor softness.
    chroma = np.ptp(rgb, axis=2)
    limit = np.percentile(np.ptp(patch, axis=2)[old], 95)
    scale = np.clip((limit + 12) / max(1, np.percentile(chroma[new], 95)), 0.32, 0.92)
    gray_fg = cv2.cvtColor(rgb, cv2.COLOR_BGR2GRAY)[:, :, None]
    rgb = gray_fg + (rgb - gray_fg) * float(scale)

    sigma = float(np.clip(min(w, h) * 0.012, 0.46, 0.82))

    def blur(z):
        return cv2.GaussianBlur(z, (5, 5), sigma)

    soft = blur(alpha[:, :, 0])[:, :, None]
    erase = cv2.dilate(old.astype("uint8"), np.ones((3, 3), "uint8"))
    # Include ink just outside the selected contour, e.g. an outer red keyline.
    radius = int(np.clip(round(0.06 * min(w, h)), 2, 5))
    band = cv2.dilate(
        old.astype("uint8"),
        cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1,) * 2),
    )
    ink = (np.ptp(patch, axis=2) > 48) & (band > 0)
    if family == "rect_or_square":
        ring = cv2.dilate(erase, np.ones((5, 5), "uint8"))
        ink |= (red | blue) & (ring > 0)
        erase = cv2.dilate(erase, np.ones((3, 3), "uint8"))
    erase[ink] = 1
    # COLOR-FULL-ERASE: include the full red/blue old-sign footprint so a
    # mislabelled shape (e.g. round sign classified as rect) cannot leave arcs.
    try:
        _col = ((red | blue).astype("uint8"))
        _col = cv2.morphologyEx(_col, cv2.MORPH_CLOSE,
                                cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        _cnts, _ = cv2.findContours(_col, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if _cnts:
            _cm = np.zeros_like(erase)
            cv2.drawContours(_cm, [max(_cnts, key=cv2.contourArea)], -1, 1, -1)
            erase = np.maximum(erase, cv2.dilate(_cm, np.ones((3, 3), "uint8")))
    except Exception:
        pass
    bg = cv2.inpaint(patch, erase, 3, cv2.INPAINT_TELEA)
    i, j, k, l = cv2.boundingRect(new.astype("uint8"))
    out = light_match(patch, bg, rgb, alpha, soft, blur, (i, j, k, l))
    inter = max(0, min(x + w, X + i + k) - max(x, X + i)) * max(
        0, min(y + h, Y + j + l) - max(y, Y + j)
    )
    if inter < 0.65 * (w * h + k * l - inter):
        return
    # Exact visible outer mask (includes anti-aliased rim, +1px flush margin — neither leaking nor bloated)
    vis = ((soft[:, :, 0] > 0.05) | new).astype("uint8")
    vis_flush = cv2.dilate(vis, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3)))
    bi, bj, bk, bl = cv2.boundingRect(vis_flush)
    ph, pw = patch.shape[:2]
    bx1 = max(0, X + bi)
    by1 = max(0, Y + bj)
    bx2 = min(X + pw, X + bi + bk)
    by2 = min(Y + ph, Y + bj + bl)

    points = None
    nz = cv2.findNonZero(vis_flush)
    if nz is not None and len(nz) >= 3:
        pts_xy = nz.reshape(-1, 2).astype(np.float32)
        if family == "triangle_up":
            # Mathematically minimum-area enclosing triangle around 100% of visible sign pixels
            area_t, tri = cv2.minEnclosingTriangle(pts_xy)
            if tri is not None and len(tri) == 3:
                tri_xy = tri.reshape(3, 2) + np.array([X, Y], dtype=np.float32)
                # Order: top (min y), then left (min x), then right (max x)
                top_i = int(np.argmin(tri_xy[:, 1]))
                rest = [idx for idx in range(3) if idx != top_i]
                left_i, right_i = (rest[0], rest[1]) if tri_xy[rest[0], 0] <= tri_xy[rest[1], 0] else (rest[1], rest[0])
                ordered = tri_xy[[top_i, left_i, right_i]]
                ordered[:, 0] = np.clip(ordered[:, 0], 0.0, float(X + pw))
                ordered[:, 1] = np.clip(ordered[:, 1], 0.0, float(Y + ph))
                points = [[round(float(px), 2), round(float(py), 2)] for px, py in ordered]
        elif family == "rect_or_square":
            # Exact minimum-area enclosing rotated rectangle (4 corners flush on sign border)
            rect = cv2.minAreaRect(pts_xy)
            box4 = cv2.boxPoints(rect) + np.array([X, Y], dtype=np.float32)
            # Order clockwise from top-left
            c = box4.mean(axis=0)
            ang = np.arctan2(box4[:, 1] - c[1], box4[:, 0] - c[0])
            box4 = box4[np.argsort(ang)]
            box4[:, 0] = np.clip(box4[:, 0], 0.0, float(X + pw))
            box4[:, 1] = np.clip(box4[:, 1], 0.0, float(Y + ph))
            points = [[round(float(px), 2), round(float(py), 2)] for px, py in box4]
        elif family in ("hexagon", "octagon", "diamond"):
            # Exact convex hull polygon matching target side count (6 / 8 / 4)
            target_n = {"hexagon": 6, "octagon": 8, "diamond": 4}[family]
            hull = cv2.convexHull(pts_xy).reshape(-1, 2)
            peri = cv2.arcLength(hull.reshape(-1, 1, 2), True)
            poly = hull
            for eps in np.linspace(0.004, 0.08, 30):
                cand = cv2.approxPolyDP(hull.reshape(-1, 1, 2), float(eps * peri), True).reshape(-1, 2)
                if len(cand) <= target_n:
                    poly = cand
                    break
            poly_abs = poly + np.array([X, Y], dtype=np.float32)
            poly_abs[:, 0] = np.clip(poly_abs[:, 0], 0.0, float(X + pw))
            poly_abs[:, 1] = np.clip(poly_abs[:, 1], 0.0, float(Y + ph))
            points = [[round(float(px), 2), round(float(py), 2)] for px, py in poly_abs]
        if points:
            pa = np.asarray(points, dtype=float)
            bx1 = min(bx1, float(np.min(pa[:, 0])))
            by1 = min(by1, float(np.min(pa[:, 1])))
            bx2 = max(bx2, float(np.max(pa[:, 0])))
            by2 = max(by2, float(np.max(pa[:, 1])))
    return (
        X,
        Y,
        out,
        (erase > 0) | (soft[:, :, 0] > 0.01),
        [int(np.floor(bx1)), int(np.floor(by1)), int(np.ceil(bx2)), int(np.ceil(by2))],
        float(iou),
        points,
    )


def light_match(original, background, rgb, alpha, soft, blur, box):
    """Fit diffuse exposure using the original sign and its surroundings.

    Keep the background fixed and optimize the whole foreground, not the rim.
    Preserve texture by applying a single bounded gain and black-level shift.
    """
    x, y, w, h = box
    gray = cv2.cvtColor(original, cv2.COLOR_BGR2GRAY).astype(np.float32)
    inner = np.s_[
        y + int(0.16 * h) : y + h - int(0.16 * h),
        x + int(0.16 * w) : x + w - int(0.16 * w),
    ]
    surroundings = np.zeros_like(gray, bool)
    surroundings[
        max(0, y - round(0.16 * h)) : y + h + round(0.16 * h),
        max(0, x - round(0.16 * w)) : x + w + round(0.16 * w),
    ] = True
    surroundings[inner] = False
    inset = max(2, round(0.09 * min(w, h)))
    ref = gray[y + inset : y + h - inset, x + inset : x + w - inset].mean()
    # Moderate, bounded adaptation avoids tinting a dark plate to match sky.
    src_lum = cv2.cvtColor(rgb, cv2.COLOR_BGR2GRAY)
    pivot = np.mean(src_lum[alpha[:, :, 0] > 0.5])
    base = background.astype(np.float32) * (1 - soft)
    offset = 0.0
    for _ in range(4):
        gain = max(0.74, 1 - abs(offset) * 0.0035)
        lit = np.clip((rgb - pivot) * gain + pivot + offset, 0, 255)
        image = blur(lit * alpha) + base
        lum = cv2.cvtColor(image.astype(np.float32), cv2.COLOR_BGR2GRAY)
        ambient = lum[surroundings].mean()
        target = ref + np.clip(0.5 * (ambient - ref), -44, 44)
        correction = target - lum[inner].mean()
        if abs(correction) < 2:
            break
        offset = float(np.clip(offset + correction, -72, 72))
    return np.clip(image, 0, 255).astype("uint8")


def recover_panel(img, obj):
    """Refit a cropped detector slot from a closed, four-sided yellow board."""
    if FAMILY.get(obj["shape"]) != "rect_or_square" or obj["class"].lower() in KEEP:
        return obj
    x, y, r, b = map(round, obj["bbox"])
    w, h = r - x, b - y
    X, Y = max(0, x - w // 2), max(0, y - h // 2)
    patch = img[Y : b + h // 2, X : r + w // 2]
    if min(w, h) < 18 or not patch.size:
        return obj
    hue, s, v = cv2.split(cv2.cvtColor(patch, cv2.COLOR_BGR2HSV))
    mask = ((hue >= 12) & (hue <= 42) & (s > 60) & (v > 50)).astype("uint8")
    for contour in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[
        0
    ]:
        hull = cv2.convexHull(contour)
        l, t, a, d = cv2.boundingRect(hull)
        if min(l, t, patch.shape[1] - l - a, patch.shape[0] - t - d) < 2:
            continue
        if not (1.02 <= a / w <= 1.5 and 1.02 <= d / h <= 1.5 and 0.82 < a / d < 1.22):
            continue
        if (
            abs(X + l + a / 2 - x - w / 2) > 0.12 * w
            or abs(Y + t + d / 2 - y - h / 2) > 0.12 * h
        ):
            continue
        area = cv2.contourArea(hull)
        if (
            area < 0.94 * cv2.contourArea(cv2.boxPoints(cv2.minAreaRect(hull)))
            or cv2.contourArea(contour) < 0.72 * area
        ):
            continue
        quad = corners(hull, 4)
        if quad is not None:
            return dict(
                obj,
                detector_bbox=obj["bbox"],
                bbox=[X + l, Y + t, X + l + a, Y + t + d],
                panel_quad=(quad + [X, Y]).tolist(),
            )
    return obj



def normalize_asset(im):
    x,y,w,h=cv2.boundingRect((im[:,:,3]>127).astype("uint8"))
    if not w or not h:
        raise ValueError("empty asset alpha")
    im=im[y:y+h,x:x+w].astype("float32")
    im[:,:,3]/=255
    im[:,:,:3]*=im[:,:,3:]
    return im


def composite(out,plan,neighbors,occupied=None):
    x,y,patch,mask,box,iou,points=plan
    h,w=mask.shape
    guard=np.zeros_like(mask) if occupied is None else occupied[y:y+h,x:x+w].copy()
    for bb in neighbors:
        l,t,r,b=map(round,bb)
        guard[max(0,t-y):max(0,b-y),max(0,l-x):max(0,r-x)]=True
    l,t,r,b=box
    if guard[t-y:b-y,l-x:r-x].any():
        return False
    changed=mask&~guard
    if occupied is not None:
        occupied[y:y+h,x:x+w]|=changed
    out[y:y+h,x:x+w][changed]=patch[changed]
    return True


def compatible_speed_source(image_path, objects):
    """An annotated source must agree with the replacement. No XML stays preview-only."""
    from pathlib import Path
    import xml.etree.ElementTree as ET
    from tsr_xml_review import resolve
    path=Path(image_path).with_suffix(".xml")
    if not path.exists():
        return True
    try:
        group=ET.parse(path).find("LabelInfo/TrafficSign")
        if group is None or int(group.get("Amount",-1))!=len(group.findall("Object")):
            return False
        seen=set()
        for obj in objects:
            node=resolve(obj["source_bbox"],group.findall("Object"))
            if node is None or node in seen or tuple(node.get(k) for k in ("shape","LimitType","type","isCovered"))!=("CIRCLE","SPEED","MAXSPEED","Level0"):
                return False
            seen.add(node)
        return bool(seen)
    except (ET.ParseError,ValueError,KeyError,OSError):
        return False


def confirmed_speed(check):
    model=check.get("model_check") or check.get("full_frame_check") or {}
    return (check.get("pixel_check",{}).get("passed") is True and model.get("class_id")==0
            and model.get("iou",0)>=.5 and model.get("confidence",0)>=.5)


def check_frame(original, delivered, objects):
    """Keep crop QC and recheck missed targets once with the full road context."""
    from quality_contract import check_frame as check_crop, aggregate, iou
    from auto_qc import _get_model
    status, records = check_crop(original, delivered, objects)
    retry = [r for r in records if r.get('reason')=='no_matching_detection'
             and r.get('pixel_check',{}).get('passed')]
    if not retry:
        return status, records
    try:
        boxes = _get_model().predict(delivered, conf=.35, imgsz=1280, verbose=False)[0].boxes
        for record in retry:
            target=objects[record['object_index']]['bbox']
            hits=[(float(iou(target,b.xyxy[0].tolist())),float(b.conf.item()),int(b.cls.item())) for b in boxes]
            overlap,confidence,category=max(hits,default=(0,0,None))
            if overlap>=.50:
                record.pop('suggested_action',None)
                record.update(status='passed',reason='OK',full_frame_check=dict(
                    iou=overlap,confidence=confidence,class_id=category))
    except Exception as exc:
        for record in retry:
            record['context_error']=str(exc)[:120]
    return aggregate(records), records
