"""High-concurrency full-warehouse streaming cleaner + /opt/ad_mining/tsr_sign.pt GPU detector.

 Tuned for 20-core / 31GB RAM / RTX 4070 Ti (12GB VRAM) over NFS (/mnt/Data_Platform):
 - Single-read in-memory pipeline: reads file bytes from NFS ONCE per uncached frame.
 - Two-stage decode: fast 1/8-scale JPEG DCT draft() for luma (day/dusk/night) & dHash
   before doing full C++ cv2.imdecode + 960px resize only for needed time buckets.
 - 32 I/O + C++ worker threads (cv2.setNumThreads(1), os.nice(5) for Web UI stability).
 - Async producer-consumer prefetch queue feeding FP16 (half=True) batch=48 Tensor Core
   inference on GPU with automatic CUDA OOM backoff.
 - Bounded metadata lookups and per-preset filtering of raw evidence.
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
from perception_pipeline import SIGN_MODEL, SIGN_FALLBACK, RELEASE, release_record

MODEL_CANDIDATES = [SIGN_MODEL, SIGN_FALLBACK]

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
        "CREATE TABLE IF NOT EXISTS frame_cache_v2 ("
        "path TEXT PRIMARY KEY, stamp TEXT, width INT, height INT, luma REAL, time_tag TEXT, dhash TEXT, boxes_json TEXT)"
    )
    return con


def _stamp(path):
    import source_frames
    st = source_frames.stat(path)
    return "%d:%d:%d:%d" % (st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)


QUALITY_PRESETS = {
    "high_yield": dict(min_side=20, min_conf=.30, night_conf=.25, min_sharp=15, dedup_h=2, dedup_win=16),
    "balanced": dict(min_side=28, min_conf=.45, night_conf=.35, min_sharp=30, dedup_h=3, dedup_win=24),
    "strict": dict(min_side=40, min_conf=.60, night_conf=.50, min_sharp=60, dedup_h=5, dedup_win=64),
}


def _classify_time_sky_aware(gray_48x27):
    """Binary day/night classification: merges dusk/twilight into 夜晚."""
    px = list(gray_48x27.getdata())
    if not px:
        return 0.0, "夜晚"
    luma = sum(px) / float(len(px))
    top_n = 48 * 10  # top ~37% rows (sky region)
    sky_luma = sum(px[:top_n]) / float(top_n)
    if luma >= 85.0 and sky_luma >= 68.0:
        return luma, "白天"
    return luma, "夜晚"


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


def candidate_quality(boxes):
    """Within-batch preference only. Do not demote night scenes for low global luma."""
    import math
    scores=[]
    for d in boxes:
        x,y,r,b=d["box"]
        signals=dict(confidence=min(1,max(0,float(d["confidence"]))),
                     detail=min(1,math.log1p(max(0,d["sharpness"]))/math.log(801)),
                     contrast=min(1,d["contrast"]/42),
                     resolution=min(1,min(r-x,b-y)/48),
                     shape=0 if d.get("shape_review") else 1)
        score=round(sum(signals[k]*w for k,w in zip(signals,(40,20,15,15,10))),2)
        scores.append((score,signals))
    if not scores:
        return dict(policy="tsr-rank-v1",score=0,grade="D",reason="no_eligible_target")
    score,signals=max(scores,key=lambda x:x[0])
    return dict(policy="tsr-rank-v1",score=score,signals=signals,
                grade="A" if score>=85 else "B" if score>=70 else "C" if score>=50 else "D")


def target_signature(item, boxes):
    """Do not suppress a new class, location or scale on a similar background."""
    w, h = item["width"], item["height"]
    targets = []
    for det in boxes:
        x,y,r,b = det["box"]
        targets.append((det["label"], det.get("observed"), round(6*(x+r)/w),
                        round(6*(y+b)/h), round(32*(r-x)/w), round(32*(b-y)/h)))
    return item["time_tag"], tuple(sorted(targets))


def run_streaming_pipeline(mp, data, conf, batch_size):
    if data.get("review_only") or data.get("pool_type") == "tsr-back-review":
        raise ValueError("复核池不能用于正面检测")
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
    min_side_px = max(qp["min_side"], int(params.get("min_sign_px") or 0))
    dedup_on = bool(params.get("dedup", True))
    dedup_thresh = int(params.get("dedup_threshold") if params.get("dedup_threshold") is not None else qp["dedup_h"])
    dedup_win = int(qp["dedup_win"])
    if not dedup_on:
        dedup_thresh = 0
    stride = max(1, int(params.get("stride") or 2))

    day_q = max(0, int(params.get("day_quota") or 0))
    dusk_q = 0
    night_q = max(0, int(params.get("night_quota") or 0)) + max(0, int(params.get("dusk_quota") or 0))
    quota_mode = (day_q > 0 or night_q > 0)
    max_frames = (day_q + night_q) if quota_mode else max(1, int(params.get("max_frames") or 500))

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
        import tsr_fast_gate as gate
        country = str(data.get("country") or params.get("country") or "").strip().upper()
        assets = gate.inventory(country)
        from ultralytics.utils import DEFAULT_CFG_DICT
        if __package__:
            from .perception_engine import detector as YOLO
        else:
            from perception_engine import detector as YOLO
        import torch
        if torch.cuda.is_available():
            device = 0
            use_half = True
            torch.backends.cudnn.benchmark = True
        precision = ({"quantize": 16 if use_half else 32} if "quantize" in DEFAULT_CFG_DICT
                     else {"half": use_half})
        import ultralytics
        version = "%s:960-v3:%s:%s:%s:" % (RELEASE, _stamp(model_path), device, ultralytics.__version__)
        model = YOLO(model_path)
        names = getattr(model, "names", {}) or {}

    # Resume seamlessly from any frames already collected in this manifest
    kept = list(data.get("frames") or [])
    day_kept = sum(1 for f in kept if f.get("time_tag") == "白天")
    dusk_kept = 0
    night_kept = sum(1 for f in kept if f.get("time_tag") != "白天")
    scanned = int(data.get("scanned_count") or 0)
    dedup_dropped = int(data.get("dedup_dropped") or 0)
    total_signs = sum(len(f.get("boxes") or []) for f in kept)
    tsr_frames = sum(1 for f in kept if (f.get("boxes") or []))
    t0 = time.time()

    seen_paths = _load_previously_pooled_paths(exclude_pool_id=str(data.get("pool_id") or "")) if incremental else set()
    for f in kept:
        if f.get("path"):
            seen_paths.add(f["path"])

    from collections import Counter
    cache_con = _open_det_cache() if run_yolo else None
    cache_map = {}
    stats, reasons = Counter(), Counter()
    stop_event = threading.Event()
    errors = []
    recent_hashes = []
    recent_targets = []
    crop_classifier = None

    def verify_recovery(it, boxes):
        # Only spend secondary inference on frames previously rejected by dHash.
        nonlocal crop_classifier
        import source_frames
        if crop_classifier is None:
            from clip_ru_crop_semantics import Classifier
            crop_classifier = Classifier()
        img = source_frames.bgr(it["path"])
        crops = []
        for det in boxes:
            x,y,r,b = map(int,det["box"])
            pad = max(4, int(.24*max(r-x,b-y)))
            crops.append(Image.fromarray(cv2.cvtColor(
                img[max(0,y-pad):b+pad,max(0,x-pad):r+pad],cv2.COLOR_BGR2RGB)))
        accepted = []
        signs = {"speed_limit":"限速","prohibition":"禁令标志","mandatory":"指示标志",
                 "warning":"警告标志","guide":"指路标志","crosswalk":"人行横道类"}
        for det,votes in zip(boxes,crop_classifier.score("sign",crops)):
            if len({v["model"] for v in votes})>=2 and all(v["label"] == signs.get(det["label"]) for v in votes):
                accepted.append(dict(det,recovery_votes=votes))
            else:
                reasons["recovery_not_supported"] += 1
        return accepted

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
        3. Full C++ GIL-free cv2.imdecode + resize to <=960px ONLY if needed by GPU!
        """
        if stop_event.is_set():
            return None
        p = item["path"]
        if run_yolo:
            try:
                item["_stamp"] = version + _stamp(p)
            except OSError:
                return None
            row = cache_map.get(p)
            if row and row[0] == item["_stamp"]:
                _, w, h, luma, tag, dh, raw_boxes = row
                try:
                    return dict(item, width=w, height=h, luma=luma, time_tag=tag,
                                dhash=int(dh), _cached_boxes=json.loads(raw_boxes))
                except (TypeError, ValueError):
                    pass
        try:
            import source_frames
            raw = source_frames.read_bytes(p)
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
            if bw > 960:
                nw = 960
                nh = max(32, int(round(bh * (960.0 / bw))))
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
            "selection_quality":it.get("_selection_quality"),
            "tags": it.get("tags") or "",
        }
        if "clip_uid" in it:
            for key in ("clip_uid","clip_id","clip_frame","clip_status","source_video","source_original_video","source_original_frame","clip_start","source_revision","frame_timestamp","evidence_policy","evidence_source_hash","evidence_revision","verified_tags","weak_tags","accepted_tags","no_label","perception_release","dimension_states"):
                clean_it[key] = it.get(key)
        kept.append(clean_it)

    def enqueue(item):
        while not stop_event.is_set():
            try:
                ready_q.put(item, timeout=.25)
                return
            except queue.Full:
                continue

    if params.get("project_selection") or params.get("clip_ids"):
        import clip_flow
        import source_frames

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
        io_workers=IO_WORKERS
        if params.get("project_selection"):
            cand_iter = clip_flow.project_candidates(params["project"], params.get("tag_filters"), stride)
            io_workers = min(io_workers, 4)
        elif params.get("clip_ids"):
            cand_iter = clip_flow.candidates(params.get("project"), params["clip_ids"], stride, require_verified=True)
            with clip_flow.db() as connection:
                for uid in params["clip_ids"]:
                    paths=clip_flow.source(connection,uid).get("frame_paths") or []
                    if any(source_frames.is_reference(path) for path in paths):
                        io_workers=min(io_workers,4)
                        break
        pool_exec = ThreadPoolExecutor(max_workers=io_workers)
        reader = None

        def produce(chunk):
            nonlocal scanned, dedup_dropped
            cache_map.clear()
            if reader:
                keys = [c["path"] for c in chunk]
                sql = "SELECT * FROM frame_cache_v2 WHERE path IN (%s)" % ",".join("?" * len(keys))
                cache_map.update((row[0], row[1:]) for row in reader.execute(sql, keys))
            for res in pool_exec.map(_read_and_decode, chunk):
                if quotas_done():
                    break
                scanned += 1
                if not res or res.get("skip") or not bucket_needed(res["time_tag"]):
                    continue
                dh = res["dhash"]
                if dedup_thresh > 0 and any(_hamming(dh, kh) <= dedup_thresh for kh in recent_hashes):
                    if run_yolo and require_tsr:
                        res["_similar_scene"] = True
                        enqueue(res)
                    else:
                        dedup_dropped += 1
                    continue
                recent_hashes.append(dh)
                del recent_hashes[:-dedup_win]
                enqueue(res)

        try:
            reader = _open_det_cache() if run_yolo else None
            chunk = []
            for cand in cand_iter:
                if quotas_done():
                    break
                if cand["path"] in seen_paths:
                    continue
                seen_paths.add(cand["path"])
                chunk.append(cand)
                if len(chunk) >= min(500, CHUNK_SIZE):
                    produce(chunk)
                    chunk = []
            if chunk and not quotas_done():
                produce(chunk)
        except Exception as exc:
            errors.append(exc)
        finally:
            if reader:
                reader.close()
            pool_exec.shutdown(wait=False)
            enqueue(SENTINEL)

    prod_thread = threading.Thread(target=_producer, daemon=True)
    prod_thread.start()

    cur_gpu_batch = max(8, int(batch_size or DEFAULT_GPU_BATCH))
    gpu_buf = []
    pending_cache_rows = []
    last_save_ts = time.time()

    def save_cache():
        try:
            cache_con.executemany("INSERT OR REPLACE INTO frame_cache_v2 VALUES (?,?,?,?,?,?,?,?)",
                                  pending_cache_rows)
            cache_con.commit()
        except sqlite3.Error:
            cache_con.rollback()
            stats["cache_write_failed"] += len(pending_cache_rows)
        pending_cache_rows.clear()

    def _flush_gpu():
        nonlocal cur_gpu_batch, last_save_ts
        if not gpu_buf:
            return
        active = [it for it in gpu_buf if bucket_needed(it["time_tag"])]
        gpu_buf.clear()
        if not active:
            return

        misses = [it for it in active if "_cached_boxes" not in it]
        if run_yolo and misses:
            pos = 0
            while pos < len(misses):
                batch = misses[pos:pos + cur_gpu_batch]
                try:
                    results = model.predict([it["_bgr"] for it in batch], conf=.25, imgsz=960,
                                            batch=len(batch), device=device, verbose=False, **precision)
                except RuntimeError as exc:
                    if "out of memory" not in str(exc).lower() or cur_gpu_batch <= 1:
                        raise
                    cur_gpu_batch //= 2
                    torch.cuda.empty_cache()
                    continue
                for it, res in zip(batch, results):
                    boxes = gate.evidence(it, res, names)
                    it["_raw"] = boxes
                    pending_cache_rows.append((it["path"], it["_stamp"], it["width"], it["height"],
                                               it["luma"], it["time_tag"], str(it["dhash"]), json.dumps(boxes)))
                pos += len(batch)
        ranked=[]
        for it in active:
            if not bucket_needed(it["time_tag"]):
                continue
            boxes = []
            if run_yolo:
                hit = "_cached_boxes" in it
                stats["cache_hits" if hit else "inferred"] += 1
                raw = it["_cached_boxes" if hit else "_raw"]
                boxes = list(gate.select(it, raw, assets, qp, min_side_px, reasons))
                if not boxes:
                    stats["quality_dropped" if raw else "no_sign"] += 1
                if boxes and dedup_thresh > 0 and require_tsr:
                    key = target_signature(it, boxes)
                    if it.get("_similar_scene"):
                        if any(key == prev and _hamming(it["dhash"], dh) <= dedup_thresh
                               for prev, dh in recent_targets):
                            stats["repeat_target"] += 1
                            continue
                        boxes = verify_recovery(it, boxes)
                        if not boxes:
                            continue
                        stats["recovered_frames"] += 1
                    recent_targets.append((target_signature(it,boxes), it["dhash"]))
                    del recent_targets[:-dedup_win]
            if run_yolo:
                it["_selection_quality"]=candidate_quality(boxes)
            ranked.append((it,boxes))
        if run_yolo and params.get("smart_rank",True):
            ranked.sort(key=lambda pair:-pair[0]["_selection_quality"]["score"])
        for it,boxes in ranked:
            _accept_cached_or_ready(it, boxes)
        if len(pending_cache_rows) >= 64:
            save_cache()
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
        save_cache()
    if cache_con:
        cache_con.close()
    if errors:
        raise errors[0]
    data["scanned_count"] = scanned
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

    import source_frames
    def source_directory(path):
        if source_frames.is_reference(path):
            path=source_frames.reader().source_path(path)
        return os.path.dirname(path)
    try:
        common_dir = os.path.commonpath([source_directory(f["path"]) for f in kept[:200]])
    except (ValueError,OSError):
        common_dir = source_directory(kept[0]["path"])

    dedup_dropped += stats["repeat_target"]
    dedup_ratio = round((dedup_dropped / float(max(1, scanned))) * 100.0, 1)
    data["frames"] = kept
    data["frame_count"] = len(kept)
    data["scanned_count"] = scanned
    data["dedup_dropped"] = dedup_dropped
    data["dedup_ratio"] = dedup_ratio
    data["common_dir"] = common_dir
    data["state"] = "running"
    data["phase"] = "perception_fusion"
    data["tsr_detected"] = run_yolo
    data["tsr_model"] = os.path.basename(model_path) if model_path else ""
    data["perception_release"] = release_record("tsr-streaming-clean",model_path)
    data["tsr_sign_total"] = total_signs
    data["tsr_frame_count"] = tsr_frames
    data["detect_elapsed_sec"] = round(time.time() - t0, 1)
    data["quality_dropped"] = stats["quality_dropped"]
    data["quality_summary"] = {
        "selection_grades":dict(Counter((r.get("selection_quality") or {}).get("grade","unrated") for r in kept)),
        "dedup_policy": "target_layout_v1" if run_yolo else "scene_v1",
        "night_recovered": sum(any(d.get("night_recovered") for d in f.get("boxes", [])) for f in kept),
        "scanned_count": scanned,
        "dedup_dropped": dedup_dropped,
        "dedup_ratio": dedup_ratio,
        "quality_dropped": stats["quality_dropped"],
        "detection_stats": dict(stats),
        "box_rejections": dict(reasons),
        "deep_night": sum(f["time_tag"] == "夜晚" and f["luma"] < 48 for f in kept),
        "day_missing": max(0, day_q - day_kept),
        "night_missing": max(0, night_q - night_kept),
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

    # Reject before entering the error handler, which rewrites failed manifests.
    if data.get("review_only") or data.get("pool_type") == "tsr-back-review":
        sys.exit("复核池不能用于正面检测")

    try:
        run_streaming_pipeline(mp, data, args.conf, args.batch)
        if data.get("phase") == "perception_fusion" and data.get("state") == "running":
            import fcntl
            import gc
            import subprocess
            gc.collect()
            if "torch" in sys.modules:
                sys.modules["torch"].cuda.empty_cache()
            with open('/data/render_hybrid/.objtask.lock', 'a') as lock:
                fcntl.flock(lock, fcntl.LOCK_EX)
                subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), 'production_perception.py'), 'clean', mp], check=True)
    except Exception as exc:
        data["state"] = "failed"
        data["error"] = "清洗异常: " + str(exc)[:240]
        _write_atomic(mp, data)
        sys.exit(1)


if __name__ == "__main__":
    main()
