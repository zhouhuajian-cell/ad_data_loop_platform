"""High-concurrency full-warehouse streaming cleaner + /opt/ad_mining/tsr_sign.pt GPU detector.

 Tuned for 20-core / 31GB RAM / RTX 4070 Ti (12GB VRAM) over NFS (/mnt/Data_Platform):
 - Single-read in-memory pipeline: reads file bytes from NFS ONCE per uncached frame.
 - Two-stage decode: fast 1/8-scale JPEG DCT draft() for luma (day/dusk/night) & dHash
   before doing full C++ cv2.imdecode + 1280px resize only for needed time buckets.
 - 32 I/O + C++ worker threads (cv2.setNumThreads(1), os.nice(5) for Web UI stability).
 - Async producer-consumer prefetch queue feeding FP16 (half=True) batch=48 Tensor Core
   inference on GPU with automatic CUDA OOM backoff.
 - Preloads _tsr_det_cache.sqlite into memory so cached frames take 0ms / 0 NFS reads,
   and supports seamless checkpoint resume of existing frames in manifest.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import io
import json
import os
import queue
import sqlite3
import sys
import threading
import time

MINING_DB = "/opt/ad_mining/workspace/mining.db"
STATE_DIR = "/data/avsynth/state/clean_pools"
CURSOR_FILE = "/data/avsynth/state/clean_pools/_scan_cursor.json"
CACHE_DB = "/data/avsynth/state/clean_pools/_tsr_det_cache.sqlite"
MODEL_CANDIDATES = [
    "/opt/ad_mining/tsr_sign.pt",
    "/opt/ad_mining/traffic-signs.pt",
]

IO_WORKERS = int(os.environ.get("CLEAN_IO_WORKERS") or 32)
CHUNK_SIZE = int(os.environ.get("CLEAN_IO_CHUNK") or 256)
DEFAULT_GPU_BATCH = int(os.environ.get("CLEAN_GPU_BATCH") or 48)
PREFETCH_QUEUE_MAX = int(os.environ.get("CLEAN_PREFETCH_MAX") or 160)


_WRITE_LOCK = threading.Lock()


def _write_atomic(path, payload):
    with _WRITE_LOCK:
        tmp = "%s.%d.%d.tmp" % (path, os.getpid(), threading.get_ident())
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
        os.replace(tmp, path)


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
    con = sqlite3.connect(CACHE_DB, timeout=20.0)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA synchronous=NORMAL")
    con.execute(
        "CREATE TABLE IF NOT EXISTS frame_cache ("
        "path TEXT PRIMARY KEY, width INT, height INT, luma REAL, time_tag TEXT, dhash TEXT, boxes_json TEXT)"
    )
    return con


def _preload_cache_map(con):
    mp = {}
    try:
        for p, w, h, luma, tt, dh, bj in con.execute(
            "SELECT path, width, height, luma, time_tag, dhash, boxes_json FROM frame_cache"
        ):
            mp[p] = (int(w or 0), int(h or 0), float(luma or 0.0), str(tt or ""), int(dh or 0), bj or "[]")
    except Exception:
        pass
    return mp


QUALITY_PRESETS = {
    "high_yield": {"min_side": 16, "min_conf": 0.22, "night_conf": 0.20, "min_sharp": 10.0, "dedup_h": 2, "dedup_win": 16},
    "balanced":   {"min_side": 20, "min_conf": 0.30, "night_conf": 0.25, "min_sharp": 18.0, "dedup_h": 3, "dedup_win": 24},
    "strict":     {"min_side": 36, "min_conf": 0.45, "night_conf": 0.38, "min_sharp": 45.0, "dedup_h": 5, "dedup_win": 64},
}


def _classify_time_sky_aware(gray_48x27):
    """Sky-aware day/dusk/night classification so urban night scenes with bright headlights
    on the road (bottom 60%) + dark night sky (top 38%) are accurately classified as 夜晚."""
    px = list(gray_48x27.getdata())
    if not px:
        return 0.0, "夜晚"
    luma = sum(px) / float(len(px))
    top_n = 48 * 10  # top ~37% rows (sky region)
    sky_luma = sum(px[:top_n]) / float(top_n)
    if luma < 56.0 or (sky_luma < 45.0 and luma < 78.0):
        return luma, "夜晚"
    if luma >= 85.0 and sky_luma >= 68.0:
        return luma, "白天"
    return luma, "黄昏"


def _dhash64_pil(gray_im):
    g = gray_im.resize((9, 8))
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


def _iter_mining_candidates(project, stride, keyword="", incremental=True):
    con = sqlite3.connect("file:%s?mode=ro" % MINING_DB, uri=True, timeout=15.0)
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
        _mn, _mx, cnt = cur.execute(
            "SELECT MIN(id), MAX(id), COUNT(*) FROM assets WHERE project_id = ?", (pid,)
        ).fetchone()
    else:
        _mn, _mx, cnt = cur.execute("SELECT MIN(id), MAX(id), COUNT(*) FROM assets").fetchone()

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
                if incremental and (emitted % 256 == 0):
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
        for idx in range(rem, len(all_files), step):
            fp = all_files[idx]
            yield {
                "asset_id": "raw_%d" % idx,
                "path": fp,
                "name": os.path.basename(fp),
                "weather_tag": "原图直读",
                "tags": "",
            }


def run_streaming_pipeline(mp, data, conf, batch_size):
    try:
        os.nice(5)
    except Exception:
        pass

    import cv2
    import numpy as np
    from PIL import Image

    # Crucial stability guard: prevent 32 worker threads x 20 OpenCV threads = 640 thread explosion
    cv2.setNumThreads(1)

    params = data.get("filters") or {}
    module = str(data.get("module") or "TSR").upper()
    require_tsr = bool(params.get("require_tsr", module == "TSR"))
    run_yolo = (module == "TSR") and bool(params.get("auto_tsr_detect", True))
    q_preset_name = str(params.get("quality_preset") or "balanced").strip().lower()
    qp = QUALITY_PRESETS.get(q_preset_name, QUALITY_PRESETS["balanced"])
    min_side_px = int(params.get("min_sign_px") or qp["min_side"])
    min_conf_day = float(qp["min_conf"])
    min_conf_night = float(qp["night_conf"])
    min_sharp_val = float(qp["min_sharp"])

    dedup_on = bool(params.get("dedup", True))
    dedup_thresh = int(params.get("dedup_threshold") if params.get("dedup_threshold") is not None else qp["dedup_h"])
    dedup_win = int(qp["dedup_win"])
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
    incremental = bool(params.get("incremental", True))

    model = None
    names = {}
    device = "cpu"
    use_half = False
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
        if torch.cuda.is_available():
            device = 0
            use_half = True
            torch.backends.cudnn.benchmark = True
        model = YOLO(model_path)
        names = getattr(model, "names", {}) or {}

    # Resume seamlessly from any frames already collected in this manifest
    kept = list(data.get("frames") or [])
    day_kept = sum(1 for f in kept if f.get("time_tag") == "白天")
    dusk_kept = sum(1 for f in kept if f.get("time_tag") == "黄昏")
    night_kept = sum(1 for f in kept if f.get("time_tag") == "夜晚")
    scanned = int(data.get("scanned_count") or 0)
    dedup_dropped = int(data.get("dedup_dropped") or 0)
    total_signs = sum(len(f.get("boxes") or []) for f in kept)
    tsr_frames = sum(1 for f in kept if (f.get("boxes") or []))
    t0 = time.time()

    seen_paths = _load_previously_pooled_paths(exclude_pool_id=str(data.get("pool_id") or "")) if incremental else set()
    for f in kept:
        if f.get("path"):
            seen_paths.add(f["path"])

    cache_con = _open_det_cache()
    cache_map = _preload_cache_map(cache_con)

    stop_event = threading.Event()
    state_lock = threading.Lock()
    recent_hashes = []

    def quotas_done():
        if stop_event.is_set() or os.path.isfile(mp + ".stop"):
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

    def _read_and_decode(item):
        """Worker thread (32x concurrent):
        1. Single NFS read into RAM bytes.
        2. Fast 1/8 JPEG DCT draft() for luma & dHash; immediately abort if bucket already full!
        3. Full C++ GIL-free cv2.imdecode + resize to <=1280px ONLY if needed by GPU!
        """
        if stop_event.is_set():
            return None
        p = item["path"]
        try:
            with open(p, "rb") as f:
                raw = f.read()
        except Exception:
            return None
        if len(raw) < 512:
            return None
        try:
            with Image.open(io.BytesIO(raw)) as im:
                orig_w, orig_h = im.size
                if orig_w < 320 or orig_h < 240:
                    return None
                try:
                    im.draft("L", (64, 36))
                except Exception:
                    pass
                small = im.convert("L").resize((48, 27))
                luma, t_tag = _classify_time_sky_aware(small)
                if luma < 5.0:
                    return None
                dh = _dhash64_pil(small)
        except Exception:
            return None

        # Fast-skip BEFORE 1080p decode if this time bucket is already 100% full!
        if not bucket_needed(t_tag):
            return {"skip": "bucket_full"}

        with state_lock:
            if dedup_thresh > 0 and any(_hamming(dh, kh) <= dedup_thresh for kh in recent_hashes[-dedup_win:]):
                return {"skip": "dedup"}
            recent_hashes.append(dh)
            if len(recent_hashes) > 160:
                del recent_hashes[:-80]

        bgr = None
        scale_x = 1.0
        scale_y = 1.0
        if run_yolo:
            arr = np.frombuffer(raw, dtype=np.uint8)
            bgr = cv2.imdecode(arr, cv2.IMREAD_COLOR)
            if bgr is None:
                return None
            bh, bw = bgr.shape[:2]
            orig_w, orig_h = bw, bh
            if bw > 1280:
                nw = 1280
                nh = max(32, int(round(bh * (1280.0 / bw))))
                scale_x = bw / float(nw)
                scale_y = bh / float(nh)
                bgr = cv2.resize(bgr, (nw, nh), interpolation=cv2.INTER_LINEAR)

        out = dict(item)
        out["width"] = orig_w
        out["height"] = orig_h
        out["luma"] = round(luma, 1)
        out["time_tag"] = t_tag
        out["dhash"] = dh
        out["_bgr"] = bgr
        out["_sx"] = scale_x
        out["_sy"] = scale_y
        return out

    ready_q = queue.Queue(maxsize=PREFETCH_QUEUE_MAX)
    SENTINEL = object()

    def _accept_cached_or_ready(it, boxes_out):
        nonlocal day_kept, dusk_kept, night_kept, total_signs, tsr_frames
        if require_tsr and run_yolo and not boxes_out:
            return
        tt = it["time_tag"]
        if not bucket_needed(tt):
            return
        if tt == "白天":
            day_kept += 1
        elif tt == "黄昏":
            dusk_kept += 1
        elif tt == "夜晚":
            night_kept += 1
        if boxes_out:
            tsr_frames += 1
            total_signs += len(boxes_out)
        clean_it = {
            "asset_id": it["asset_id"],
            "path": it["path"],
            "name": it["name"],
            "width": it["width"],
            "height": it["height"],
            "luma": it["luma"],
            "time_tag": tt,
            "weather_tag": it.get("weather_tag") or "原图直读",
            "boxes": boxes_out,
            "tags": it.get("tags") or "",
        }
        kept.append(clean_it)

    def _producer():
        nonlocal scanned, dedup_dropped
        cand_iter = (
            _iter_raw_dir_candidates(raw_dir, stride)
            if is_raw
            else _iter_mining_candidates(
                str(params.get("project") or ""),
                stride,
                str(params.get("keyword") or "").strip(),
                incremental=incremental,
            )
        )
        pool_exec = ThreadPoolExecutor(max_workers=IO_WORKERS)
        last_prog_ts = 0.0
        try:
            chunk = []
            for cand in cand_iter:
                if quotas_done():
                    break
                p = cand["path"]
                if p in seen_paths:
                    continue
                seen_paths.add(p)

                # Instant 0ms SQLite RAM-cache hit (skips NFS read AND GPU inference!)
                c_hit = cache_map.get(p)
                if c_hit is not None:
                    scanned += 1
                    cw, ch, cluma, ctt, cdh, cbj = c_hit
                    if not bucket_needed(ctt):
                        continue
                    with state_lock:
                        if dedup_thresh > 0 and any(_hamming(cdh, kh) <= dedup_thresh for kh in recent_hashes[-128:]):
                            dedup_dropped += 1
                            continue
                        recent_hashes.append(cdh)
                    c_it = dict(cand, width=cw, height=ch, luma=cluma, time_tag=ctt, _cached_boxes=json.loads(cbj))
                    ready_q.put(c_it)
                    continue

                chunk.append(cand)
                if len(chunk) < CHUNK_SIZE:
                    continue

                scanned += len(chunk)
                for res in pool_exec.map(_read_and_decode, chunk):
                    if quotas_done():
                        break
                    if res is None:
                        continue
                    sk = res.get("skip")
                    if sk == "dedup":
                        dedup_dropped += 1
                        continue
                    if sk:
                        continue
                    ready_q.put(res)
                chunk.clear()

                now_t = time.time()
                if now_t - last_prog_ts >= 1.5:
                    last_prog_ts = now_t
                    data["scanned_count"] = scanned
                    data["dedup_dropped"] = dedup_dropped
                    data["dedup_ratio"] = round((dedup_dropped / float(max(1, scanned))) * 100.0, 1)
                    data["frame_count"] = len(kept)
                    _write_atomic(mp, data)

            if chunk and not quotas_done():
                scanned += len(chunk)
                for res in pool_exec.map(_read_and_decode, chunk):
                    if res and not res.get("skip"):
                        ready_q.put(res)
        finally:
            pool_exec.shutdown(wait=False)
            ready_q.put(SENTINEL)

    prod_thread = threading.Thread(target=_producer, daemon=True)
    prod_thread.start()

    cur_gpu_batch = max(8, int(batch_size or DEFAULT_GPU_BATCH))
    gpu_buf = []
    pending_cache_rows = []
    last_save_ts = time.time()

    def _flush_gpu():
        nonlocal cur_gpu_batch, last_save_ts
        if not gpu_buf:
            return
        active = [it for it in gpu_buf if bucket_needed(it["time_tag"])]
        gpu_buf.clear()
        if not active:
            return

        if model is not None:
            imgs = [it["_bgr"] for it in active]
            try:
                results = model.predict(
                    imgs,
                    conf=min(conf, min_conf_night),
                    imgsz=1280,
                    half=use_half,
                    batch=cur_gpu_batch,
                    device=device,
                    verbose=False,
                )
            except RuntimeError as e:
                if "out of memory" in str(e).lower() and cur_gpu_batch > 8:
                    import torch
                    torch.cuda.empty_cache()
                    cur_gpu_batch = max(8, cur_gpu_batch // 2)
                    results = model.predict(
                        imgs,
                        conf=min(conf, min_conf_night),
                        imgsz=1280,
                        half=use_half,
                        batch=cur_gpu_batch,
                        device=device,
                        verbose=False,
                    )
                else:
                    raise

            for it, res in zip(active, results):
                bgr_im = it.pop("_bgr", None)
                sx = it.pop("_sx", 1.0)
                sy = it.pop("_sy", 1.0)
                ow, oh = it["width"], it["height"]
                req_cf = min_conf_night if it["time_tag"] == "夜晚" else min_conf_day
                boxes_out = []
                if res.boxes is not None and len(res.boxes) > 0:
                    xyxy = res.boxes.xyxy.cpu().tolist()
                    confs = res.boxes.conf.cpu().tolist()
                    clss = res.boxes.cls.cpu().tolist()
                    for bb, cf, cl in zip(xyxy, confs, clss):
                        if cf < req_cf:
                            continue
                        x1 = float(bb[0]) * sx
                        y1 = float(bb[1]) * sy
                        x2 = float(bb[2]) * sx
                        y2 = float(bb[3]) * sy
                        bw_box = x2 - x1
                        bh_box = y2 - y1
                        if min(bw_box, bh_box) < min_side_px:
                            continue
                        # Reject severely border-clipped signs (<2px from frame edge)
                        if x1 < 2 or y1 < 2 or (ow - x2) < 2 or (oh - y2) < 2:
                            continue
                        # Lightweight anti-blur check on resized BGR crop
                        sharp_val = 99.0
                        if bgr_im is not None and min_sharp_val > 0:
                            rx1 = max(0, int(bb[0]))
                            ry1 = max(0, int(bb[1]))
                            rx2 = min(bgr_im.shape[1], int(bb[2]))
                            ry2 = min(bgr_im.shape[0], int(bb[3]))
                            if (rx2 - rx1) >= 10 and (ry2 - ry1) >= 10:
                                roi_g = cv2.cvtColor(bgr_im[ry1:ry2, rx1:rx2], cv2.COLOR_BGR2GRAY)
                                sharp_val = float(cv2.Laplacian(roi_g, cv2.CV_32F).var())
                                if sharp_val < (min_sharp_val * 0.65 if it["time_tag"] == "夜晚" else min_sharp_val):
                                    continue
                        lb = str(names.get(int(cl), "traffic_sign"))
                        if not any(k in lb.lower() for k in ("sign", "tsr", "stop", "limit", "warning", "prohibition", "mandatory", "guide", "crosswalk", "标牌")):
                            lb = "tsr_" + lb
                        boxes_out.append({
                            "engine": "tsr_sign",
                            "label": lb,
                            "confidence": round(float(cf), 3),
                            "sharpness": round(sharp_val, 1),
                            "box": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                        })
                bj = json.dumps(boxes_out, ensure_ascii=False)
                pending_cache_rows.append(
                    (it["path"], it["width"], it["height"], it["luma"], it["time_tag"], str(it.get("dhash", 0)), bj)
                )
                _accept_cached_or_ready(it, boxes_out)
        else:
            for it in active:
                it.pop("_bgr", None)
                _accept_cached_or_ready(it, [])

        if len(pending_cache_rows) >= 64:
            try:
                cache_con.executemany("INSERT OR REPLACE INTO frame_cache VALUES (?, ?, ?, ?, ?, ?, ?)", pending_cache_rows)
                cache_con.commit()
            except Exception:
                pass
            pending_cache_rows.clear()

        now_t = time.time()
        if now_t - last_save_ts >= 1.5 or quotas_done():
            last_save_ts = now_t
            data["scanned_count"] = scanned
            data["dedup_dropped"] = dedup_dropped
            data["dedup_ratio"] = round((dedup_dropped / float(max(1, scanned))) * 100.0, 1)
            data["frame_count"] = len(kept)
            data["target_frames"] = max_frames
            data["frames"] = kept
            _write_atomic(mp, data)

    while True:
        if quotas_done():
            stop_event.set()
            break
        item = ready_q.get()
        if item is SENTINEL:
            break
        if "_cached_boxes" in item:
            _accept_cached_or_ready(item, item.pop("_cached_boxes"))
            continue
        if not bucket_needed(item["time_tag"]):
            item.pop("_bgr", None)
            continue
        gpu_buf.append(item)
        if len(gpu_buf) >= cur_gpu_batch:
            _flush_gpu()

    if gpu_buf and not quotas_done():
        _flush_gpu()
    stop_event.set()

    if pending_cache_rows:
        try:
            cache_con.executemany("INSERT OR REPLACE INTO frame_cache VALUES (?, ?, ?, ?, ?, ?, ?)", pending_cache_rows)
            cache_con.commit()
        except Exception:
            pass
    try:
        cache_con.close()
    except Exception:
        pass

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
        "OK high-concurrency pool=%s kept=%d (day=%d/%d dusk=%d/%d night=%d/%d) scanned=%d signs=%d elapsed=%.1fs"
        % (data.get("pool_id"), len(kept), day_kept, day_q, dusk_kept, dusk_q, night_kept, night_q, scanned, total_signs, time.time() - t0)
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--batch", type=int, default=DEFAULT_GPU_BATCH)
    ap.add_argument("--filter-empty", action="store_true")
    ap.add_argument("--stream", action="store_true")
    args = ap.parse_args()

    mp = args.manifest
    if not os.path.isfile(mp):
        sys.exit(1)

    with open(mp, "r", encoding="utf-8") as f:
        data = json.load(f)

    try:
        run_streaming_pipeline(mp, data, args.conf, args.batch)
    except Exception as exc:
        data["state"] = "failed"
        data["error"] = "清洗异常: " + str(exc)[:240]
        _write_atomic(mp, data)
        sys.exit(1)


if __name__ == "__main__":
    main()
