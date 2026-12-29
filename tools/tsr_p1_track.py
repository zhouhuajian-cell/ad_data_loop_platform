"""Conservative sign tracks for one ordered camera sequence."""
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np


def _load(frame, digest):
    raw = Path(frame["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("source SHA mismatch")
    im = cv2.imdecode(np.frombuffer(raw, np.uint8),
                      cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if im is None or im.shape[:2] != (frame["height"], frame["width"]):
        raise ValueError("source decode or dimensions mismatch")
    return im


def _feature(im, target, boxes):
    x, y, r, b = (int(round(v)) for v in target["box"])
    H, W = im.shape[:2]
    if not (0 <= x < r <= W and 0 <= y < b <= H):
        raise ValueError("invalid target bounds")
    w, h = r-x, b-y
    side = min(w, h)
    patch = im[y:b, x:r]
    gray = cv2.cvtColor(patch, cv2.COLOR_BGR2GRAY)
    sharp = cv2.Laplacian(gray, cv2.CV_32F).std()
    edge = min(x, y, W-r, H-b)
    detail = min(1., sharp / 50.) * min(1., gray.std() / 35.)
    # Overlap is only a proxy for possible obstruction, never a QC decision.
    covered = max((max(0, min(r, u)-max(x, l)) * max(0, min(b, v)-max(y, t))
                   for key, (l, t, u, v) in boxes if key != target["target_id"]), default=0)
    visibility = 1 - min(1., covered / (w*h))
    quality = visibility * (0.35 * min(1., side / 90.) + 0.35 * detail +
               0.2 * np.clip(target["score"], 0, 1) +
               0.1 * min(1., edge / max(2., side * .15)))
    tile = cv2.resize(patch, (48, 48), interpolation=cv2.INTER_AREA)
    tile = cv2.GaussianBlur(tile, (5, 5), 1)
    mono = cv2.cvtColor(tile, cv2.COLOR_BGR2GRAY)
    return dict(key=target["target_id"], shape=target["shape"], usable=bool(target["usable"]),
                center=((x+r)/2, (y+b)/2), w=w, h=h, tile=tile, mono=mono,
                quality=round(float(quality * .99 + bool(target["usable"])), 6))


def _consistent(a, b):
    # Residual flow after the candidate boxes compensate translation and scale.
    p = cv2.goodFeaturesToTrack(a, 20, .03, 5)
    if p is None or len(p) < 4:
        return False
    opts = dict(winSize=(11, 11), maxLevel=1)
    q, ok, _ = cv2.calcOpticalFlowPyrLK(a, b, p, None, **opts)
    back, valid, _ = cv2.calcOpticalFlowPyrLK(b, a, q, None, **opts)
    keep = ((ok & valid).astype(bool) & (np.linalg.norm(back-p, axis=2) < 1.4)
            & (np.linalg.norm(q-p, axis=2) < 5))
    pts = p[keep]
    return len(pts) >= max(4, .5 * len(p)) and min(np.ptp(pts, axis=0)) >= 12


def _match(a, b, dt, width, height):
    known = ("circle", "square", "triangle")
    if a["shape"] in known and b["shape"] in known and a["shape"] != b["shape"]:
        return None
    sx, sy = b["w"]/a["w"], b["h"]/a["h"]
    if min(a["w"], a["h"], b["w"], b["h"]) < 10 or not (
            .65 <= min(sx, sy) <= max(sx, sy) <= 2 and .78 <= sx/sy <= 1.28):
        return None
    dx, dy = np.subtract(b["center"], a["center"])
    distance = math.hypot(dx / width, dy / height)
    if distance > min(.20, .035 + .12 * dt/1000):
        return None
    x, y = a["mono"], b["mono"]
    if min(x.std(), y.std()) < 14:
        return None
    corr = float(cv2.matchTemplate(x, y, cv2.TM_CCOEFF_NORMED)[0, 0])
    if corr < .73 or cv2.absdiff(a["tile"], b["tile"]).mean() > 40:
        return None
    if not _consistent(x, y):
        return None
    return corr - .55 * distance - .08 * abs(math.log(sx/sy))


def _pairs(prev, curr, dt, width, height):
    left, right = {}, {}
    for a in prev:
        for b in curr:
            score = _match(a, b, dt, width, height)
            if score is not None:
                left.setdefault(a["key"], []).append((score, b["key"]))
                right.setdefault(b["key"], []).append((score, a["key"]))

    def best(edges):
        edges.sort(key=lambda pair: -pair[0])
        if len(edges) == 1 or edges[0][0] - edges[1][0] >= .055:
            return edges[0][1]
        return None

    for key, edges in left.items():
        other = best(edges)
        if other is not None and best(right[other]) == key:
            yield key, other


def link(frames, *, suppressed=()):
    """Return target_id -> track metadata. Supply blind SHA values before any reads."""
    blocked = {s.lower() for s in suppressed}
    tracks, owners = {}, {}
    prev, source, time = [], None, None
    for frame in frames:
        digest = frame["sha256"].lower()
        if digest in blocked or not frame["targets"]:
            prev = []
            continue
        now = int(frame["timestamp_ms"])
        group = (frame["camera"], Path(frame["path"]).parent,
                 frame["width"], frame["height"])
        im = _load(frame, digest)
        boxes = [(t["target_id"], t["box"]) for t in frame["targets"]]
        curr = [_feature(im, t, boxes) for t in frame["targets"]]
        del im
        links = {}
        if prev and group == source and 250 <= now-time <= 1800:
            links = {b: owners[a] for a, b in _pairs(prev, curr, now-time, *group[2:])}
        for item in curr:
            key = item["key"]
            if key in owners:
                raise ValueError("duplicate target_id")
            root = links.get(key, key)
            if root != key:
                start, members = tracks[root]
                shapes = {m["shape"] for m in members + [item]
                          if m["shape"] in ("circle", "square", "triangle")}
                if now-start > 6000 or len(shapes) > 1:
                    root = key
            owners[key] = root
            tracks.setdefault(root, (now, []))[1].append(
                {k: item[k] for k in ("key", "quality", "shape")})
        prev, source, time = curr, group, now

    result = {}
    for root, (_, members) in tracks.items():
        token = hashlib.sha256(json.dumps(root).encode()).hexdigest()[:24]
        for rank, member in enumerate(sorted(members, key=lambda m: -m["quality"]), 1):
            result[member["key"]] = dict(track_id="trk_"+token, rank=rank,
                                         quality=member["quality"], track_size=len(members),
                                         reason="mutual_flow_appearance" if len(members) > 1
                                         else "singleton")
    return result
