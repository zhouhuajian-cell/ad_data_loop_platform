"""Protect triangular signs from a second, inward fit to the painted border."""
import cv2
import numpy as np


VERSION = "tsr-triangle-1.0-rc1"


def _outline(bgr, box):
    """Look for an outer contour spanning the detection, ignoring small symbols."""
    x, y, r, b = box
    # Normalize the detector box to the central 64 px. Leave room for a slightly
    # misplaced detection without ever fitting a neighboring panel.
    sx, sy = (r-x)/64, (b-y)/64
    transform = np.array([[sx, 0, x-7.5*sx-.5], [0, sy, y-7.5*sy-.5]])
    patch = cv2.warpAffine(bgr, transform, (80, 80),
                           flags=cv2.WARP_INVERSE_MAP | cv2.INTER_LINEAR,
                           borderMode=cv2.BORDER_REPLICATE)
    hsv = cv2.cvtColor(patch, cv2.COLOR_BGR2HSV)
    # Colored rims can be indistinguishable from the background in grayscale.
    rim = cv2.inRange(hsv, (0, 65, 55), (179, 255, 255))
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(cv2.GaussianBlur(gray, (3, 3), 0), 40, 105)
    other = False
    for mask in (rim, edges):
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            left, top, width, height = cv2.boundingRect(contour)
            if (min(width, height) < 46 or max(width, height) > 78
                    or abs(left+width/2-40) > 7 or abs(top+height/2-40) > 7):
                continue
            hull = cv2.convexHull(contour)
            area = cv2.contourArea(hull)
            fill = area / (width*height)
            vertices = cv2.approxPolyDP(hull, .055*cv2.arcLength(hull, True), True)
            if len(vertices) == 3 and .34 < fill < .7:
                return "triangle"
            # A warning label is allowed to refine only on an unambiguous
            # closed non-triangular outline, including rotated square panels.
            _, (a, d), _ = cv2.minAreaRect(hull)
            if (len(vertices) >= 4 and min(width, height) >= 54
                    and area > .72*a*d and cv2.contourArea(contour) > .85*area):
                other = True
    return "other" if other else "unknown"


def protect(bgr, hit, proposed_box):
    """Keep the original xyxy box when a triangle's tips could be lost."""
    original = list(hit["box"])
    proposed = list(proposed_box)
    if proposed == original:
        return original
    x, y, r, b = original
    w, h = r-x, b-y
    # EdgeRefiner moves each side by at most 9%. Never permit an unexpected
    # half-box regression, even if the classifier assigned a different class.
    if min(w, h) < 16 or any(abs(u-v) > .09*span for u, v, span in
                             zip(original, proposed, (w, h, w, h))):
        return original
    if str(hit.get("shape", "")).lower() == "triangle":
        return original
    outline = _outline(bgr, original)
    if outline == "triangle" or (outline == "unknown" and hit.get("tsr_class") == "warning"):
        return original
    return proposed
