"""Run dedicated /opt/ad_mining/tsr_sign.pt YOLO detector on a zero-copy clean pool manifest."""
import argparse
import json
import os
import sys
import time

MODEL_CANDIDATES = [
    "/opt/ad_mining/tsr_sign.pt",
    "/opt/ad_mining/traffic-signs.pt",
]


def _write_atomic(path, payload):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--filter-empty", action="store_true")
    args = ap.parse_args()

    mp = args.manifest
    if not os.path.isfile(mp):
        print("manifest not found:", mp, file=sys.stderr)
        sys.exit(1)

    with open(mp, "r", encoding="utf-8") as f:
        data = json.load(f)

    model_path = next((p for p in MODEL_CANDIDATES if os.path.isfile(p)), "")
    if not model_path:
        data["state"] = "failed"
        data["error"] = "未找到 tsr_sign.pt 模型"
        _write_atomic(mp, data)
        sys.exit(1)

    frames = data.get("frames") or []
    total = len(frames)
    data["state"] = "running"
    data["target_frames"] = total
    data["done_detect"] = 0
    data["error"] = ""
    _write_atomic(mp, data)

    try:
        from ultralytics import YOLO
        import torch

        device = 0 if torch.cuda.is_available() else "cpu"
        model = YOLO(model_path)
        names = getattr(model, "names", {}) or {}

        tsr_frames = 0
        total_signs = 0
        kept = []
        req_day = int(data.get("req_day_quota") or 0)
        req_dusk = int(data.get("req_dusk_quota") or 0)
        req_night = int(data.get("req_night_quota") or 0)
        use_quota_cap = args.filter_empty and (req_day > 0 or req_dusk > 0 or req_night > 0)
        day_kept = 0
        dusk_kept = 0
        night_kept = 0
        t0 = time.time()

        for i in range(0, total, args.batch):
            if use_quota_cap and day_kept >= req_day and dusk_kept >= req_dusk and night_kept >= req_night:
                break
            chunk = frames[i:i + args.batch]
            valid_idx = []
            valid_paths = []
            for j, fr in enumerate(chunk):
                p = fr.get("path") or ""
                if p and os.path.isfile(p):
                    valid_idx.append(j)
                    valid_paths.append(p)

            if valid_paths:
                results = model.predict(
                    valid_paths,
                    conf=args.conf,
                    imgsz=1280,
                    device=device,
                    verbose=False,
                )
                for j, res in zip(valid_idx, results):
                    fr = chunk[j]
                    boxes_out = []
                    if res.boxes is not None and len(res.boxes) > 0:
                        xyxy = res.boxes.xyxy.cpu().tolist()
                        confs = res.boxes.conf.cpu().tolist()
                        clss = res.boxes.cls.cpu().tolist()
                        for bb, cf, cl in zip(xyxy, confs, clss):
                            lb = str(names.get(int(cl), "traffic_sign"))
                            if not any(k in lb.lower() for k in ("sign", "tsr", "stop", "limit", "标牌")):
                                lb = "tsr_" + lb
                            boxes_out.append({
                                "engine": "tsr_sign",
                                "label": lb,
                                "confidence": round(float(cf), 3),
                                "box": [round(float(x), 1) for x in bb[:4]],
                            })
                    fr["boxes"] = boxes_out

            for fr in chunk:
                bx = fr.get("boxes") or []
                if args.filter_empty and not bx:
                    continue
                if use_quota_cap:
                    tt = fr.get("time_tag") or ""
                    if tt == "白天":
                        if day_kept >= req_day:
                            continue
                        day_kept += 1
                    elif tt == "黄昏":
                        if dusk_kept >= req_dusk:
                            continue
                        dusk_kept += 1
                    elif tt == "夜晚":
                        if night_kept >= req_night:
                            continue
                        night_kept += 1
                    else:
                        continue
                if bx:
                    tsr_frames += 1
                    total_signs += len(bx)
                kept.append(fr)

            # Live progress update for Task Center
            data["done_detect"] = min(total, i + len(chunk))
            data["frame_count"] = len(kept) if args.filter_empty else min(total, i + len(chunk))
            _write_atomic(mp, data)

        time_dist = {}
        for fr in kept:
            tt = fr.get("time_tag") or "未知"
            time_dist[tt] = time_dist.get(tt, 0) + 1
        data["frames"] = kept
        data["frame_count"] = len(kept)
        data["state"] = "done"
        data["tsr_detected"] = True
        data["tsr_model"] = os.path.basename(model_path)
        data["tsr_sign_total"] = total_signs
        data["tsr_frame_count"] = tsr_frames
        data["detect_elapsed_sec"] = round(time.time() - t0, 1)
        qs = data.get("quality_summary") or {}
        qs["tsr_detected"] = True
        qs["tsr_sign_total"] = total_signs
        qs["tsr_frame_count"] = tsr_frames
        qs["valid_count"] = len(kept)
        qs["time_dist"] = [{"name": k, "count": v} for k, v in sorted(time_dist.items(), key=lambda kv: -kv[1])]
        data["quality_summary"] = qs
        _write_atomic(mp, data)
        print(f"OK pool={data.get('pool_id')} frames={len(kept)} tsr_frames={tsr_frames} signs={total_signs}")
    except Exception as exc:
        data["state"] = "failed"
        data["error"] = "TSR 检测失败: " + str(exc)[:240]
        _write_atomic(mp, data)
        sys.exit(1)


if __name__ == "__main__":
    main()
