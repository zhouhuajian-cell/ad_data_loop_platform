"""Zero-copy bridge between /opt/ad_mining (SQLite index) and PerceptionSim.

Reads ad_mining's mining.db / detections.db in read-only mode, applies
cleaning filters (project, module/tag, resolution, phash/stride dedup),
and writes lightweight zero-copy clean pool manifests under
/data/avsynth/state/clean_pools/ without duplicating any raw images.
"""
import glob
import json
import os
import sqlite3
import time
import uuid

if __package__:
    from .tsr_v4_backs import is_back_pool
else:
    from tsr_v4_backs import is_back_pool

MINING_DB = "/opt/ad_mining/workspace/mining.db"
DET_DB = "/opt/ad_mining/workspace/detections.db"
POOLS_DIR = "/data/avsynth/state/clean_pools"

_PROJECTS_CACHE = {"ts": 0.0, "data": None}


def _ro_conn(path):
    return sqlite3.connect("file:%s?mode=ro" % path, uri=True, timeout=5.0)


def list_projects(force=False):
    now = time.time()
    if not force and _PROJECTS_CACHE["data"] is not None and (now - _PROJECTS_CACHE["ts"]) < 60:
        return _PROJECTS_CACHE["data"]

    if not os.path.isfile(MINING_DB):
        return {"ok": True, "available": False, "projects": [], "total_assets": 0}

    projects = []
    total_assets = 0
    try:
        con = _ro_conn(MINING_DB)
        cur = con.cursor()
        rows = cur.execute(
            "SELECT id, name, display_name, description, updated_at FROM projects ORDER BY id DESC"
        ).fetchall()
        counts = {}
        try:
            for pid, cnt in cur.execute("SELECT project_id, COUNT(*) FROM assets GROUP BY project_id"):
                counts[pid] = int(cnt or 0)
        except Exception:
            pass
        con.close()

        for pid, name, dname, desc, upd in rows:
            cnt = counts.get(pid, 0)
            total_assets += cnt
            projects.append({
                "id": pid,
                "name": name or "",
                "display_name": dname or name or "",
                "description": desc or "",
                "asset_count": cnt,
                "updated_at": upd or "",
            })
    except Exception as e:
        return {"ok": False, "available": False, "error": str(e), "projects": [], "total_assets": 0}

    cache_frames = 0
    try:
        cache_db = os.path.join(POOLS_DIR, "_tsr_det_cache.sqlite")
        if os.path.isfile(cache_db):
            cc = _ro_conn(cache_db)
            cache_frames = int(cc.execute("SELECT COUNT(*) FROM frame_cache").fetchone()[0] or 0)
            cc.close()
    except Exception:
        cache_frames = 0

    cursor_count = 0
    try:
        cfp = os.path.join(POOLS_DIR, "_scan_cursor.json")
        if os.path.isfile(cfp):
            cursor_count = len(json.load(open(cfp, "r", encoding="utf-8")) or {})
    except Exception:
        cursor_count = 0

    res = {
        "ok": True,
        "available": True,
        "db_path": MINING_DB,
        "total_assets": total_assets,
        "cache_frames": cache_frames,
        "cursor_count": cursor_count,
        "projects": projects,
    }
    _PROJECTS_CACHE["ts"] = now
    _PROJECTS_CACHE["data"] = res
    return res


def list_clean_pools():
    os.makedirs(POOLS_DIR, exist_ok=True)
    task_meta = {}
    try:
        if os.path.isfile("/data/avsynth/state/task_meta.json"):
            with open("/data/avsynth/state/task_meta.json", "r", encoding="utf-8") as mf:
                task_meta = json.load(mf) or {}
    except Exception:
        task_meta = {}
    pools = []
    for fp in sorted(glob.glob(os.path.join(POOLS_DIR, "*.json")), key=os.path.getmtime, reverse=True):
        if os.path.basename(fp).startswith("_"):
            continue
        try:
            with open(fp, "r", encoding="utf-8") as f:
                d = json.load(f)
            pid = d.get("pool_id") or os.path.splitext(os.path.basename(fp))[0]
            raw_st = d.get("state") or "done"
            back_review = is_back_pool(d)
            if raw_st == "running" and (task_meta.get(pid) or {}).get("paused"):
                raw_st = "paused"
            pools.append({
                "pool_id": pid,
                "read_only": back_review,
                "review_only": bool(d.get("review_only")),
                "pool_type": d.get("pool_type"),
                "name": d.get("name") or "",
                "project": d.get("project") or "",
                "module": d.get("module") or "TSR",
                "country": d.get("country") or "",
                "state": raw_st,
                "target_frames": int(d.get("target_frames") or d.get("frame_count") or 0),
                "target_clips": d.get("target_clips"),
                "clip_count": d.get("clip_count"),
                "reference_clip_uid": (d.get("clip_entries") or [{}])[0].get("clip_uid"),
                "error": d.get("error") or "",
                "frame_count": len(d.get("items") or []) if back_review else int(d.get("frame_count") or len(d.get("frames") or [])),
                "scanned_count": int(d.get("scanned_count") or 0),
                "dedup_dropped": int(d.get("dedup_dropped") or 0),
                "dedup_ratio": float(d.get("dedup_ratio") or (round((int(d.get("dedup_dropped") or 0) / float(max(1, int(d.get("scanned_count") or 1)))) * 100.0, 1) if d.get("scanned_count") else 0.0)),
                "quality_dropped": int(d.get("quality_dropped") or 0),
                "quality_summary": d.get("quality_summary") or None,
                "zero_copy": True,
                "filters": d.get("filters") or {},
                "created_at": d.get("created_at") or os.path.getmtime(fp),
                "manifest_path": fp,
                "common_dir": d.get("common_dir") or "",
            })
        except Exception:
            continue
    return {"ok": True, "pools": pools}


def get_clean_pool(pool_id, page=1, page_size=48, time_filter=""):
    if not pool_id or "/" in pool_id or "\\" in pool_id or ".." in pool_id:
        return {"ok": False, "error": "无效的清洗池 ID"}
    fp = os.path.join(POOLS_DIR, pool_id + ".json")
    if not os.path.isfile(fp):
        return {"ok": False, "error": "清洗池不存在"}
    with open(fp, "r", encoding="utf-8") as f:
        d = json.load(f)
    # Only the preview API receives these items. Keep the executable frames list absent.
    back_review = is_back_pool(d)
    all_frames = d.get("items" if back_review else "frames") or []
    tf = str(time_filter or "").strip()
    if tf == "day":
        filtered = [x for x in all_frames if x.get("time_tag") == "白天"]
    elif tf == "night":
        filtered = [x for x in all_frames if x.get("time_tag") in ("夜晚", "夜间", "黄昏", "黄昏/阴暗")]
    else:
        filtered = all_frames
    page_size = max(12, min(120, int(page_size or 48)))
    total_pages = max(1, (len(filtered) + page_size - 1) // page_size)
    page = max(1, min(total_pages, int(page or 1)))
    start = (page - 1) * page_size
    page_items = filtered[start:start + page_size]
    if back_review:
        page_items = [dict(item,boxes=[dict(box,engine="TSR",label="Other · 背面",confidence=box.get("confidence",0.))
                                       for box in item.get("boxes",[]) if box.get("subtype")=="back"])
                      for item in page_items]
    return {
        "ok": True,
        "pool": {
            "pool_id": d.get("pool_id"),
            "read_only": back_review,
            "review_only": bool(d.get("review_only")),
            "pool_type": d.get("pool_type"),
            "name": d.get("name"),
            "project": d.get("project"),
            "module": d.get("module"),
            "country": d.get("country"),
            "state": d.get("state") or "done",
            "frame_count": len(all_frames),
            "filtered_total": len(filtered),
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "scanned_count": d.get("scanned_count", 0),
            "dedup_dropped": d.get("dedup_dropped", 0),
            "dedup_ratio": d.get("dedup_ratio", 0.0),
            "quality_summary": d.get("quality_summary"),
            "filters": d.get("filters") or {},
            "created_at": d.get("created_at"),
            "manifest_path": fp,
            "common_dir": d.get("common_dir") or "",
            "sample_frames": page_items,
        },
    }


def delete_clean_pool(pool_id):
    if not pool_id or "/" in pool_id or "\\" in pool_id or ".." in pool_id:
        return {"ok": False, "error": "无效的清洗池 ID"}
    fp = os.path.join(POOLS_DIR, pool_id + ".json")
    if not os.path.isfile(fp):
        return {"ok": False, "error": "清洗池不存在"}
    try:
        with open(fp, encoding="utf-8") as f:
            pool = json.load(f)
    except (OSError, ValueError):
        return {"ok": False, "error": "无法读取清洗池状态，请检查后重试"}
    if is_back_pool(pool):
        return {"ok": False, "error": "标牌背面复核池只读"}
    if pool.get("state") in ("running", "queued"):
        return {"ok": False, "error": "清洗任务仍在运行，无法删除"}
    os.remove(fp)
    return {"ok": True, "deleted": pool_id}


def run_clean_pool(params):
    """Execute zero-copy cleaning against mining.db and save a lightweight manifest."""
    if _strict_tsr(params):
        return start_clean_async(params, "mining", wait=True)
    if not os.path.isfile(MINING_DB):
        return {"ok": False, "error": "未找到 ad_mining 数据库: " + MINING_DB}

    project = str(params.get("project") or "").strip()
    module = str(params.get("module") or "TSR").strip().upper()
    if module not in ("TSR", "OBJ", "GND"):
        module = "TSR"
    country = str(params.get("country") or "FI").strip().upper()
    name = str(params.get("name") or "").strip()
    keyword = str(params.get("keyword") or "").strip()
    min_w = max(0, int(params.get("min_width") or 0))
    min_h = max(0, int(params.get("min_height") or 0))
    dedup = bool(params.get("dedup", True))
    stride = max(1, min(50, int(params.get("stride") or 1)))
    day_quota = max(0, min(10000, int(params.get("day_quota") or 0)))
    dusk_quota = max(0, min(10000, int(params.get("dusk_quota") or 0)))
    night_quota = max(0, min(10000, int(params.get("night_quota") or 0)))
    require_tsr = bool(params.get("require_tsr", False))
    quota_mode = (day_quota > 0 or dusk_quota > 0 or night_quota > 0)
    max_frames = (day_quota + dusk_quota + night_quota) if quota_mode else max(10, min(10000, int(params.get("max_frames") or 500)))
    only_existing = bool(params.get("only_existing", False))

    con = _ro_conn(MINING_DB)
    cur = con.cursor()
    pid = None
    if project:
        row = cur.execute(
            "SELECT id, name FROM projects WHERE name = ? OR display_name = ? LIMIT 1",
            (project, project),
        ).fetchone()
        if not row:
            con.close()
            return {"ok": False, "error": "未找到 Mining 项目: " + project}
        pid, project = row[0], row[1]

    where = ["image_path IS NOT NULL", "image_path != ''"]
    args = []
    if pid is not None:
        where.append("project_id = ?")
        args.append(pid)
    if min_w > 0:
        where.append("(width IS NULL OR width >= ?)")
        args.append(min_w)
    if min_h > 0:
        where.append("(height IS NULL OR height >= ?)")
        args.append(min_h)
    if require_tsr and not params.get("auto_tsr_detect", True):
        where.append("(detections LIKE '%sign%' OR detections LIKE '%tsr%' OR detections LIKE '%stop%' OR ai_tags LIKE '%sign%' OR ai_tags LIKE '%标牌%')")
    if keyword:
        like = "%" + keyword + "%"
        where.append("(image_path LIKE ? OR ai_tags LIKE ? OR final_tags LIKE ? OR detections LIKE ?)")
        args.extend([like, like, like, like])

    # Fetch a bounded candidate window for fast zero-copy filtering (max 12,000 luma reads -> <15s)
    scan_limit = min(max_frames * max(stride, 2) * 3, 12000) if quota_mode else min(max_frames * stride * 4, 20000)
    sql = (
        "SELECT asset_id, image_path, width, height, ai_tags, final_tags, detections, asset_metadata "
        "FROM assets WHERE " + " AND ".join(where) + " LIMIT ?"
    )
    args.append(scan_limit)

    frames = []
    seen_keys = set()
    scanned = 0
    dedup_dropped = 0
    time_dist = {}
    res_dist = {}
    day_got = 0
    dusk_got = 0
    night_got = 0
    progress_cb = params.get("_progress_cb")
    t_start = time.time()

    for asset_id, img_path, w, h, ai_tags, final_tags, det_raw, meta_raw in cur.execute(sql, args):
        if quota_mode and (time.time() - t_start) > 25.0 and len(frames) > 0:
            break
        scanned += 1
        if progress_cb and (scanned % 40 == 0):
            try:
                progress_cb(scanned, len(frames))
            except Exception:
                pass
        if stride > 1 and (scanned - 1) % stride != 0:
            continue
        p = str(img_path or "").strip()
        if not p:
            continue
        if (only_existing or quota_mode) and not os.path.isfile(p):
            continue
        if dedup:
            key = os.path.join(os.path.basename(os.path.dirname(p)), os.path.basename(p))
            if key in seen_keys:
                dedup_dropped += 1
                continue
            seen_keys.add(key)

        boxes = _parse_boxes(det_raw)
        if require_tsr and not params.get("auto_tsr_detect", True):
            has_tsr = any(
                any(sk in (b.get("label") or "").lower() for sk in ("sign", "tsr", "stop", "limit", "标牌", "标志"))
                for b in boxes
            )
            if not has_tsr and boxes:
                continue

        do_luma = quota_mode or (len(frames) < 40)
        t_tag, w_tag = _infer_time_weather(ai_tags, final_tags, meta_raw, p if do_luma else None)

        if quota_mode:
            if t_tag == "白天":
                if day_got >= day_quota:
                    continue
                day_got += 1
            elif t_tag == "黄昏":
                if dusk_got >= dusk_quota:
                    continue
                dusk_got += 1
            elif t_tag == "夜晚":
                if night_got >= night_quota:
                    continue
                night_got += 1
            else:
                continue

        if t_tag != "未知":
            time_dist[t_tag] = time_dist.get(t_tag, 0) + 1
        if w and h:
            rk = "%dx%d" % (int(w), int(h))
            res_dist[rk] = res_dist.get(rk, 0) + 1
        frames.append({
            "asset_id": asset_id,
            "path": p,
            "name": os.path.basename(p),
            "width": int(w or 0),
            "height": int(h or 0),
            "time_tag": t_tag,
            "weather_tag": w_tag,
            "boxes": boxes,
            "tags": (final_tags or ai_tags or "")[:180],
        })
        if quota_mode:
            if day_got >= day_quota and dusk_got >= dusk_quota and night_got >= night_quota:
                break
        elif len(frames) >= max_frames:
            break

    con.close()
    if project and frames:
        if __package__:from . import frame_tags
        else:import frame_tags
        confirmed=frame_tags.confirmed_for_paths(project,(r["path"] for r in frames))
        for r in frames:
            if r["path"] in confirmed:r["frame_tags"]=confirmed[r["path"]]

    if not frames:
        return {
            "ok": False,
            "error": "未筛选出符合条件的原始帧（若开启了必含 TSR 或昼夜配额，请尝试切换「全部项目」跨库筛选）",
            "scanned_count": scanned,
        }

    try:
        common_dir = os.path.commonpath([os.path.dirname(f["path"]) for f in frames[:200]])
    except Exception:
        common_dir = os.path.dirname(frames[0]["path"])

    dedup_ratio = round((dedup_dropped / float(scanned)) * 100.0, 1) if scanned > 0 else 0.0
    quality_summary = {
        "scanned_count": scanned,
        "dedup_dropped": dedup_dropped,
        "dedup_ratio": dedup_ratio,
        "quality_dropped": 0,
        "valid_count": len(frames),
        "require_tsr": require_tsr,
        "day_quota": day_quota,
        "night_quota": night_quota,
        "day_got": day_got,
        "night_got": night_got,
        "time_dist": [{"name": k, "count": v} for k, v in sorted(time_dist.items(), key=lambda kv: -kv[1])],
        "res_dist": [{"name": k, "count": v} for k, v in sorted(res_dist.items(), key=lambda kv: -kv[1])[:5]],
    }

    pool_id = "CLEAN_%s_%s_%s" % (
        module,
        time.strftime("%Y%m%d_%H%M%S"),
        uuid.uuid4().hex[:4].upper(),
    )
    if not name:
        name = "%s · %s 清洗池 (%d帧)" % (project or "全库", module, len(frames))

    os.makedirs(POOLS_DIR, exist_ok=True)
    manifest_path = os.path.join(POOLS_DIR, pool_id + ".json")
    payload = {
        "pool_id": pool_id,
        "name": name,
        "project": project or "ALL",
        "module": module,
        "country": country,
        "zero_copy": True,
        "frame_count": len(frames),
        "scanned_count": scanned,
        "dedup_dropped": dedup_dropped,
        "dedup_ratio": dedup_ratio,
        "quality_dropped": 0,
        "quality_summary": quality_summary,
        "common_dir": common_dir,
        "filters": {
            "keyword": keyword,
            "min_width": min_w,
            "min_height": min_h,
            "dedup": dedup,
            "stride": stride,
            "max_frames": max_frames,
        },
        "created_at": time.time(),
        "frames": frames,
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    return {
        "ok": True,
        "pool": {
            "pool_id": pool_id,
            "name": name,
            "project": payload["project"],
            "module": module,
            "country": country,
            "frame_count": len(frames),
            "scanned_count": scanned,
            "dedup_dropped": dedup_dropped,
            "common_dir": common_dir,
            "manifest_path": manifest_path,
            "created_at": payload["created_at"],
            "zero_copy": True,
        },
    }


_STATS_CACHE = {}


def _pixel_luma(img_path):
    """Fast mean luminance (0..255) on a tiny thumbnail to avoid UTC timestamp mistakes."""
    if not img_path or not os.path.isfile(img_path):
        return None
    try:
        from PIL import Image
        with Image.open(img_path) as im:
            im = im.convert("L").resize((48, 27))
            px = list(im.getdata())
            if not px:
                return None
            return sum(px) / float(len(px))
    except Exception:
        return None


def _infer_time_weather(ai_tags_raw, final_tags_raw, meta_raw, img_path):
    """Extract time-of-day (pixel-verified, never guessed from UTC filename) and weather."""
    text = " ".join([
        str(final_tags_raw or ""),
        str(ai_tags_raw or ""),
    ]).lower()

    time_tag = "未知"
    if any(k in text for k in ("night", "夜间", "夜晚", "黑夜", "dusk", "dawn", "黄昏", "傍晚", "黎明")):
        time_tag = "夜晚"
    elif any(k in text for k in ("day", "白天", "日间", "daytime")):
        time_tag = "白天"
    else:
        luma = _pixel_luma(img_path)
        if luma is not None:
            time_tag = "白天" if luma >= 85.0 else "夜晚"

    weather_tag = "未知"
    if any(k in text for k in ("rain", "雨", "wet", "rainy")):
        weather_tag = "雨天"
    elif any(k in text for k in ("snow", "雪", "fog", "雾")):
        weather_tag = "雾/雪"
    elif any(k in text for k in ("cloud", "overcast", "阴天", "多云")):
        weather_tag = "阴天"
    elif any(k in text for k in ("sun", "clear", "晴天", "晴朗")):
        weather_tag = "晴天"
    else:
        weather_tag = "未标注(待VLM)"

    return time_tag, weather_tag


def _parse_boxes(det_raw):
    """Parse YOLO / TSR boxes from assets.detections JSON."""
    if not det_raw:
        return []
    try:
        d = json.loads(det_raw) if isinstance(det_raw, str) else det_raw
    except Exception:
        return []
    out = []
    if isinstance(d, dict):
        for engine, items in d.items():
            if not isinstance(items, list):
                continue
            for it in items:
                if not isinstance(it, dict):
                    continue
                box = it.get("box") or it.get("bbox")
                if not isinstance(box, list) or len(box) < 4:
                    continue
                out.append({
                    "engine": str(engine),
                    "label": str(it.get("label") or it.get("class") or "obj"),
                    "confidence": round(float(it.get("confidence") or it.get("score") or 0.0), 3),
                    "box": [round(float(x), 1) for x in box[:4]],
                })
    elif isinstance(d, list):
        for it in d:
            if isinstance(it, dict) and isinstance(it.get("box"), list) and len(it["box"]) >= 4:
                out.append({
                    "engine": "det",
                    "label": str(it.get("label") or "obj"),
                    "confidence": round(float(it.get("confidence") or 0.0), 3),
                    "box": [round(float(x), 1) for x in it["box"][:4]],
                })
    return out[:25]


def get_project_stats(project_name, sample_limit=1200):
    """Return bounded-sample distribution (time, weather, YOLO labels) + image/label samples."""
    now = time.time()
    key = "%s:%d" % (project_name or "ALL", sample_limit)
    cached = _STATS_CACHE.get(key)
    if cached and (now - cached["ts"]) < 120:
        return cached["data"]

    if not os.path.isfile(MINING_DB):
        return {"ok": False, "error": "未找到 mining.db"}

    con = _ro_conn(MINING_DB)
    cur = con.cursor()
    pid = None
    total_count = 0
    if project_name:
        row = cur.execute(
            "SELECT id, name FROM projects WHERE name = ? OR display_name = ? LIMIT 1",
            (project_name, project_name),
        ).fetchone()
        if not row:
            con.close()
            return {"ok": False, "error": "未找到项目: " + project_name}
        pid, project_name = row[0], row[1]
        total_count = int(cur.execute("SELECT COUNT(*) FROM assets WHERE project_id = ?", (pid,)).fetchone()[0] or 0)
        q = (
            "SELECT asset_id, image_path, width, height, ai_tags, final_tags, detections, asset_metadata "
            "FROM assets WHERE project_id = ? AND image_path IS NOT NULL LIMIT ?"
        )
        rows = cur.execute(q, (pid, sample_limit)).fetchall()
    else:
        total_count = int(cur.execute("SELECT COUNT(*) FROM assets").fetchone()[0] or 0)
        q = (
            "SELECT asset_id, image_path, width, height, ai_tags, final_tags, detections, asset_metadata "
            "FROM assets WHERE image_path IS NOT NULL LIMIT ?"
        )
        rows = cur.execute(q, (sample_limit,)).fetchall()
    con.close()

    time_dist = {}
    weather_dist = {}
    label_dist = {}
    res_dist = {}
    sign_frames = 0
    samples = []
    luma_stride = max(1, len(rows) // 60)

    for idx_r, (asset_id, img_path, w, h, ai_tags, final_tags, det_raw, meta_raw) in enumerate(rows):
        do_luma = (idx_r % luma_stride == 0) or (len(samples) < 16)
        t_tag, w_tag = _infer_time_weather(ai_tags, final_tags, meta_raw, img_path if do_luma else None)
        if t_tag != "未知":
            time_dist[t_tag] = time_dist.get(t_tag, 0) + 1
        weather_dist[w_tag] = weather_dist.get(w_tag, 0) + 1
        if w and h:
            rk = "%dx%d" % (int(w), int(h))
            res_dist[rk] = res_dist.get(rk, 0) + 1

        boxes = _parse_boxes(det_raw)
        has_sign = False
        for b in boxes:
            lb = b["label"]
            label_dist[lb] = label_dist.get(lb, 0) + 1
            if any(sk in lb.lower() for sk in ("sign", "tsr", "limit", "stop", "标牌", "标志")):
                has_sign = True
        if has_sign:
            sign_frames += 1

        if len(samples) < 16 and img_path and os.path.isfile(img_path):
            samples.append({
                "asset_id": asset_id,
                "path": img_path,
                "name": os.path.basename(img_path),
                "width": int(w or 0),
                "height": int(h or 0),
                "time_tag": t_tag,
                "weather_tag": w_tag,
                "boxes": boxes,
            })

    def _top(d, n=12):
        return [{"name": k, "count": v} for k, v in sorted(d.items(), key=lambda kv: -kv[1])[:n]]

    res = {
        "ok": True,
        "project": project_name or "ALL",
        "total_assets": total_count,
        "sampled": len(rows),
        "sign_frames": sign_frames,
        "time_dist": _top(time_dist, 6),
        "weather_dist": _top(weather_dist, 6),
        "label_dist": _top(label_dist, 12),
        "res_dist": _top(res_dist, 6),
        "samples": samples,
    }
    _STATS_CACHE[key] = {"ts": now, "data": res}
    return res


def _win_to_linux_path(p):
    s = str(p or "").strip()
    if not s:
        return ""
    s = s.replace("\\", "/")
    low = s.lower()
    if low.startswith("w:/"):
        return "/mnt/Data_Platform/" + s[3:]
    if low.startswith("v:/"):
        return "/mnt/logs_new/" + s[3:]
    if low.startswith("z:/"):
        return "/mnt/" + s[3:]
    return s


def _dhash64(im):
    """64-bit difference hash on a grayscale PIL Image for perceptual dedup."""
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


def scan_source_meta(raw_dir):
    """Zero-copy scan: keep source directories/paths for LiDAR, calibration and poses."""
    root = os.path.realpath(_win_to_linux_path(raw_dir or ""))
    clips = []
    if not os.path.isdir(root):
        return {"root": root, "clips": clips, "zero_copy": True}
    seen = set()
    for dirpath, dirnames, filenames in os.walk(root):
        depth = os.path.relpath(dirpath, root).count(os.sep)
        if depth > 4:
            dirnames[:] = []
            continue
        has_lidar = [d for d in dirnames if d.startswith("lidar")]
        has_calib = "parameter_yaml" in dirnames
        if not (has_lidar or has_calib) or dirpath in seen:
            continue
        seen.add(dirpath)
        cdirs = [d for d in dirnames if d.startswith("cam_")]
        label_dirs = [os.path.join(dirpath, d) for d in dirnames if d.startswith("label_lidar")]
        lidar = []
        for ld in has_lidar:
            lp = os.path.join(dirpath, ld)
            try:
                files = [f for f in os.listdir(lp) if f.lower().endswith((".bin", ".las"))]
                lidar.append({"dir": lp, "file_count": len(files), "files": files[:200]})
            except OSError:
                pass
        calib = []
        pp = os.path.join(dirpath, "parameter_yaml")
        if os.path.isdir(pp):
            for base, _, fs in os.walk(pp):
                for f in fs:
                    if f.endswith((".yaml", ".yml")):
                        calib.append(os.path.join(base, f))
        poses = []
        for cand in ("IMU", "ego_trajectory.json", "trajectory_manifest.json", "rtkimu_qj_7683"):
            cp = os.path.join(dirpath, cand)
            if os.path.exists(cp):
                poses.append(cp)
        clips.append({
            "clip_dir": dirpath,
            "camera_dirs": cdirs,
            "label_dirs": label_dirs,
            "lidar": lidar,
            "calibration_yaml": calib[:60],
            "pose_refs": poses,
            "zero_copy": True,
            "readiness": {
                "tsr": bool(cdirs),
                # OBJ reads camera calibration from the paired label XML; IMU/BLF/PCAP
                # are not required. LiDAR + matched labels + camera images are enough.
                "obj": bool(cdirs and lidar and (calib or label_dirs)),
                "gnd": bool(cdirs and lidar and calib and poses),
            },
        })
        if len(clips) >= 100:
            break
    return {"root": root, "clips": clips, "zero_copy": True, "clip_count": len(clips)}


def analyze_raw_dir(params):
    """Zero-copy raw directory scan: stride sampling + dHash perceptual dedup + pixel luma day/night + quality check."""
    if _strict_tsr(params):
        return start_clean_async(params, "raw_dir", wait=True)
    raw_dir = _win_to_linux_path(params.get("source_dir") or "")
    if not raw_dir or not os.path.isdir(raw_dir):
        return {"ok": False, "error": "原始数据目录不存在或不可访问：" + str(params.get("source_dir") or "")}

    module = str(params.get("module") or "TSR").strip().upper()
    if module not in ("TSR", "OBJ", "GND"):
        module = "TSR"
    country = str(params.get("country") or "FI").strip().upper()
    name = str(params.get("name") or "").strip()
    stride = max(1, min(100, int(params.get("stride") or 1)))
    dedup_thresh = max(0, min(20, int(params.get("dedup_threshold") if params.get("dedup_threshold") is not None else 6)))
    day_quota = max(0, min(10000, int(params.get("day_quota") or 0)))
    dusk_quota = max(0, min(10000, int(params.get("dusk_quota") or 0)))
    night_quota = max(0, min(10000, int(params.get("night_quota") or 0)))
    quota_mode = (day_quota > 0 or dusk_quota > 0 or night_quota > 0)
    max_frames = (day_quota + dusk_quota + night_quota) if quota_mode else max(10, min(5000, int(params.get("max_frames") or 500)))

    from PIL import Image

    img_exts = (".jpg", ".jpeg", ".png")
    vid_exts = (".avi", ".mp4", ".mkv", ".mov")
    all_imgs = []
    video_count = 0
    for root, _dirs, files in os.walk(raw_dir):
        for fn in sorted(files):
            low = fn.lower()
            if low.endswith(img_exts):
                all_imgs.append(os.path.join(root, fn))
            elif low.endswith(vid_exts):
                video_count += 1
        if len(all_imgs) >= max_frames * stride * 3:
            break

    if not all_imgs:
        msg = "目录下未发现图片文件"
        if video_count > 0:
            msg += "（发现 %d 个视频文件，请先使用 ad_mining 抽帧或指定抽帧后图片目录）" % video_count
        return {"ok": False, "error": msg}

    scanned = 0
    dedup_dropped = 0
    quality_dropped = 0
    kept_hashes = []
    frames = []
    time_dist = {}
    res_dist = {}
    day_got = 0
    dusk_got = 0
    night_got = 0

    for idx, fp in enumerate(all_imgs):
        if stride > 1 and (idx % stride) != 0:
            continue
        scanned += 1
        try:
            with Image.open(fp) as im:
                w, h = im.size
                small = im.convert("L").resize((48, 27))
                px = list(small.getdata())
                luma = sum(px) / float(len(px)) if px else 0.0
                if w < 320 or h < 240 or luma < 8.0:
                    quality_dropped += 1
                    continue
                dh = _dhash64(im)
        except Exception:
            quality_dropped += 1
            continue

        if dedup_thresh > 0 and any(_hamming(dh, kh) <= dedup_thresh for kh in kept_hashes[-64:]):
            dedup_dropped += 1
            continue
        kept_hashes.append(dh)

        if luma >= 85.0:
            t_tag = "白天"
        elif luma >= 48.0:
            t_tag = "黄昏"
        else:
            t_tag = "夜晚"

        if quota_mode:
            if t_tag == "白天":
                if day_got >= day_quota:
                    continue
                day_got += 1
            elif t_tag == "黄昏":
                if dusk_got >= dusk_quota:
                    continue
                dusk_got += 1
            elif t_tag == "夜晚":
                if night_got >= night_quota:
                    continue
                night_got += 1
            else:
                continue

        time_dist[t_tag] = time_dist.get(t_tag, 0) + 1
        rk = "%dx%d" % (w, h)
        res_dist[rk] = res_dist.get(rk, 0) + 1

        frames.append({
            "asset_id": "raw_%d" % idx,
            "path": fp,
            "name": os.path.basename(fp),
            "width": w,
            "height": h,
            "luma": round(luma, 1),
            "time_tag": t_tag,
            "weather_tag": "原图直读",
            "boxes": [],
        })
        if quota_mode:
            if day_got >= day_quota and dusk_got >= dusk_quota and night_got >= night_quota:
                break
        elif len(frames) >= max_frames:
            break

    if not frames:
        return {"ok": False, "error": "全部样本均被质量/去重过滤，请调小去重阈值或检查原图"}

    dedup_ratio = round((dedup_dropped / float(scanned)) * 100.0, 1) if scanned > 0 else 0.0
    pool_id = "CLEAN_%s_%s_%s" % (module, time.strftime("%Y%m%d_%H%M%S"), uuid.uuid4().hex[:4].upper())
    if not name:
        name = "%s · 零拷贝清洗池 (%d帧)" % (os.path.basename(raw_dir.rstrip("/")) or "原目录", len(frames))

    os.makedirs(POOLS_DIR, exist_ok=True)
    manifest_path = os.path.join(POOLS_DIR, pool_id + ".json")
    quality_summary = {
        "scanned_count": scanned,
        "dedup_dropped": dedup_dropped,
        "dedup_ratio": dedup_ratio,
        "quality_dropped": quality_dropped,
        "valid_count": len(frames),
        "video_count": video_count,
        "time_dist": [{"name": k, "count": v} for k, v in sorted(time_dist.items(), key=lambda kv: -kv[1])],
        "res_dist": [{"name": k, "count": v} for k, v in sorted(res_dist.items(), key=lambda kv: -kv[1])[:5]],
    }
    payload = {
        "pool_id": pool_id,
        "name": name,
        "project": os.path.basename(raw_dir.rstrip("/")) or raw_dir,
        "module": module,
        "country": country,
        "zero_copy": True,
        "frame_count": len(frames),
        "scanned_count": scanned,
        "dedup_dropped": dedup_dropped,
        "dedup_ratio": dedup_ratio,
        "quality_dropped": quality_dropped,
        "quality_summary": quality_summary,
        "common_dir": raw_dir,
        "source_meta": scan_source_meta(raw_dir),
        "filters": {"source_dir": raw_dir, "stride": stride, "dedup_threshold": dedup_thresh, "max_frames": max_frames},
        "created_at": time.time(),
        "frames": frames,
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    return {"ok": True, "pool": {k: v for k, v in payload.items() if k != "frames"}, "samples": frames[:16]}


import threading as _threading


def _write_pool_atomic(manifest_path, payload):
    os.makedirs(os.path.dirname(manifest_path), exist_ok=True)
    tmp = manifest_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False)
    os.replace(tmp, manifest_path)


def _strict_tsr(params):
    return (str(params.get("module") or "TSR").strip().upper() == "TSR"
            and params.get("require_tsr", True) and params.get("auto_tsr_detect", True))


def start_clean_async(params, mode="mining", wait=False):
    """Start a zero-copy cleaning job in a background thread and track live progress in POOLS_DIR."""
    module = str(params.get("module") or "TSR").strip().upper()
    if module not in ("TSR", "OBJ", "GND"):
        module = "TSR"
    country = str(params.get("country") or "FI").strip().upper()
    project = str(params.get("project") or os.path.basename(_win_to_linux_path(params.get("source_dir") or "").rstrip("/")) or "全库").strip()
    day_q = max(0, int(params.get("day_quota") or 0))
    dusk_q = max(0, int(params.get("dusk_quota") or 0))
    night_q = max(0, int(params.get("night_quota") or 0))
    target_total = (day_q + dusk_q + night_q) if (day_q > 0 or dusk_q > 0 or night_q > 0) else max(1, int(params.get("max_frames") or 500))
    if params.get("project_selection"):
        import clip_flow
        for key, maximum in (("day_quota",1000 if module!="TSR" else 10000),
                             ("night_quota",1000 if module!="TSR" else 10000),
                             ("max_frames",1000 if module!="TSR" else 10000)):
            value=params.get(key)
            if value is not None and (isinstance(value,bool) or float(value)!=int(value) or not 0<=int(value)<=maximum):
                raise ValueError("生产配额必须是有效整数")
        if not clip_flow.project_selection_count(project, params.get("tag_filters")):
            raise ValueError("没有符合条件的已判定 Clip")
    sensor_pool = module in ("OBJ", "GND") and bool(params.get("project_selection"))
    if sensor_pool and target_total > 1000:
        raise ValueError("单次最多选择 1000 段完整 Clip")
    pool_id = "CLEAN_%s_%s_%s" % (module, time.strftime("%Y%m%d_%H%M%S"), uuid.uuid4().hex[:4].upper())
    name = str(params.get("name") or "").strip() or ("%s · %s 生产池 (%d%s)" % (project, module, target_total, "段" if sensor_pool else "帧"))

    os.makedirs(POOLS_DIR, exist_ok=True)
    manifest_path = os.path.join(POOLS_DIR, pool_id + ".json")
    now_ts = time.time()
    init_payload = {
        "pool_id": pool_id,
        "name": name,
        "project": project,
        "module": module,
        "country": country,
        "state": "running",
        "zero_copy": True,
        "frame_count": 0,
        "target_frames": target_total,
        "scanned_count": 0,
        "dedup_dropped": 0,
        "dedup_ratio": 0.0,
        "quality_dropped": 0,
        "error": "",
        "common_dir": _win_to_linux_path(params.get("source_dir") or ""),
        "source_meta": scan_source_meta(params["source_dir"]) if params.get("source_dir") else {"zero_copy": True},
        "filters": params,
        "created_at": now_ts,
        "frames": [],
    }
    if sensor_pool:
        init_payload.update(target_clips=target_total, clip_count=0, target_frames=0)
    _write_pool_atomic(manifest_path, init_payload)

    import subprocess
    py_bin = "/opt/ad_mining/venv/bin/python"
    if not os.path.isfile(py_bin):
        py_bin = "python3"
    script = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_tsr_detect_pool.py"))
    cmd = [py_bin, script, "--manifest", manifest_path, "--stream", "--conf", "0.25"]
    if sensor_pool:
        cmd = [py_bin, os.path.join(os.path.dirname(script), "sensor_pool.py"), manifest_path]
    try:
        worker = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as exc:
        init_payload.update(state="failed", error=str(exc))
        _write_pool_atomic(manifest_path, init_payload)
        return {"ok": False, "error": str(exc)}

    def finish():
        code = worker.wait()
        with open(manifest_path, encoding="utf8") as f:
            result = json.load(f)
        if result.get("state") == "running":
            result.update(state="failed", error="清洗进程异常退出 (%d)" % code)
            _write_pool_atomic(manifest_path, result)
        return result

    if wait:
        result = finish()
        result.pop("frames", None)
        result["manifest_path"] = manifest_path
        return {"ok": result["state"] == "done", "pool": result, "error": result.get("error", "")}
    _threading.Thread(target=finish, daemon=True).start()
    return {"ok": True, "pool_id": pool_id, "pool": {k: v for k, v in init_payload.items() if k != "frames"}}


def list_clean_tasks_for_summary(offset=0, limit=100):
    """Expose cleaning jobs in /api/tasks/summary format for Task Center."""
    os.makedirs(POOLS_DIR, exist_ok=True)
    out = []
    files = sorted(glob.glob(os.path.join(POOLS_DIR, "*.json")), key=os.path.getmtime, reverse=True)
    offset = max(0, int(offset))
    limit = max(1, min(200, int(limit)))
    for fp in files[offset:offset + limit]:
        if os.path.basename(fp).startswith("_"):
            continue
        try:
            with open(fp, "r", encoding="utf-8") as f:
                d = json.load(f)
            st = d.get("state") or "done"
            fc = int(d.get("clip_count") if d.get("target_clips") else d.get("frame_count") or len(d.get("frames") or []))
            tf = int(d.get("target_clips") or d.get("target_frames") or fc or 1)
            out.append({
                "job": d.get("pool_id") or os.path.splitext(os.path.basename(fp))[0],
                "name": d.get("name") or "",
                "module": "CLEAN",
                "target_module": d.get("module") or "TSR",
                "state": st,
                "created": float(d.get("created_at") or os.path.getmtime(fp)),
                "frames": tf,
                "done": fc if d.get("tsr_policy") or st != "done" else max(fc, tf),
                "output_count": fc,
                "scanned": int(d.get("scanned_count") or 0),
                "source": d.get("common_dir") or fp,
                "country": d.get("country") or "",
                "error": d.get("error") or "",
                "dataset": "去重 %.1f%% · %s" % (float(d.get("dedup_ratio") or 0.0), d.get("project") or ""),
            })
        except Exception:
            continue
    return out


def start_tsr_detect_pool(pool_id, conf=0.25, filter_empty=False):
    """Spawn /opt/ad_mining/venv/bin/python tools/run_tsr_detect_pool.py asynchronously."""
    if not pool_id or "/" in pool_id or "\\" in pool_id or ".." in pool_id:
        return {"ok": False, "error": "无效的清洗池 ID"}
    fp = os.path.join(POOLS_DIR, pool_id + ".json")
    if not os.path.isfile(fp):
        return {"ok": False, "error": "清洗池不存在"}
    with open(fp, encoding="utf8") as stream:
        pool = json.load(stream)
    if pool.get("review_only") or is_back_pool(pool):
        return {"ok": False, "error": "复核池不能用于正面检测"}
    if pool.get("tsr_policy") or pool.get("state") in ("running", "queued"):
        return {"ok": False, "error": "运行中或已按替换标准质检的清洗池不能覆盖检测，请新建任务"}
    import subprocess
    py_bin = "/opt/ad_mining/venv/bin/python"
    if not os.path.isfile(py_bin):
        py_bin = "python3"
    script = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "run_tsr_detect_pool.py"))
    cmd = [py_bin, script, "--manifest", fp, "--conf", str(float(conf or 0.25))]
    if filter_empty:
        cmd.append("--filter-empty")
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"ok": True, "pool_id": pool_id, "state": "running"}


def stop_clean_pool(pool_id):
    """Gracefully stop a running cleaning job and finalize all frames collected so far as 'done'."""
    if not pool_id or "/" in pool_id or "\\" in pool_id or ".." in pool_id:
        return {"ok": False, "error": "无效的清洗池 ID"}
    fp = os.path.join(POOLS_DIR, pool_id + ".json")
    if not os.path.isfile(fp):
        return {"ok": False, "error": "清洗池不存在"}

    with open(fp, encoding="utf8") as stream:
        if is_back_pool(json.load(stream)):
            return {"ok": False, "error": "标牌背面复核池只读"}

    # Signal graceful stop file first, then terminate worker process if still running
    stop_flag = fp + ".stop"
    try:
        with open(stop_flag, "w", encoding="utf-8") as sf:
            sf.write("1")
    except Exception:
        pass

    import subprocess
    try:
        subprocess.run(["pkill", "-TERM", "-f", pool_id + ".json"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass
    time.sleep(0.6)
    try:
        if os.path.isfile(stop_flag):
            os.remove(stop_flag)
    except Exception:
        pass

    with open(fp, "r", encoding="utf-8") as f:
        d = json.load(f)

    frames = d.get("frames") or []
    time_dist = {}
    res_dist = {}
    total_signs = 0
    tsr_frames = 0
    for fr in frames:
        tt = fr.get("time_tag") or "未知"
        time_dist[tt] = time_dist.get(tt, 0) + 1
        if fr.get("width") and fr.get("height"):
            rk = "%dx%d" % (int(fr["width"]), int(fr["height"]))
            res_dist[rk] = res_dist.get(rk, 0) + 1
        bx = fr.get("boxes") or []
        if bx:
            tsr_frames += 1
            total_signs += len(bx)

    if frames and not d.get("common_dir"):
        try:
            d["common_dir"] = os.path.commonpath([os.path.dirname(x["path"]) for x in frames[:200]])
        except Exception:
            d["common_dir"] = os.path.dirname(frames[0]["path"])

    scanned = int(d.get("scanned_count") or len(frames))
    dedup_dropped = int(d.get("dedup_dropped") or 0)
    dedup_ratio = round((dedup_dropped / float(max(1, scanned))) * 100.0, 1)

    d["frame_count"] = len(frames)
    d["dedup_ratio"] = dedup_ratio
    d["stopped_early"] = True
    d["state"] = "done" if len(frames) > 0 else "failed"
    if len(frames) == 0:
        d["error"] = "已人工截停（尚未产出有效帧）"
    d["quality_summary"] = {
        "scanned_count": scanned,
        "dedup_dropped": dedup_dropped,
        "dedup_ratio": dedup_ratio,
        "quality_dropped": int(d.get("quality_dropped") or 0),
        "valid_count": len(frames),
        "stopped_early": True,
        "tsr_sign_total": total_signs,
        "tsr_frame_count": tsr_frames,
        "time_dist": [{"name": k, "count": v} for k, v in sorted(time_dist.items(), key=lambda kv: -kv[1])],
        "res_dist": [{"name": k, "count": v} for k, v in sorted(res_dist.items(), key=lambda kv: -kv[1])[:5]],
    }
    _write_pool_atomic(fp, d)
    return {"ok": True, "pool_id": pool_id, "frame_count": len(frames), "state": d["state"]}
