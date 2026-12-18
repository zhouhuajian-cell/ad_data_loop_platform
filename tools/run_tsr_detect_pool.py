"""Full-warehouse streaming cleaner + /opt/ad_mining/tsr_sign.pt GPU detector.

Supports two modes:
1. --stream-mining: Streams across the ENTIRE 3.5M-row mining.db (or custom --raw-dir)
   in uniform strided passes across the whole dataset, using 8-thread parallel pixel
   luma + dHash dedup + batched GPU tsr_sign.pt inference until day/dusk/night quotas
   are 100% satisfied (or the entire warehouse is exhausted).
2. Legacy manifest mode: Re-runs tsr_sign.pt on an existing manifest's frames.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
import sqlite3
import sys
import time

MINING_DB = "/opt/ad_mining/workspace/mining.db"
STATE_DIR = "/data/avsynth/state/clean_pools"
CURSOR_FILE = "/data/avsynth/state/clean_pools/_scan_cursor.json"
CACHE_DB = "/data/avsynth/state/clean_pools/_tsr_det_cache.sqlite"
MODEL_CANDIDATES = [
    "/opt/ad_mining/tsr_sign.pt",
    "/opt/ad_mining/traffic-signs.pt",
]


def _load_cursors():
    if not os.path.isfile(CURSOR_FILE):
        return {}
    try:
        with open(CURSOR_FILE, "r", encoding="utf-8") as f:
            return json.load(f) or {}
    except Exception:
        return {}


def _save_cursor(project_key, rem, last_id):
    os.makedirs(STATE_DIR, exist_ok=True)
    cur = _load_cursors()
    cur[project_key] = {"rem": int(rem), "last_id": int(last_id), "ts": time.time()}
    _write_atomic(CURSOR_FILE, cur)


def _load_previously_pooled_paths(exclude_pool_id=""):
    used = set()
    if not os.path.isdir(STATE_DIR):
        return used
    import glob
    for fp in glob.glob(os.path.join(STATE_DIR, "CLEAN_*.json")):
        if exclude_pool_id and exclude_pool_id in os.path.basename(fp):
            continue
        try:
            with open(fp, "r", encoding="utf-8") as f:
                d = json.load(f)
            if d.get("state") == "done":
                for fr in d.get("frames") or []:
                    p = fr.get("path")
                    if p:
                        used.add(p)
        except Exception:
            continue
    return used


def _open_det_cache():
    os.makedirs(STATE_DIR, exist_ok=True)
    con = sqlite3.connect(CACHE_DB, timeout=15.0)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute(
        "CREATE TABLE IF NOT EXISTS frame_cache ("
        "path TEXT PRIMARY KEY, width INT, height INT, luma REAL, time_tag TEXT, dhash TEXT, boxes_json TEXT)"
    )
    return con


def _write_atomic(path, payload):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, path)


def _dhash64(im):
    g = im.convert("L").resize((9, 8))
    px = list(g.getdata())
    bits = 0
    for row in range(8):
        off = row * 9
        for col in range(8):
            if px[off + col] > px[off + col + 1]:
                bits |= 1 << (row * 8 + col)
    return bits


def _hamming(a, b):
    return bin(a ^ b).count("1")


def _probe_image(item):
    """Worker thread: read image header + tiny 48x27 grayscale for luma & dHash."""
    from PIL import Image
    p = item["path"]
    if not p or not os.path.isfile(p):
        return None
    try:
        with Image.open(p) as im:
            w, h = im.size
            if w < 320 or h < 240:
                return None
            small = im.convert("L").resize((48, 27))
            px = list(small.getdata())
            luma = (sum(px) / float(len(px))) if px else 0.0
            if luma < 6.0:
                return None
            dh = _dhash64(small)
        if luma >= 85.0:
            t_tag = "白天"
        elif luma >= 48.0:
            t_tag = "黄昏"
        else:
            t_tag = "夜晚"
        out = dict(item)
        out["width"] = w
        out["height"] = h
        out["luma"] = round(luma, 1)
        out["time_tag"] = t_tag
        out["dhash"] = dh
        return out
    except Exception:
        return None


def _iter_mining_candidates(project, stride, keyword="", incremental=True):
    """Yield candidate dicts spread uniformly across the ENTIRE project (1.88M+ rows).
    When incremental=True, resumes from saved (rem, last_id) cursor and updates cursor forward.
    """
    con = sqlite3.connect("file:%s?mode=ro" % MINING_DB, uri=True, timeout=10.0)
    cur = con.cursor()
    pid = None
    if project:
        row = cur.execute(
            "SELECT id, name FROM projects WHERE name = ? OR display_name = ? LIMIT 1",
            (project, project),
        ).fetchone()
        if row:
            pid = row[0]
        else:
            con.close()
            raise ValueError("未找到项目 " + project)

    if pid is not None:
        mn, mx, cnt = cur.execute(
            "SELECT MIN(id), MAX(id), COUNT(*) FROM assets WHERE project_id = ?", (pid,)
        ).fetchone()
    else:
        mn, mx, cnt = cur.execute("SELECT MIN(id), MAX(id), COUNT(*) FROM assets").fetchone()

    cnt = int(cnt or 0)
    if cnt == 0:
        con.close()
        return

    proj_key = "%s_s%d" % (project or "ALL", int(stride or 1))
    base_mod = max(int(stride or 1), max(1, cnt // 25000))
    if incremental:
        saved = _load_cursors().get(proj_key) or {}
        start_rem = int(saved.get("rem") or 0) % base_mod
        start_last_id = int(saved.get("last_id") or 0)
    else:
        start_rem = 0
        start_last_id = -1

    total_passes = (base_mod + 1) if (incremental and start_last_id > 0) else base_mod
    for step_i in range(total_passes):
        rem = (start_rem + step_i) % base_mod
        min_id = start_last_id if (incremental and step_i == 0) else -1
        max_id_cap = start_last_id if (incremental and step_i == base_mod) else 999999999999
        if min_id >= max_id_cap:
            continue
        if pid is not None:
            sql = (
                "SELECT id, asset_id, image_path, ai_tags, final_tags FROM assets "
                "WHERE project_id = ? AND (id % ?) = ? AND id > ? AND id <= ? AND image_path IS NOT NULL"
            )
            q_args = (pid, base_mod, rem, min_id, max_id_cap)
        else:
            sql = (
                "SELECT id, asset_id, image_path, ai_tags, final_tags FROM assets "
                "WHERE (id % ?) = ? AND id > ? AND id <= ? AND image_path IS NOT NULL"
            )
            q_args = (base_mod, rem, min_id, max_id_cap)
        if keyword:
            sql += " AND (image_path LIKE ? OR ai_tags LIKE ? OR final_tags LIKE ? OR detections LIKE ?)"
            q_args += ("%" + keyword + "%",) * 4
        sql += " ORDER BY id ASC"
        emitted = 0
        for row_id, aid, ip, ait, fint in cur.execute(sql, q_args):
            if ip:
                emitted += 1
                if incremental and (emitted % 128 == 0):
                    _save_cursor(proj_key, rem, row_id)
                yield {
                    "asset_id": aid,
                    "path": str(ip).strip(),
                    "name": os.path.basename(str(ip).strip()),
                    "weather_tag": "原图直读",
                    "tags": str(fint or ait or "")[:160],
                }
        if incremental:
            _save_cursor(proj_key, (rem + 1) % base_mod, 0)
    con.close()


def _iter_raw_dir_candidates(raw_dir, stride):
    exts = (".jpg", ".jpeg", ".png")
    all_files = []
    for root, _dirs, files in os.walk(raw_dir):
        _dirs.sort()
        for fn in sorted(files):
            if fn.lower().endswith(exts):
                all_files.append(os.path.join(root, fn))
    if not all_files:
        return
    step = max(1, int(stride or 1))
    for rem in range(step):
        indices = range(rem, len(all_files), step)
        span = max(1, (len(indices)+63)//64)
        for idx in (i for offset in range(span) for i in indices[offset::span]):
            fp = all_files[idx]
            yield {
                "asset_id": "raw_%d" % idx,
                "path": fp,
                "name": os.path.basename(fp),
                "weather_tag": "原图直读",
                "tags": "",
            }


def run_streaming_pipeline(mp, data, conf, batch_size):
    params = data.get("filters") or {}
    module = str(data.get("module") or "TSR").upper()
    require_tsr = bool(params.get("require_tsr", module == "TSR"))
    run_yolo = (module == "TSR") and bool(params.get("auto_tsr_detect", True))
    dedup_on = bool(params.get("dedup", True))
    dedup_thresh = int(params.get("dedup_threshold") if params.get("dedup_threshold") is not None else 6)
    if not dedup_on:
        dedup_thresh = 0
    stride = max(1, int(params.get("stride") or 2))

    day_q = max(0, int(params.get("day_quota") or 0))
    dusk_q = max(0, int(params.get("dusk_quota") or 0))
    night_q = max(0, int(params.get("night_quota") or 0))
    quota_mode = (day_q > 0 or dusk_q > 0 or night_q > 0)
    max_frames = (day_q + dusk_q + night_q) if quota_mode else max(10, int(params.get("max_frames") or 500))

    raw_dir = str(data.get("common_dir") or params.get("source_dir") or "").strip()
    is_raw = bool(params.get("source_dir"))

    if require_tsr and run_yolo:
        from tsr_clean import run
        source = (_iter_raw_dir_candidates(raw_dir, stride) if is_raw else
                  _iter_mining_candidates(str(params.get("project") or "").strip(), stride,
                                          str(params.get("keyword") or "").strip()))
        data["target_frames"] = max_frames
        run(params, source, mp, data, batch_size)
        return

    model = None
    names = {}
    device = "cpu"
    model_path = ""
    if run_yolo:
        model_path = next((p for p in MODEL_CANDIDATES if os.path.isfile(p)), "")
        if not model_path:
            data["state"] = "failed"
            data["error"] = "未找到 tsr_sign.pt 模型"
            _write_atomic(mp, data)
            return
        from ultralytics import YOLO
        import torch
        device = 0 if torch.cuda.is_available() else "cpu"
        model = YOLO(model_path)
        names = getattr(model, "names", {}) or {}

    incremental = bool(params.get("incremental", True))
    cand_iter = (
        _iter_raw_dir_candidates(raw_dir, stride)
        if is_raw
        else _iter_mining_candidates(str(params.get("project") or ""), stride, str(params.get("keyword") or "").strip(), incremental=incremental)
    )

    kept = []
    day_kept = 0
    dusk_kept = 0
    night_kept = 0
    scanned = 0
    dedup_dropped = 0
    seen_paths = _load_previously_pooled_paths(exclude_pool_id=str(data.get("pool_id") or "")) if incremental else set()
    cache_con = _open_det_cache()
    recent_hashes = []
    total_signs = 0
    tsr_frames = 0
    t0 = time.time()

    def quotas_done():
        if os.path.isfile(mp + ".stop"):
            return True
        if quota_mode:
            return day_kept >= day_q and dusk_kept >= dusk_q and night_kept >= night_q
        return len(kept) >= max_frames

    def bucket_needed(t_tag):
        if not quota_mode:
            return len(kept) < max_frames
        if t_tag == "白天":
            return day_kept < day_q
        if t_tag == "黄昏":
            return dusk_kept < dusk_q
        if t_tag == "夜晚":
            return night_kept < night_q
        return False

    gpu_queue = []

    def flush_gpu_queue():
        nonlocal day_kept, dusk_kept, night_kept, total_signs, tsr_frames
        if not gpu_queue:
            return
        # Re-filter in case a bucket filled in previous sub-batch
        active = [it for it in gpu_queue if bucket_needed(it["time_tag"])]
        gpu_queue.clear()
        if not active:
            return

        if model is not None:
            paths = [it["path"] for it in active]
            results = model.predict(paths, conf=conf, imgsz=1280, device=device, verbose=False)
            for it, res in zip(active, results):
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
                it["boxes"] = boxes_out
                try:
                    cache_con.execute(
                        "INSERT OR REPLACE INTO frame_cache VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (it["path"], it["width"], it["height"], it["luma"], it["time_tag"], str(it.get("dhash", 0)), json.dumps(boxes_out, ensure_ascii=False)),
                    )
                except Exception:
                    pass
            try:
                cache_con.commit()
            except Exception:
                pass
        else:
            for it in active:
                it["boxes"] = []

        for it in active:
            bx = it.get("boxes") or []
            if require_tsr and run_yolo and not bx:
                continue
            tt = it["time_tag"]
            if not bucket_needed(tt):
                continue
            if tt == "白天":
                day_kept += 1
            elif tt == "黄昏":
                dusk_kept += 1
            elif tt == "夜晚":
                night_kept += 1
            if bx:
                tsr_frames += 1
                total_signs += len(bx)
            it.pop("dhash", None)
            kept.append(it)

        # Live progress write
        data["scanned_count"] = scanned
        data["dedup_dropped"] = dedup_dropped
        data["dedup_ratio"] = round((dedup_dropped / float(max(1, scanned))) * 100.0, 1)
        data["frame_count"] = len(kept)
        data["target_frames"] = max_frames
        _write_atomic(mp, data)

    pool_exec = ThreadPoolExecutor(max_workers=8)
    try:
        chunk_buf = []
        for cand in cand_iter:
            if quotas_done():
                break
            p = cand["path"]
            if p in seen_paths:
                continue
            seen_paths.add(p)
            chunk_buf.append(cand)
            if len(chunk_buf) < 64:
                continue

            scanned += len(chunk_buf)
            probed = list(pool_exec.map(_probe_image, chunk_buf))
            chunk_buf.clear()

            for item in probed:
                if item is None:
                    continue
                if not bucket_needed(item["time_tag"]):
                    continue
                dh = item["dhash"]
                if dedup_thresh > 0 and any(_hamming(dh, kh) <= dedup_thresh for kh in recent_hashes[-96:]):
                    dedup_dropped += 1
                    continue
                recent_hashes.append(dh)
                if len(recent_hashes) > 256:
                    recent_hashes = recent_hashes[-128:]
                gpu_queue.append(item)
                if len(gpu_queue) >= batch_size:
                    flush_gpu_queue()
                    if quotas_done():
                        break

            # Also update scanned progress even when skipping already-full buckets
            data["scanned_count"] = scanned
            data["frame_count"] = len(kept)
            _write_atomic(mp, data)

        if chunk_buf and not quotas_done():
            scanned += len(chunk_buf)
            for item in pool_exec.map(_probe_image, chunk_buf):
                if item is not None and bucket_needed(item["time_tag"]):
                    gpu_queue.append(item)
        if gpu_queue and not quotas_done():
            flush_gpu_queue()
    finally:
        pool_exec.shutdown(wait=False)

    if not kept:
        data["state"] = "failed"
        data["error"] = "全库扫描 %d 帧后未找到符合配额与标牌条件的图片" % scanned
        _write_atomic(mp, data)
        return

    time_dist = {}
    res_dist = {}
    for fr in kept:
        tt = fr.get("time_tag") or "未知"
        time_dist[tt] = time_dist.get(tt, 0) + 1
        if fr.get("width") and fr.get("height"):
            rk = "%dx%d" % (fr["width"], fr["height"])
            res_dist[rk] = res_dist.get(rk, 0) + 1

    try:
        common_dir = os.path.commonpath([os.path.dirname(f["path"]) for f in kept[:200]])
    except Exception:
        common_dir = os.path.dirname(kept[0]["path"])

    dedup_ratio = round((dedup_dropped / float(max(1, scanned))) * 100.0, 1)
    data["frames"] = kept
    data["frame_count"] = len(kept)
    data["scanned_count"] = scanned
    data["dedup_dropped"] = dedup_dropped
    data["dedup_ratio"] = dedup_ratio
    data["common_dir"] = common_dir
    data["state"] = "done"
    data["tsr_detected"] = run_yolo
    data["tsr_model"] = os.path.basename(model_path) if model_path else ""
    data["tsr_sign_total"] = total_signs
    data["tsr_frame_count"] = tsr_frames
    data["detect_elapsed_sec"] = round(time.time() - t0, 1)
    data["quality_summary"] = {
        "scanned_count": scanned,
        "dedup_dropped": dedup_dropped,
        "dedup_ratio": dedup_ratio,
        "quality_dropped": 0,
        "valid_count": len(kept),
        "tsr_detected": run_yolo,
        "tsr_sign_total": total_signs,
        "tsr_frame_count": tsr_frames,
        "day_quota": day_q,
        "dusk_quota": dusk_q,
        "night_quota": night_q,
        "day_got": day_kept,
        "dusk_got": dusk_kept,
        "night_got": night_kept,
        "time_dist": [{"name": k, "count": v} for k, v in sorted(time_dist.items(), key=lambda kv: -kv[1])],
        "res_dist": [{"name": k, "count": v} for k, v in sorted(res_dist.items(), key=lambda kv: -kv[1])[:5]],
    }
    _write_atomic(mp, data)
    print(
        "OK stream pool=%s kept=%d (day=%d/%d dusk=%d/%d night=%d/%d) scanned=%d signs=%d elapsed=%.1fs"
        % (data.get("pool_id"), len(kept), day_kept, day_q, dusk_kept, dusk_q, night_kept, night_q, scanned, total_signs, time.time() - t0)
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--filter-empty", action="store_true")
    ap.add_argument("--stream", action="store_true")
    args = ap.parse_args()

    mp = args.manifest
    if not os.path.isfile(mp):
        sys.exit(1)

    with open(mp, "r", encoding="utf-8") as f:
        data = json.load(f)

    if not args.stream and data.get("tsr_policy"):
        sys.exit("严格质检池不可覆盖检测，请新建清洗任务")

    try:
        run_streaming_pipeline(mp, data, args.conf, args.batch)
    except Exception as exc:
        data["state"] = "failed"
        data["error"] = "清洗异常: " + str(exc)[:240]
        _write_atomic(mp, data)
        sys.exit(1)


if __name__ == "__main__":
    main()
