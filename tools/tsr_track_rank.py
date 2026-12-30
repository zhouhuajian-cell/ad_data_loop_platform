"""Geometry-only, advisory TSR tracks. No file access, label propagation or suppression."""
import math
import re
from pathlib import PurePosixPath
from statistics import median
from typing import NamedTuple, Optional


class _Sign(NamedTuple):
    x: float
    y: float
    width: float
    height: float
    code: Optional[str]
    quality: float
    sharpness: Optional[float]


def _sign(hit, width, height):
    l, t, r, b = map(float, hit["box"])
    if not (math.isfinite(width) and math.isfinite(height)):
        raise ValueError("invalid frame size")
    if not (0 <= l < r <= width and 0 <= t < b <= height):
        raise ValueError("invalid TSR box")
    score = float(hit.get("score", 0))
    sharpness = float(hit["sharpness"]) if hit.get("sharpness") is not None else None
    if not 0 <= score <= 1 or (sharpness is not None and
                               (sharpness < 0 or not math.isfinite(sharpness))):
        raise ValueError("invalid TSR quality")
    code = hit.get("fine_code")
    if code in ("Other", "OTHER", "Hard_recog"):
        code = None
    # Prefer an unclipped, larger crop, using detector score as a secondary cue.
    quality = min(r-l, b-t) * (.5 + .5*score)
    if min(l, t, width-r, height-b) <= 1:
        quality *= .5
    return _Sign((l+r)/2, (t+b)/2, r-l, b-t, code, quality, sharpness)


def _sequence(row):
    """Versioned video frame, frame_timestamp_camera image, or numbered image."""
    path = str(row["path"]).replace(chr(92), "/")
    video = re.fullmatch(r"(.+/\.ad-ref-v1/[^/]+)/(\d+)/[^/]+", path)
    if video:
        return video[1], int(video[2]), 12
    p = PurePosixPath(path)
    stamped = re.fullmatch(r"(\d+)_(\d{13})(_.+)", p.name)
    if stamped:
        return (p.parent, stamped[3]), int(stamped[2]), 500
    if row.get("timestamp_ns") is not None:
        return (p.parent, "timestamp_ns"), int(row["timestamp_ns"]), 500000000
    numbered = re.fullmatch(r"(.*?)(\d+)", p.stem)
    if numbered:
        return (p.parent, numbered[1], p.suffix), int(numbered[2]), 12
    return None, 0, 0


def _pairs(previous, current):
    # Only immediate neighbours compete. A missing frame ends all affected tracks.
    if len(previous)*len(current) > 1024:
        # Dense detections are too ambiguous for geometry alone.
        return {}
    proposals = []
    for i, a in enumerate(previous):
        for j, b in enumerate(current):
            if a.code and b.code and a.code != b.code:
                continue
            dw, dh = math.log(b.width / a.width), math.log(b.height / a.height)
            if max(abs(dw), abs(dh)) > .44 or abs(dw-dh) > .32:
                continue
            dx, dy = b.x-a.x, b.y-a.y
            distance = math.hypot(2*dx/(b.width+a.width), 2*dy/(b.height+a.height))
            if distance <= 2.35:
                proposals.append((i, j, dx, dy, distance, (dw+dh)/2))
    left, right = {}, {}
    for i, j, dx, dy, distance, growth in proposals:
        cost = distance + .5*abs(growth)
        if distance > .65:
            # A lone large jump is unsafe. Require a neighbouring sign with
            # a similar motion and scale change, e.g. two signs on one pole.
            size = min(previous[i].width, previous[i].height)
            residual = min((math.hypot(dx-u, dy-v)/size + abs(growth-g)
                            for k, m, u, v, _, g in proposals
                            if i != k and j != m and
                            math.hypot(previous[k].x-previous[i].x,
                                       previous[k].y-previous[i].y) <= 4*size),
                           default=math.inf)
            if residual > .6:
                continue
            cost += residual
        left.setdefault(i, []).append((cost,j))
        right.setdefault(j, []).append((cost,i))

    def clear_best(candidates):
        winners = {}
        for index, options in candidates.items():
            options.sort()
            if len(options)==1 or options[1][0]-options[0][0] >= .20:
                winners[index] = options[0][1]
        return winners

    forward, backward = clear_best(left), clear_best(right)
    return {j:i for j,i in backward.items() if forward.get(i)==j}


def _best(members):
    # Compare sharpness only if every candidate was measured by the caller.
    values = [sign.sharpness for _, sign in members]
    center = median(values) if None not in values else None

    def quality(entry):
        sign = entry[1]
        if not center:
            return sign.quality
        return sign.quality * min(1.25, max(.4, math.sqrt(sign.sharpness / center)))

    return max(members, key=quality)[0]


def rank_tracks(rows):
    """Rank ordered frame_screen rows. Positions are zero-based in the original input.

    Each hit occurs once in members and remains available to the caller. best is
    advisory. Rows with no reliable frame sequence get independent tracks.
    """
    previous, active = [], {}
    tracks, known = [], []
    last, direction = None, 0
    count = 0
    for row_index, row in enumerate(rows):
        width, height = row["width"], row["height"]
        source, stamp, limit = _sequence(row)
        key = source, width, height
        current = [_sign(h, width, height) for h in row["hits"]]
        delta = stamp-last[1] if last and key==last[0] else 0
        links = {}
        if 0 < abs(delta) <= limit and direction*delta >= 0:
            links = _pairs(previous, current)
            direction = delta
        else:
            direction = 0
        updated = {}
        for j, sign in enumerate(current):
            track = active.get(links.get(j))
            if track is None or (sign.code and known[track] and sign.code != known[track]):
                track = len(tracks)
                tracks.append([])
                known.append(None)
            updated[j] = track
            known[track] = known[track] or sign.code
            tracks[track].append((dict(row_index=row_index, hit_index=j), sign))
        previous, active, last = current, updated, (key, stamp)
        count += len(current)
    return dict(version="tsr-track-rank-v1", box_count=count, tracks=[
        dict(track_id=i, members=[m for m,_ in entries], best=_best(entries))
        for i,entries in enumerate(tracks)])

def annotate_tracks(rows):
    """Store stable track membership on each hit before the table is sorted by score."""
    plan = rank_tracks(rows)
    multi = 0
    for track in plan["tracks"]:
        count = len(track["members"])
        multi += int(count > 1)
        for pos in track["members"]:
            hit = rows[pos["row_index"]]["hits"][pos["hit_index"]]
            hit["tsr_track"] = dict(id=track["track_id"], count=count, best=pos==track["best"])
    return dict(version=plan["version"], tracks=len(plan["tracks"]), linked=multi,
                boxes=plan["box_count"], suggested_frames=sum(
                    any(h["tsr_track"]["count"]>1 and h["tsr_track"]["best"] for h in r["hits"])
                    for r in rows))
