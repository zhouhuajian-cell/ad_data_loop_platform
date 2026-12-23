"""Offline candidate reranker. Normalize the branch side before comparing paint."""

import cv2
import numpy as np


def patch(gray, box, direction):
    x, y, r, b = box
    w, h = r - x, b - y
    if min(w, h) <= 0 or direction not in ("left", "right"):
        raise ValueError("invalid candidate")
    # Keep the parent below contact and the next dash above the candidate.
    xs = np.linspace(x - 0.25 * w, r + 0.25 * w, 96)
    if direction == "right":
        xs = xs[::-1]
    ys = np.linspace(y - 0.35 * h, b + 0.45 * h, 64)
    return cv2.remap(
        gray,
        *np.meshgrid(xs.astype("f"), ys.astype("f")),
        cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REPLICATE
    )


def features(gray, hit):
    tile = patch(gray, hit["box"], hit["direction"]).astype("f")
    high = tile - cv2.GaussianBlur(tile, (0, 0), 3)
    high = np.clip(high / max(8, np.percentile(abs(high), 95)), -1, 1)
    dx = cv2.Sobel(high, cv2.CV_32F, 1, 0)
    dy = cv2.Sobel(high, cv2.CV_32F, 0, 1)
    mag, angle = cv2.cartToPolar(dx, dy)
    bins = np.floor(angle * 6 / np.pi).astype(int) % 6
    hog = np.stack(
        [
            cv2.resize(mag * (bins == i), (6, 4), interpolation=cv2.INTER_AREA)
            for i in range(6)
        ]
    )
    hog /= np.sqrt((hog**2).sum(0) + 0.05)
    texture = cv2.resize(high, (16, 10), interpolation=cv2.INTER_AREA)
    # Two strongest peaks are descriptors, not proof of a connected branch.
    # A missing row has no gap observation.
    rows = []
    for strip in np.array_split(high, 8):
        response = strip.clip(0, 1).mean(0)
        local = cv2.dilate(response[:, None], np.ones((9, 1), np.uint8))[:, 0]
        peaks = np.flatnonzero((response > 0.33) & (response == local))
        a, b = -1, -1
        if len(peaks):
            a = peaks[response[peaks].argmax()]
            other = peaks[abs(peaks - a) > 4]
            if len(other):
                b = other[response[other].argmax()]
            else:
                a = -1
        rows.extend(
            [float(a >= 0), abs(a - b) / 96, response.max(), (response > 0.33).mean()]
        )
    return [np.array(rows), hog.ravel(), texture.ravel()]


def vector(parts, mode):
    chosen = [[0], [1], [0, 1, 2]][mode]
    return np.concatenate(
        [parts[i] / max(0.01, np.linalg.norm(parts[i])) for i in chosen]
    ) / np.sqrt(len(chosen))


def fit(samples, mode):
    # Equal weight per class, then per event. Adjacent frames cannot dominate.
    x = np.stack([vector(parts, mode) for parts, _, _ in samples])
    y = np.array([label for _, label, _ in samples])
    if set(y) != {-1, 1}:
        raise ValueError("two classes required")
    group = np.array([key for _, _, key in samples])
    w = np.array(
        [
            1 / (len(set(group[y == label])) * np.sum((group == key) & (y == label)))
            for label, key in zip(y, group)
        ]
    )
    x = np.c_[x, np.ones(len(x))]
    return np.linalg.solve(
        x.T @ (w[:, None] * x) + 0.008 * np.eye(x.shape[1]), x.T @ (w * y)
    )


def margin(parts, weights, mode):
    return float(np.r_[vector(parts, mode), 1] @ weights)
