#!/usr/bin/env python3
"""Observed-only lane/track event rules (pilot prototype).

Reads the existing per-frame evidence (YOLO object tracks) and runs Mask2Former's
"lane marking - general" semantic mask to measure each tracked vehicle's signed
pixel distance to the nearest lane marking at its ground-contact row.

Rules (all output is a review candidate; never verified, never writes clips.db):
  * 车辆压线   : |foot_x - lane_x| <= 5 px for >= 3 consecutive lane-bearing frames
  * 车辆向左/右变道 : signed distance to the same lane marking flips sign smoothly
                      (>= 8 px on both sides, line movement <= 8 px/frame, >= 2 points each side)

CLI:
  python clip_event_rules.py --sample /data/avsynth/state/clip_flow/pilot/sample.json \
      --out /data/avsynth/state/clip_flow/pilot/event_rules_pilot
"""
import argparse
import json
import os
import sqlite3
import sys
import time
import zlib
from pathlib import Path

POLICY = "clip-events-lane-track-observed-v1"
ROOT = Path(os.environ.get("CLIP_FLOW_DIR", "/data/avsynth/state/clip_flow"))
DB = ROOT / "clips.db"

# Thresholds are deliberately conservative for the first prototype.
THRESHOLDS = dict(
    min_track_len=6,
    min_lane_observations=5,
    straddle_px=5.0,
    straddle_consecutive=3,
    cross_min_px=8.0,
    line_max_speed_px=8.0,
    foot_x_min=70.0,
    foot_x_max=570.0,
    lane_width_min=2,
    lane_search_px=160.0,
)


def lane_runs(lane_mask, y):
    """Centres of lane-marking runs in a horizontal band around row y (640x360 mask)."""
    import numpy as np
    h = lane_mask.shape[0]
    ya, yb = max(0, int(y) - 2), min(h, int(y) + 3)
    col = lane_mask[ya:yb].mean(axis=0) > .2
    xs = np.flatnonzero(col)
    if len(xs) == 0:
        return []
    chunks = np.split(xs, np.flatnonzero(np.diff(xs) > 4) + 1)
    return [(float(ch.mean()), int(len(ch))) for ch in chunks if len(ch) >= THRESHOLDS["lane_width_min"]]


def lane_sequence(track, lane_masks):
    """Per-track signed distance to the nearest lane marking at the foot row.

    All coordinates are in the Mask2Former 640x360 frame. Bounding boxes in the
    stored evidence are normalised [x1,y1,x2,y2] relative to the same frame.
    """
    seq = []
    for d in track:
        fi = d["frame"]
        bx = d["box"]
        cx = (bx[0] + bx[2]) / 2 * 640
        yy = bx[3] * 360
        if not (THRESHOLDS["foot_x_min"] < cx < THRESHOLDS["foot_x_max"]):
            continue
        yb = int(round(min(350, max(120, yy + 4))))
        runs = lane_runs(lane_masks[fi], yb)
        cand = [(abs(cx - c0), c0, w0) for c0, w0 in runs if abs(cx - c0) <= THRESHOLDS["lane_search_px"]]
        if not cand:
            continue
        dist, c0, w0 = min(cand)
        seq.append(dict(frame=fi, cx=round(cx, 1), foot_y=round(yy, 1), band_y=yb,
                        line_x=round(c0, 1), line_width=w0, d=round(cx - c0, 1)))
    return seq


def rule_candidates(seq, track_label, track_length):
    """Return candidate labels for one track's lane-distance sequence."""
    if len(seq) < THRESHOLDS["min_lane_observations"]:
        return []
    T = THRESHOLDS
    out = []

    # 1) smooth sign flip -> lane change candidate (require context on both sides)
    crossing = None
    for i in range(1, len(seq)):
        a, b = seq[i - 1], seq[i]
        dfi = b["frame"] - a["frame"]
        if dfi > 4 or dfi <= 0:
            continue
        if abs(b["line_x"] - a["line_x"]) > T["line_max_speed_px"] * dfi:
            continue
        if a["d"] * b["d"] >= 0:
            continue
        if min(abs(a["d"]), abs(b["d"])) < T["cross_min_px"]:
            continue
        before = sum(1 for x in seq[:i] if x["d"] * a["d"] > 0)
        after = sum(1 for x in seq[i:] if x["d"] * b["d"] > 0)
        if before < 2 or after < 2:
            continue
        crossing = dict(index=i, before=a, after=b, before_sign=1 if a["d"] > 0 else -1,
                        after_sign=1 if b["d"] > 0 else -1)
        break
    if crossing:
        label = "车辆向左变道" if crossing["after"]["cx"] < crossing["before"]["cx"] else "车辆向右变道"
        out.append(dict(dim="events", label=label, status="observed", verified=False,
                        rule="lane_marking_sign_flip", proof=dict(
                            track_label=track_label, track_length=track_length,
                            crossing=crossing, sequence=seq)))
        return out

    # 2) stable straddle: >= N consecutive lane-bearing frames within +/-5 px of the line
    run = []
    best = []
    for s in seq:
        if abs(s["d"]) <= T["straddle_px"]:
            if run:
                prev = run[-1]
                dfi = s["frame"] - prev["frame"]
                if dfi > 2 or abs(s["line_x"] - prev["line_x"]) > T["line_max_speed_px"] * max(1, dfi):
                    run = []
            run.append(s)
            if len(run) > len(best):
                best = list(run)
        else:
            run = []
    if len(best) >= T["straddle_consecutive"]:
        out.append(dict(dim="events", label="车辆压线", status="observed", verified=False,
                        rule="lane_marking_straddle", proof=dict(
                            track_label=track_label, track_length=track_length,
                            straddle_sequence=best, sequence=seq)))
    return out


def analyze_clip(evidence, road_verifier, lane_id):
    import clip_evidence as E
    frames = evidence["frames"]
    imgs = [E.read_matching_frame(f) for f in frames]
    masks = road_verifier.semantic_masks(imgs)
    lane_masks = [m == lane_id for m in masks]
    total_lane = int(sum(int(x.sum()) for x in lane_masks))
    tracks = E.tracks(frames, E.object_detections)
    considered = 0
    out = []
    for ti, tr in enumerate(tracks):
        lab = E.track_label(tr)
        if lab not in ("小车", "大车", "公交车") or len(tr) < THRESHOLDS["min_track_len"]:
            continue
        considered += 1
        seq = lane_sequence(tr, lane_masks)
        for cand in rule_candidates(seq, lab, len(tr)):
            cand.setdefault("proof", {})["track_index"] = ti
            cand["proof"]["track_span_frames"] = [tr[0]["frame"], tr[-1]["frame"]]
            out.append(cand)
    return dict(frame_count=len(frames), lane_pixels_total=total_lane,
                vehicle_tracks_considered=considered, candidates=out,
                lane_mask_id=lane_id, policy=POLICY, thresholds=THRESHOLDS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", default=str(ROOT / "pilot" / "sample.json"))
    ap.add_argument("--out", default=str(ROOT / "pilot" / "event_rules_pilot"))
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, "/opt/ue5_synth/tools")
    import clip_evidence as E
    sample = json.loads(Path(args.sample).read_text(encoding="utf-8"))
    clips = sample["clips"]
    if args.limit:
        clips = clips[:args.limit]
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=20)
    con.row_factory = sqlite3.Row
    t0 = time.time()
    rv = E.RoadVerifier()
    ids = {str(v).lower(): int(k) for k, v in rv.names.items()}
    lane_id = ids["lane marking - general"]
    report = dict(policy=POLICY, created=time.time(), model="Mask2Former mapillary lane marking - general + existing YOLOv8 tracks",
                  thresholds=THRESHOLDS, clips=[])
    for idx, item in enumerate(clips, 1):
        uid = item["id"]
        row = con.execute("SELECT evidence,confirmed FROM evidence_records WHERE id=? AND source_hash=?", (uid, item["src_hash"])).fetchone()
        det = json.loads(zlib.decompress(row[0]))["detection"]
        res = analyze_clip(det, rv, lane_id)
        res.update(dict(clip_id=uid, project=item.get("project"), name=item.get("name"), n=item.get("n")))
        report["clips"].append(res)
        print("#%02d" % idx, uid[:12], "lane_px", res["lane_pixels_total"], "veh_tracks", res["vehicle_tracks_considered"],
              "candidates", [c["label"] for c in res["candidates"]], flush=True)
        del det
    report["finished"] = time.time()
    report["seconds"] = round(time.time() - t0, 1)
    (outdir / "event_rules_candidates.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("TOTAL candidates", sum(len(c["candidates"]) for c in report["clips"]), "seconds", report["seconds"], flush=True)


if __name__ == "__main__":
    main()
