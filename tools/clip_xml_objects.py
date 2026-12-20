"""Use source XML vehicle annotations as strong object evidence for RU/TH Clips.

The XML already contains tracking_id / kind / 3D center / dimensions / yaw. We
project the annotated 3D boxes into the aligned camera frame so the UI proof
boxes are grounded in the source annotation, not drawn as a generic point.
"""
import math
import numpy as np
import cv2
import clip_lidar_evidence

POLICY = "xml-object-evidence-v1"
KIND_MAP = {"car": "小车", "van": "大车", "truck": "大车", "bus": "公交车"}
MAX_TRACKS_PER_LABEL = 8


def _box(obj, cal, width, height):
    w, h = width, height
    if not w or not h:
        return None
    x, y, z = obj.get("position") or [0, 0, 0]
    if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)) or x <= 0:
        return None
    L, W, H = obj.get("length") or 0, obj.get("width") or 0, obj.get("height") or 0
    if L <= 0 or W <= 0 or H <= 0:
        return None
    yaw = obj.get("yaw") or 0.0
    c, s = math.cos(yaw), math.sin(yaw)
    corners = []
    for sx in (-.5, .5):
        for sy in (-.5, .5):
            for sz in (-.5, .5):
                dx, dy, dz = sx * L, sy * W, sz * H
                corners.append([x + dx * c - dy * s, y + dx * s + dy * c, z + dz])
    try:
        rv = np.asarray(cal["rvec"], dtype=np.float64).reshape(3, 1)
        tv = np.asarray(cal["tvec"], dtype=np.float64).reshape(3, 1)
        rotation, _ = cv2.Rodrigues(rv)
        camera_points = (rotation @ np.asarray(corners, dtype=np.float64).T) + tv
        if (camera_points[2] <= 0.1).any():
            return None
        uv, _ = cv2.projectPoints(
            np.asarray(corners, dtype=np.float64).reshape(-1, 1, 3),
            rv, tv,
            np.asarray(cal["K"], dtype=np.float64).reshape(3, 3),
            np.asarray(cal.get("distortion") or [0] * 8, dtype=np.float64))
    except Exception:
        return None
    uv = uv.reshape(-1, 2)
    if not np.isfinite(uv).all():
        return None
    x1, y1 = uv.min(axis=0)
    x2, y2 = uv.max(axis=0)
    if x2 <= 0 or y2 <= 0 or x1 >= w or y1 >= h:
        return None
    box = [max(0.0, min(1.0, x1 / w)), max(0.0, min(1.0, y1 / h)),
           max(0.0, min(1.0, x2 / w)), max(0.0, min(1.0, y2 / h))]
    if box[2] - box[0] < .002 or box[3] - box[1] < .002:
        return None
    # A close object can legitimately be large, but boxes occupying >12% of
    # the frame (or >65% of its height) are projection artifacts from a corner
    # crossing the camera near plane and look like empty boxes in the UI.
    if (box[2] - box[0]) > .45 or (box[3] - box[1]) > .60 or \
       (box[2] - box[0]) * (box[3] - box[1]) > .12:
        return None
    return box


def evidence(source, detection_frames=None):
    data = clip_lidar_evidence.read_lidar_evidence(source)
    frames = data.get("frames") or []
    # The detection stage records model-input size (e.g. 1280x720), while the
    # calibration/projected pixels are in the original source image space
    # (e.g. 1920x1080 for RU). Normalizing by detection width/height scales
    # XML boxes by 1.5x and makes them look like empty boxes off the object.
    sizes = {}
    tracks = {}
    for frame in frames:
        cal = frame["calibration"]
        for obj in frame.get("vehicles") or []:
            tid = obj.get("track_id")
            raw_kind = str(obj.get("kind") or "").strip().lower()
            label = KIND_MAP.get(raw_kind)
            if not tid or not label:
                continue
            # XML inVisible=0 are hidden/ghost tracks; do not turn them into labels.
            if str(obj.get("in_visible") or "1").strip().lower() in ("0", "false"):
                continue
            width, height = sizes.get(frame["index"], (None, None))
            if not width or not height:
                from PIL import Image
                with Image.open(frame["image"]) as probe:
                    width, height = probe.size
                sizes[frame["index"]] = (width, height)
            box = _box(obj, cal, width, height)
            if box is None:
                continue
            tr = tracks.setdefault(tid, {"frames": {}, "kinds": {}})
            fi = frame["index"]
            score = float(obj.get("certainty") or 1.0)
            if not math.isfinite(score) or score <= 0:
                score = 1.0
            score = max(0.0, min(1.0, score))
            old = tr["frames"].get(fi)
            if old is None or score > old.get("score", 0):
                tr["frames"][fi] = {"box": box, "score": score}
            tr["kinds"][raw_kind] = tr["kinds"].get(raw_kind, 0) + 1
    proof = {}
    for tid, tr in tracks.items():
        if not tr["frames"]:
            continue
        raw_kind = max(tr["kinds"], key=tr["kinds"].get)
        label = KIND_MAP[raw_kind]
        track_frames = sorted(tr["frames"])
        proof.setdefault(label, []).append(dict(
            track_id=tid, frames=track_frames,
            boxes=[tr["frames"][i]["box"] for i in track_frames],
            scores=[tr["frames"][i]["score"] for i in track_frames],
            max_conf=max(tr["frames"][i]["score"] for i in track_frames),
            class_votes={raw_kind: len(track_frames)},
            source="xml_annotation", method=POLICY))
    total_tracks = sum(len(v) for v in proof.values())
    proof = {label: sorted(tracks, key=lambda t: (-len(t["frames"]), -t["max_conf"]))[:MAX_TRACKS_PER_LABEL]
             for label, tracks in proof.items()}
    return dict(policy=POLICY, labels=sorted(proof), proof=proof, frames=len(frames),
                total_track_count=total_tracks,
                annotation_sources=[f.get("annotation") for f in frames if f.get("annotation")])


def merge_into_summary(summary, ev):
    if not ev or not ev.get("proof"):
        return summary
    confirmed = summary.setdefault("confirmed", {})
    labels = set(ev["proof"])
    confirmed["objects"] = sorted(set(confirmed.get("objects") or []) | labels)
    proof = summary.setdefault("proof", {}).setdefault("objects", {})
    for label, tracks in ev["proof"].items():
        proof.setdefault(label, []).extend(tracks)
    summary["xml_object_evidence"] = dict(
        policy=ev.get("policy"), labels=ev.get("labels"),
        track_count=ev.get("total_track_count", sum(len(v) for v in ev["proof"].values())),
        proof_tracks_stored=sum(len(v) for v in ev["proof"].values()),
        annotation_sources=ev.get("annotation_sources") or [])
    return summary
