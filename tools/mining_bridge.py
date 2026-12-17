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

    res = {
        "ok": True,
        "available": True,
        "db_path": MINING_DB,
        "total_assets": total_assets,
        "projects": projects,
    }
    _PROJECTS_CACHE["ts"] = now
    _PROJECTS_CACHE["data"] = res
    return res


def list_clean_pools():
    os.makedirs(POOLS_DIR, exist_ok=True)
    pools = []
    for fp in sorted(glob.glob(os.path.join(POOLS_DIR, "*.json")), key=os.path.getmtime, reverse=True):
        try:
            with open(fp, "r", encoding="utf-8") as f:
                d = json.load(f)
            pools.append({
                "pool_id": d.get("pool_id") or os.path.splitext(os.path.basename(fp))[0],
                "name": d.get("name") or "",
                "project": d.get("project") or "",
                "module": d.get("module") or "TSR",
                "country": d.get("country") or "",
                "frame_count": int(d.get("frame_count") or len(d.get("frames") or [])),
                "scanned_count": int(d.get("scanned_count") or 0),
                "dedup_dropped": int(d.get("dedup_dropped") or 0),
                "zero_copy": True,
                "filters": d.get("filters") or {},
                "created_at": d.get("created_at") or os.path.getmtime(fp),
                "manifest_path": fp,
                "common_dir": d.get("common_dir") or "",
            })
        except Exception:
            continue
    return {"ok": True, "pools": pools}


def get_clean_pool(pool_id):
    if not pool_id or "/" in pool_id or "\\" in pool_id or ".." in pool_id:
        return {"ok": False, "error": "无效的清洗池 ID"}
    fp = os.path.join(POOLS_DIR, pool_id + ".json")
    if not os.path.isfile(fp):
        return {"ok": False, "error": "清洗池不存在"}
    with open(fp, "r", encoding="utf-8") as f:
        d = json.load(f)
    frames = d.get("frames") or []
    return {
        "ok": True,
        "pool": {
            "pool_id": d.get("pool_id"),
            "name": d.get("name"),
            "project": d.get("project"),
            "module": d.get("module"),
            "country": d.get("country"),
            "frame_count": len(frames),
            "scanned_count": d.get("scanned_count", 0),
            "dedup_dropped": d.get("dedup_dropped", 0),
            "filters": d.get("filters") or {},
            "created_at": d.get("created_at"),
            "manifest_path": fp,
            "common_dir": d.get("common_dir") or "",
            "sample_frames": frames[:24],
        },
    }


def delete_clean_pool(pool_id):
    if not pool_id or "/" in pool_id or "\\" in pool_id or ".." in pool_id:
        return {"ok": False, "error": "无效的清洗池 ID"}
    fp = os.path.join(POOLS_DIR, pool_id + ".json")
    if not os.path.isfile(fp):
        return {"ok": False, "error": "清洗池不存在"}
    os.remove(fp)
    return {"ok": True, "deleted": pool_id}


def run_clean_pool(params):
    """Execute zero-copy cleaning against mining.db and save a lightweight manifest."""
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
    max_frames = max(10, min(10000, int(params.get("max_frames") or 500)))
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
    if keyword:
        like = "%" + keyword + "%"
        where.append("(image_path LIKE ? OR ai_tags LIKE ? OR final_tags LIKE ? OR detections LIKE ?)")
        args.extend([like, like, like, like])

    # Fetch a bounded candidate window for fast zero-copy filtering
    scan_limit = min(max_frames * stride * 4, 80000)
    sql = (
        "SELECT asset_id, image_path, width, height, ai_tags, final_tags "
        "FROM assets WHERE " + " AND ".join(where) + " LIMIT ?"
    )
    args.append(scan_limit)

    frames = []
    seen_keys = set()
    scanned = 0
    dedup_dropped = 0
    idx = 0

    for asset_id, img_path, w, h, ai_tags, final_tags in cur.execute(sql, args):
        scanned += 1
        if stride > 1 and (scanned - 1) % stride != 0:
            continue
        p = str(img_path or "").strip()
        if not p:
            continue
        if only_existing and not os.path.isfile(p):
            continue
        if dedup:
            # Fast zero-copy dedup key: normalized filename + parent dir
            key = os.path.join(os.path.basename(os.path.dirname(p)), os.path.basename(p))
            if key in seen_keys:
                dedup_dropped += 1
                continue
            seen_keys.add(key)
        frames.append({
            "asset_id": asset_id,
            "path": p,
            "width": int(w or 0),
            "height": int(h or 0),
            "tags": (final_tags or ai_tags or "")[:180],
        })
        idx += 1
        if len(frames) >= max_frames:
            break

    con.close()

    if not frames:
        return {
            "ok": False,
            "error": "未筛选出符合条件的原始帧（请放宽关键词或分辨率条件）",
            "scanned_count": scanned,
        }

    # Compute common parent directory so TSR workbench can also inspect it directly
    try:
        common_dir = os.path.commonpath([os.path.dirname(f["path"]) for f in frames[:200]])
    except Exception:
        common_dir = os.path.dirname(frames[0]["path"])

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


def _infer_time_weather(ai_tags_raw, final_tags_raw, meta_raw, img_path):
    """Extract time-of-day and weather from tags, metadata, or video filename."""
    text = " ".join([
        str(final_tags_raw or ""),
        str(ai_tags_raw or ""),
        str(img_path or ""),
    ]).lower()

    time_tag = "未知"
    if any(k in text for k in ("night", "夜间", "夜晚", "黑夜", "dark")):
        time_tag = "夜间"
    elif any(k in text for k in ("dusk", "dawn", "黄昏", "傍晚", "黎明", "sunset")):
        time_tag = "黄昏/黎明"
    elif any(k in text for k in ("day", "白天", "日间", "daytime")):
        time_tag = "白天"
    else:
        # Infer from timestamp HHMMSS in filename/metadata (e.g. _215252_ -> 21:52 -> 夜间)
        import re
        m = re.search(r"202\d{5}[_-](\d{2})\d{4}", str(meta_raw or "") + " " + str(img_path or ""))
        if m:
            hh = int(m.group(1))
            if 6 <= hh <= 17:
                time_tag = "白天"
            elif hh in (18, 19, 5):
                time_tag = "黄昏/黎明"
            else:
                time_tag = "夜间"

    weather_tag = "未知"
    if any(k in text for k in ("rain", "雨", "wet", "rainy")):
        weather_tag = "雨天"
    elif any(k in text for k in ("snow", "雪", "fog", "雾")):
        weather_tag = "雾/雪"
    elif any(k in text for k in ("cloud", "overcast", "阴天", "多云")):
        weather_tag = "阴天"
    elif any(k in text for k in ("sun", "clear", "晴天", "晴朗")):
        weather_tag = "晴天"
    elif time_tag in ("白天", "夜间", "黄昏/黎明"):
        weather_tag = "正常/晴"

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

    for asset_id, img_path, w, h, ai_tags, final_tags, det_raw, meta_raw in rows:
        t_tag, w_tag = _infer_time_weather(ai_tags, final_tags, meta_raw, img_path)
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
