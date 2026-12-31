"""Pure-CPU sparse optical-flow ego-motion compensation for uncalibrated camera clips.

Runs in ~10-15 ms per candidate clip on 320x180 grayscale thumbnails without touching GPU
or triggering perception_hub 60-second model-switch cooldowns.
"""
import math
import cv2
import numpy as np

if __package__:
    from . import clip_evidence as ce
else:
    import clip_evidence as ce

W_SMALL, H_SMALL = 320, 180


def _gray_frame(frame):
    if not frame.get("readable") or not frame.get("source_sha256"):
        return None
    try:
        bgr = ce.read_matching_frame(frame)
    except Exception:
        return None
    if bgr is None or bgr.ndim != 3 or min(bgr.shape[:2]) < 16:
        return None
    small = cv2.resize(bgr, (W_SMALL, H_SMALL), interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)


def _bg_mask(clip, frame_idx, y_min, y_max):
    mask = np.zeros((H_SMALL, W_SMALL), dtype=np.uint8)
    r0 = max(0, min(H_SMALL, int(round(y_min * H_SMALL))))
    r1 = max(r0 + 1, min(H_SMALL, int(round(y_max * H_SMALL))))
    mask[r0:r1, :] = 255
    for track in clip.get("tracks", []):
        for d in track:
            if d["frame"] != frame_idx:
                continue
            l, t, r, b = d["box"]
            x0 = max(0, int(math.floor((l - 0.02) * W_SMALL)))
            x1 = min(W_SMALL, int(math.ceil((r + 0.02) * W_SMALL)))
            y0 = max(0, int(math.floor((t - 0.02) * H_SMALL)))
            y1 = min(H_SMALL, int(math.ceil((b + 0.02) * H_SMALL)))
            mask[y0:y1, x0:x1] = 0
    return mask


def _track_shift(g0, g1, mask):
    pts0 = cv2.goodFeaturesToTrack(g0, maxCorners=72, qualityLevel=0.02, minDistance=7, mask=mask)
    if pts0 is None or len(pts0) < 8:
        return None
    pts1, st, _ = cv2.calcOpticalFlowPyrLK(
        g0, g1, pts0, None, winSize=(15, 15), maxLevel=2,
        criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 15, 0.03),
    )
    if pts1 is None or st is None:
        return None
    good = st.ravel() == 1
    if int(good.sum()) < 8:
        return None
    p0 = pts0[good].reshape(-1, 2)
    p1 = pts1[good].reshape(-1, 2)
    # Backward check to reject mismatched corners
    p0_back, st_b, _ = cv2.calcOpticalFlowPyrLK(
        g1, g0, p1.reshape(-1, 1, 2), None, winSize=(15, 15), maxLevel=2,
        criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 15, 0.03),
    )
    if p0_back is not None and st_b is not None:
        fb_ok = (st_b.ravel() == 1) & (np.hypot(p0[:, 0] - p0_back.reshape(-1, 2)[:, 0],
                                                p0[:, 1] - p0_back.reshape(-1, 2)[:, 1]) <= 1.8)
        if int(fb_ok.sum()) >= 6:
            p0, p1 = p0[fb_ok], p1[fb_ok]
    return p0, p1


def verify_camera_crossing(clip, track_ids, frames):
    """Subtract camera yaw background optical flow from 2D pedestrian lateral displacement."""
    if len(frames) < 3:
        return True
    f_a, f_m, f_b = frames[0], frames[len(frames) // 2], frames[-1]
    frames_meta = clip["frames"]
    g_a = _gray_frame(frames_meta[f_a])
    g_m = _gray_frame(frames_meta[f_m])
    g_b = _gray_frame(frames_meta[f_b])
    if g_a is None or g_m is None or g_b is None:
        return True

    bg_dx = 0.0
    valid_steps = 0
    for (i0, im0), (i1, im1) in (((f_a, g_a), (f_m, g_m)), ((f_m, g_m), (f_b, g_b))):
        pair = _track_shift(im0, im1, _bg_mask(clip, i0, 0.10, 0.48))
        if pair is None:
            continue
        p0, p1 = pair
        dxs = (p1[:, 0] - p0[:, 0]) / float(W_SMALL)
        bg_dx += float(np.median(dxs))
        valid_steps += 1
    if valid_steps < 2:
        return True

    for tid in track_ids:
        if tid >= len(clip["tracks"]):
            continue
        dets = {d["frame"]: d for d in clip["tracks"][tid] if f_a <= d["frame"] <= f_b}
        if len(dets) < 2:
            continue
        ordered = [dets[k] for k in sorted(dets)]
        cx_first = (ordered[0]["box"][0] + ordered[0]["box"][2]) / 2.0
        cx_last = (ordered[-1]["box"][0] + ordered[-1]["box"][2]) / 2.0
        # Scale background yaw shift proportionally to the track's span within [f_a, f_b]
        span_frac = max(0.35, (ordered[-1]["frame"] - ordered[0]["frame"]) / max(1.0, float(f_b - f_a)))
        net_dx = abs((cx_last - cx_first) - bg_dx * span_frac)
        # Also require the pedestrian to enter or touch the driving corridor, not stay at extreme image margin
        in_corridor = any(0.20 <= (d["box"][0] + d["box"][2]) / 2.0 <= 0.80 and d["box"][3] >= 0.44 for d in ordered)
        if net_dx >= 0.036 and in_corridor:
            return True
    return False


def verify_camera_congestion(clip, frame_groups, frames):
    """Reject open free-flowing highways and tiny horizon cars on pure-camera clips."""
    # 1. Require genuine near/mid-range vehicles inside central driving lanes, not tiny distant dots or side-parked cars.
    dense_lane_frames = 0
    for i in frames:
        items = frame_groups.get(i, ())
        in_lane = [
            d for _, d in items
            if 0.22 <= (d["box"][0] + d["box"][2]) / 2.0 <= 0.78 and d["box"][3] >= 0.44
        ]
        has_near_lead = any(
            (d["box"][3] - d["box"][1]) >= 0.075 or (d["box"][2] - d["box"][0]) >= 0.068
            for d in in_lane
        )
        if len(in_lane) >= 3 and has_near_lead:
            dense_lane_frames += 1
    if dense_lane_frames < 2:
        return False

    # 2. Estimate ego forward cruising speed from peripheral road/background radial optical expansion.
    if len(frames) < 3:
        return True
    times = clip.get("times")
    # Pick two frames ~0.4-0.8s apart (or 4-8 frames apart when timestamps are absent)
    step = min(len(frames) - 1, 5)
    pairs_idx = [(frames[0], frames[step])]
    if len(frames) > step + 2:
        pairs_idx.append((frames[-1 - step], frames[-1]))

    radial_rates = []
    for i0, i1 in pairs_idx:
        if i1 <= i0:
            continue
        dt = (times[i1] - times[i0]) if (times and i1 < len(times) and times[i1] > times[i0]) else (0.1 * (i1 - i0))
        if not (0.08 <= dt <= 2.5):
            continue
        g0 = _gray_frame(clip["frames"][i0])
        g1 = _gray_frame(clip["frames"][i1])
        if g0 is None or g1 is None:
            continue
        # Subtract upper-horizon yaw first so camera turning isn't mistaken for forward speed
        yaw_px = 0.0
        bg_pair = _track_shift(g0, g1, _bg_mask(clip, i0, 0.10, 0.42))
        if bg_pair is not None:
            yaw_px = float(np.median(bg_pair[1][:, 0] - bg_pair[0][:, 0]))

        road_pair = _track_shift(g0, g1, _bg_mask(clip, i0, 0.48, 0.86))
        if road_pair is None:
            continue
        p0, p1 = road_pair
        # Keep peripheral points (outside central deadzone) where forward motion produces clear outward radial flow
        vx = (p1[:, 0] - p0[:, 0]) - yaw_px
        vy = p1[:, 1] - p0[:, 1]
        rx = p0[:, 0] - (W_SMALL * 0.5)
        ry = p0[:, 1] - (H_SMALL * 0.42)
        rn = np.hypot(rx, ry)
        periph = rn >= (W_SMALL * 0.14)
        if int(periph.sum()) < 6:
            continue
        # Outward radial projection along ray from vanishing point (0.5*W, 0.42*H)
        radial_out = (vx[periph] * rx[periph] + vy[periph] * ry[periph]) / np.maximum(rn[periph], 1.0)
        rate = float(np.median(radial_out)) / float(W_SMALL) / dt
        radial_rates.append(rate)

    # Cruising highways (> ~30-35 km/h) exhibit strong positive outward radial flow (> 0.115 screen-widths/s).
    if radial_rates and min(radial_rates) > 0.115:
        return False

    # 3. Consecutive-frame Sobel-X lane-marking / roadside perspective downward slip check
    persp_slips = []
    for base_pos in (0, len(frames) // 3, (2 * len(frames)) // 3):
        if base_pos + 1 >= len(frames):
            continue
        i0, i1 = frames[base_pos], frames[base_pos + 1]
        if i1 - i0 > 2:
            continue
        g0 = _gray_frame(clip["frames"][i0])
        g1 = _gray_frame(clip["frames"][i1])
        if g0 is None or g1 is None:
            continue
        mask = _bg_mask(clip, i0, 0.52, 0.90)
        for d_tr in clip.get("tracks", ()):
            for d in d_tr:
                if d["frame"] == i1:
                    l, t, r, b = d["box"]
                    mask[max(0, int(t * H_SMALL - 3)):min(H_SMALL, int(b * H_SMALL + 3)),
                         max(0, int(l * W_SMALL - 3)):min(W_SMALL, int(r * W_SMALL + 3))] = 0
        gx = np.abs(cv2.Sobel(g0, cv2.CV_32F, 1, 0, ksize=3))
        band = gx[int(0.52 * H_SMALL):int(0.90 * H_SMALL), :]
        if band.size == 0:
            continue
        thr = max(18.0, float(np.percentile(band, 82)))
        edge_mask = np.where((mask > 0) & (gx >= thr), np.uint8(255), np.uint8(0))
        pair = _track_shift(g0, g1, edge_mask)
        if pair is None:
            continue
        p0, p1 = pair
        vy = (p1[:, 1] - p0[:, 1]) / float(H_SMALL)
        yn = np.maximum(0.08, (p0[:, 1] / float(H_SMALL)) - 0.40)
        dt_step = (times[i1] - times[i0]) if (times and i1 < len(times) and times[i1] > times[i0]) else (0.1 * (i1 - i0))
        if 0.04 <= dt_step <= 1.2:
            persp_slips.append(float(np.median(vy / yn)) / dt_step)
    if len(persp_slips) >= 2 and float(np.median(persp_slips)) > 0.36:
        return False
    return True


def brake_lamp_score(clip, frame_idx, box):
    """Estimate bilateral red tail-lamp coverage inside rear vehicle ROI on CPU."""
    if frame_idx >= len(clip.get("frames", ())):
        return 0.0
    frame = clip["frames"][frame_idx]
    if not frame.get("readable") or not frame.get("source_sha256"):
        return 0.0
    try:
        bgr = ce.read_matching_frame(frame)
    except Exception:
        return 0.0
    if bgr is None or bgr.ndim != 3:
        return 0.0
    h, w = bgr.shape[:2]
    l, t, r, b = box
    x0 = max(0, min(w - 2, int(round(l * w))))
    x1 = max(x0 + 2, min(w, int(round(r * w))))
    y0 = max(0, min(h - 2, int(round((t + 0.25 * (b - t)) * h))))
    y1 = max(y0 + 2, min(h, int(round((t + 0.82 * (b - t)) * h))))
    roi = bgr[y0:y1, x0:x1]
    if roi.size < 36:
        return 0.0
    b_ch = roi[:, :, 0].astype(np.float32)
    g_ch = roi[:, :, 1].astype(np.float32)
    r_ch = roi[:, :, 2].astype(np.float32)
    # Saturated red on both sides, not a bright yellow panel or a single reflector.
    glow = (r_ch >= 170) & (r_ch-b_ch >= 60) & (r_ch-g_ch >= 50)
    w=glow.shape[1]
    if w<14:
        return 0.0
    left=glow[:,:int(w*.38)]
    right=glow[:,int(w*.62):]
    return float(min(left.mean(),right.mean()))
