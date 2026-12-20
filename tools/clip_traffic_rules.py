#!/usr/bin/env python3
"""Observed-only queue / congestion / overtaking rules (pilot prototype).

Uses only existing evidence: object tracks from clip_evidence.tracks() and
dense Farneback optical flow on consecutive evidence frames (640x360).

All output is a review candidate; never verified; never writes clips.db.

Rules
  * 排队等待 : >=3 consecutive frames with median optical-flow magnitude <= 1.0 px
               and >=3 vehicles in the front region (centre x 0.2..0.8, bottom y>0.3)
  * 拥堵缓行 : >=3 consecutive frames with flow magnitude <= 3.0 px and >=5 vehicles
               in the same front region
  * 车辆超车 : a vehicle track (len>=6) shrinks to <=0.60x its box height within
               3..15 frames, moves upward (bottom y decreases >=0.03) and toward
               the image centre (|cx-0.5| decreases >=0.02); start box height >=0.12

The optical-flow magnitude is a speed PROXY, not a calibrated speed. Thresholds
are first-pass heuristics for human review, not validated accuracy figures.
"""
import argparse
import json
import os
import sqlite3
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(os.environ.get("CLIP_FLOW_DIR", "/data/avsynth/state/clip_flow"))
DB = ROOT / "clips.db"
POLICY = "clip-traffic-rules-observed-v1"
THRESHOLDS = dict(
    flow_calc_size=[640, 360],
    flow_roi_y=[54, 324],
    queue_flow_max=1.0,
    queue_min_vehicles=3,
    queue_min_run=3,
    congestion_flow_max=3.0,
    congestion_min_vehicles=5,
    congestion_min_run=3,
    front_x=[0.2, 0.8],
    front_bottom_min=0.3,
    overtake_min_track_len=6,
    overtake_min_seconds=3,
    overtake_max_seconds=15,
    overtake_height_ratio_max=0.60,
    overtake_min_start_height=0.12,
    overtake_min_start_bottom=0.72,
    overtake_min_upward=0.03,
    overtake_min_toward_centre=0.02,
)
VEHICLES = ("小车", "大车", "公交车")


def runs(flags):
    """Return [(start,end_exclusive)] of consecutive True values."""
    out, start = [], None
    for i, v in enumerate(flags + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            out.append((start, i))
            start = None
    return out


def traffic_features(evidence):
    """Optical-flow speed proxy per frame and front vehicle counts."""
    import cv2
    import numpy as np
    import clip_evidence as E
    frames = evidence["frames"]
    n = len(frames)
    counts = []
    for f in frames:
        c = 0
        for d in E.object_detections(f):
            if d["label"] not in VEHICLES:
                continue
            cx = (d["box"][0] + d["box"][2]) / 2
            if THRESHOLDS["front_x"][0] < cx < THRESHOLDS["front_x"][1] and d["box"][3] > THRESHOLDS["front_bottom_min"]:
                c += 1
        counts.append(c)
    grays = []
    for f in frames:
        img = E.read_matching_frame(f)
        img = cv2.resize(img, tuple(THRESHOLDS["flow_calc_size"]), interpolation=cv2.INTER_AREA)
        grays.append(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    y0, y1 = THRESHOLDS["flow_roi_y"]
    flows_raw = []
    for a, b in zip(grays, grays[1:]):
        flow = cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 3, 15, 3, 5, 1.2, 0)
        mag = np.hypot(flow[..., 0], flow[..., 1])[y0:y1, :]
        flows_raw.append(round(float(np.median(mag)), 2))
    # per-frame metric: mean of adjacent pair magnitudes (use the only pair at the ends)
    fm = []
    for i in range(n):
        if n == 1:
            fm.append(0.0)
        elif i == 0:
            fm.append(flows_raw[0])
        elif i == n - 1:
            fm.append(flows_raw[-1])
        else:
            fm.append(round((flows_raw[i - 1] + flows_raw[i]) / 2, 2))
    return counts, fm, flows_raw


def queue_congestion(evidence, counts, flow_metric):
    n = len(counts)
    out = []
    # rolling majority smoothing of vehicle counts is NOT applied; use raw counts.
    def add_grouped(label, flags, minrun, rule, flow_max, min_vehicles, description):
        groups = [(a, b) for a, b in runs(flags) if b - a >= minrun]
        if not groups:
            return
        frames = sorted(set(i for a, b in groups for i in range(a, b)))
        out.append(dict(dim="events", label=label, status="observed", verified=False, rule=rule,
                        proof=dict(frames=frames, segments=[[a, b] for a, b in groups],
                                   flow={str(i): flow_metric[i] for i in frames},
                                   vehicle_count={str(i): counts[i] for i in frames},
                                   flow_threshold=flow_max, min_vehicles=min_vehicles,
                                   description=description)))
    q_flags = [flow_metric[i] <= THRESHOLDS["queue_flow_max"] and counts[i] >= THRESHOLDS["queue_min_vehicles"] for i in range(n)]
    add_grouped("排队等待", q_flags, THRESHOLDS["queue_min_run"], "low_flow_dense_queue",
                THRESHOLDS["queue_flow_max"], THRESHOLDS["queue_min_vehicles"], "光流速度代理 ≤1.0px 且前方车辆≥3 连续≥3帧")
    c_flags = [flow_metric[i] <= THRESHOLDS["congestion_flow_max"] and counts[i] >= THRESHOLDS["congestion_min_vehicles"] for i in range(n)]
    add_grouped("拥堵缓行", c_flags, THRESHOLDS["congestion_min_run"], "slow_flow_dense_traffic",
                THRESHOLDS["congestion_flow_max"], THRESHOLDS["congestion_min_vehicles"], "光流速度代理 ≤3.0px 且前方车辆≥5 连续≥3帧")
    return out


def overtaking(evidence, frame_timestamps=None):
    import clip_evidence as E
    ts = E.tracks(evidence["frames"], E.object_detections)
    out = []
    for ti, tr in enumerate(ts):
        lab = E.track_label(tr)
        if lab not in VEHICLES or len(tr) < THRESHOLDS["overtake_min_track_len"]:
            continue
        hs = [d["box"][3] - d["box"][1] for d in tr]
        cxs = [(d["box"][0] + d["box"][2]) / 2 for d in tr]
        bys = [d["box"][3] for d in tr]
        best = None
        if not frame_timestamps or len(frame_timestamps) != len(evidence['frames']):
            continue
        for a in range(len(tr)):
            for b in range(a + THRESHOLDS["overtake_min_seconds"], min(len(tr), a + 30)):
                start, end = tr[a]['frame'], tr[b]['frame']
                try:
                    elapsed = float(frame_timestamps[end]) - float(frame_timestamps[start])
                except (IndexError, TypeError, ValueError):
                    continue
                if not THRESHOLDS["overtake_min_seconds"] <= elapsed <= THRESHOLDS["overtake_max_seconds"]:
                    continue
                if hs[a] < THRESHOLDS["overtake_min_start_height"]:
                    continue
                # Manual review of the 7 first-pass candidates: true-looking overtakes all start
                # with the vehicle large in the near field (bottom y >= 0.72); the other four
                # were cars already ahead / crossing / turning (start bottom 0.58..0.63).
                if bys[a] < THRESHOLDS["overtake_min_start_bottom"]:
                    continue
                ratio = hs[b] / max(hs[a], 1e-6)
                upward = bys[a] - bys[b]
                toward = abs(cxs[a] - 0.5) - abs(cxs[b] - 0.5)
                if ratio > THRESHOLDS["overtake_height_ratio_max"]:
                    continue
                if upward < THRESHOLDS["overtake_min_upward"] or toward < THRESHOLDS["overtake_min_toward_centre"]:
                    continue
                if best is None or ratio < best[0]:
                    best = (round(ratio, 3), a, b)
        if best is None:
            continue
        ratio, a, b = best
        window = tr[a:b + 1]
        out.append(dict(dim="events", label="车辆超车", status="observed", verified=False,
                        rule="shrink_upward_toward_centre",
                        proof=dict(track_index=ti, track_label=lab, track_length=len(tr),
                                   start_frame=tr[a]["frame"], end_frame=tr[b]["frame"],
                                   elapsed_seconds=round(float(frame_timestamps[tr[b]['frame']])-float(frame_timestamps[tr[a]['frame']]),3),
                                   height_ratio=ratio,
                                   start_cx=round(cxs[a], 3), end_cx=round(cxs[b], 3),
                                   start_bottom=round(bys[a], 3), end_bottom=round(bys[b], 3),
                                   start_height=round(hs[a], 3), end_height=round(hs[b], 3),
                                   toward_centre=round(abs(cxs[a] - 0.5) - abs(cxs[b] - 0.5), 3),
                                   frames=[d["frame"] for d in window],
                                   boxes=[[round(v, 4) for v in d["box"]] for d in window],
                                   heights=[round(h, 3) for h in hs[a:b + 1]],
                                   description="侧后方大框驶到前方并缩小，疑似该车超越自车")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sample", default=str(ROOT / "pilot" / "sample.json"))
    ap.add_argument("--out", default=str(ROOT / "pilot" / "traffic_rules_pilot"))
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, "/opt/ue5_synth/tools")
    import clip_evidence as E
    sample = json.loads(Path(args.sample).read_text(encoding="utf-8"))
    clips = sample["clips"][: args.limit or None]
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=20)
    t0 = time.time()
    report = dict(policy=POLICY, created=t0, thresholds=THRESHOLDS,
                  note="Optical-flow magnitude is a speed proxy, not calibrated speed; all labels are observed candidates only.", clips=[])
    for idx, item in enumerate(clips, 1):
        ev = con.execute("SELECT evidence FROM evidence_records WHERE id=? AND source_hash=?", (item["id"], item["src_hash"])).fetchone()
        if not ev:
            continue
        evidence = json.loads(zlib.decompress(ev[0]))["detection"]
        counts, flow_metric, flows_raw = traffic_features(evidence)
        qc = queue_congestion(evidence, counts, flow_metric)
        ot = overtaking(evidence)
        obs = qc + ot
        report["clips"].append(dict(clip_id=item["id"], project=item.get("project"), name=item.get("name"), n=item.get("n"),
                                    flow_metric=flow_metric, flows_raw=flows_raw, vehicle_counts=counts,
                                    observations=obs))
        print("#%02d" % idx, item["id"][:12], "flow(min/avg/max)", min(flow_metric), round(sum(flow_metric) / len(flow_metric), 2), max(flow_metric),
              "veh(avg/max)", round(sum(counts) / len(counts), 1), max(counts), "=>", [o["label"] for o in obs], flush=True)
        del evidence, counts, flow_metric, flows_raw, qc, ot, obs
    report["seconds"] = round(time.time() - t0, 1)
    report["finished"] = time.time()
    (out_dir / "traffic_rules_candidates.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("TOTAL", sum(len(c["observations"]) for c in report["clips"]), "observations;", report["seconds"], "s", flush=True)


if __name__ == "__main__":
    main()
