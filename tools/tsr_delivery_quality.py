"""Conservative pre-screen on encoded pixels, never a substitute for asset review."""
import cv2
import numpy as np


def _energy(image, box):
    x, y, r, b = box
    if not (0 <= x < r <= image.shape[1] and 0 <= y < b <= image.shape[0]):
        raise ValueError("invalid sign extent")
    if min(r-x, b-y) < 32:
        raise ValueError("insufficient render resolution")
    gray = cv2.cvtColor(image[y:b, x:r], cv2.COLOR_BGR2GRAY)
    # Exclude the outer edge. A sharp outline can mask a completely blurred pictogram.
    h, w = gray.shape
    mask = np.zeros_like(gray)
    cv2.ellipse(mask, (w//2, h//2), (int(w*.35), int(h*.35)), 0, 0, 360, 1, -1)
    return float(cv2.Laplacian(gray, cv2.CV_64F)[mask > 0].var())


def screen(original, jpeg, record):
    rendered = cv2.imdecode(np.frombuffer(jpeg, np.uint8), cv2.IMREAD_COLOR)
    if rendered is None or rendered.shape != original.shape:
        raise ValueError("render resolution mismatch")
    before = _energy(original, record["box"])
    after = _energy(rendered, record["box"])
    # Trial heuristic only. This can reject simpler symbols. Never count it as ground truth.
    if before <= 0 or after < .25*before:
        raise ValueError("loss of sign detail")
    return dict(record, clarity=dict(version="relative-laplacian-rc1", before=before,
                                       after=after, ratio=after/before))
