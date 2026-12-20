#!/usr/bin/env python3
"""Clip side-pilot for static-obstacle and event candidates.

Writes ONLY to the sidecar directory  <CLIP_FLOW_DIR>/pilot/ .
Never writes clips.db, verified_facet, review_facet, clip_final_tags or label_dict.
All observations are observed/pending candidates, never verified.

Models:
  static_obstacles : YOLO-World v2 open-vocabulary boxes on 8 evenly spaced frames
  events           : Qwen2-VL free-form temporal description on the same 8 frames
"""
import argparse
import gc
import html
import json
import os
import random
import re
import sqlite3
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(os.environ.get("CLIP_FLOW_DIR", "/data/avsynth/state/clip_flow"))
DB = ROOT / "clips.db"
PILOT = ROOT / "pilot"
RUN_ID = os.environ.get("CLIP_PILOT_RUN_ID", "pilot-20261220-01")
SEED = 20261220
K = 8
OBSERVED_CONF = 0.15
RAW_CONF = 0.03
YOLO_WEIGHT = "/opt/ad_mining/yolov8l-worldv2.pt"
QWEN_MODEL = "Qwen/Qwen2-VL-2B-Instruct"
QWEN_MAX_NEW = 300
QWEN_MAX_PIXELS = 224 * 28 * 28
POLICY = "clip-pilot-observed-v1"

PROMPTS = [
    ("traffic cone", "锥桶", "cone"),
    ("water-filled barrier", "水马", "waterbarrier"),
    ("bollard", "路桩", "bollard"),
    ("crash barrel", "防撞桶", "crashbarrel"),
    ("concrete barrier", "隔离墩", "island"),
    ("construction fence", "施工围挡", "fence"),
    ("traffic delineator post", "警示柱", "post"),
    ("guardrail", "护栏", "guardrail"),
    ("parking wheel stop", "停车挡车器", "wheelstop"),
    ("roadblock", "路障", "roadblock"),
    ("construction vehicle", "施工机械", "constrveh"),
    ("construction sign", "施工牌", "constsign"),
]
LABEL_BY_PROMPT = {p: cn for p, cn, short in PROMPTS}

EVENT_PICK = ["行人横穿", "摩托车横穿", "非机动车横穿", "行人进入车道", "行人离开车道", "非机动车进入车道"]
RANDOM_PER_PROJECT = ["Oversea_南美", "Oversea_东南亚", "Oversea_欧洲"]


def ro_conn():
    con = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA query_only=ON")
    return con


def jdump(obj, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def build_sample():
    """Deterministic stratified sample from ClipFlow's already-verified-done clips."""
    con = ro_conn()
    usable = {}
    for r in con.execute(
        """SELECT c.id,c.project,c.name,c.n,c.src_hash
           FROM clips c JOIN evidence_queue q ON q.id=c.id
           WHERE c.active=1 AND q.state='done' AND q.context_state='done' AND c.n>=12"""
    ):
        usable[r["id"]] = dict(r)
    rng = random.Random(SEED)
    picked = []
    chosen = set()

    def add(uid, reason):
        row = usable.get(uid)
        if not row or uid in chosen:
            return False
        chosen.add(uid)
        picked.append(dict(row, selection=reason))
        return True

    for label in EVENT_PICK:
        cands = sorted(
            r[0] for r in con.execute("SELECT id FROM verified_facet WHERE dim='events' AND val=?", (label,))
            if r[0] in usable and r[0] not in chosen
        )
        if cands:
            add(rng.choice(cands), "已有事件标签：" + label)

    for project in RANDOM_PER_PROJECT:
        pool = sorted(uid for uid, row in usable.items() if row["project"] == project and uid not in chosen)
        rng.shuffle(pool)
        for uid in pool[:2]:
            add(uid, "随机对照（%s）" % project)

    # If a random cell had no rows, fill from the rest deterministically.
    if len(picked) < 12:
        rest = sorted(uid for uid in usable if uid not in chosen)
        rng.shuffle(rest)
        for uid in rest[: 12 - len(picked)]:
            add(uid, "随机补位")

    for row in picked:
        uid = row["id"]
        row["existing_verified"] = {
            d: sorted(r[0] for r in con.execute("SELECT val FROM verified_facet WHERE id=? AND dim=?", (uid, d)))
            for d in ("events", "static_obstacles", "objects", "traffic_sign", "time")
        }
        row["existing_observed"] = {
            d: sorted(r[0] for r in con.execute("SELECT val FROM review_facet WHERE id=? AND dim=?", (uid, d)))
            for d in ("events", "static_obstacles")
        }
    con.close()
    return picked


def load_clip(uid):
    con = ro_conn()
    row = con.execute(
        "SELECT c.id,c.project,c.name,c.n,c.src_hash,c.tags,d.payload FROM clips c JOIN detail d USING(id) WHERE c.id=? AND c.active=1",
        (uid,),
    ).fetchone()
    if not row:
        raise ValueError("Clip missing")
    detail = json.loads(zlib.decompress(row["payload"]))
    ev = con.execute("SELECT evidence,confirmed FROM evidence_records WHERE id=? AND source_hash=?", (uid, row["src_hash"])).fetchone()
    con.close()
    if not ev:
        raise ValueError("evidence record missing")
    stored = json.loads(zlib.decompress(ev["evidence"]))
    frames = (stored.get("detection") or stored).get("frames") or []
    if len(frames) != len(detail.get("frame_paths") or []) or len(frames) != row["n"]:
        raise ValueError("frame count mismatch evidence=%d detail=%d n=%d" % (len(frames), len(detail.get("frame_paths") or []), row["n"]))
    n = len(frames)
    if n >= K:
        positions = sorted(set(round(i * (n - 1) / (K - 1)) for i in range(K)))
    else:
        positions = list(range(n))
    return dict(row=dict(row), detail=detail, frames=frames, sample_positions=positions,
                confirmed=json.loads(ev["confirmed"]))


def frame_positions(clip):
    out = []
    for pos, fi in enumerate(clip["sample_positions"], 1):
        out.append((pos, fi, clip["frames"][fi]))
    return out


def read_image(evidence_frame):
    import clip_evidence
    img = clip_evidence.read_matching_frame(evidence_frame)
    if img is None:
        raise ValueError("frame unreadable: " + str(evidence_frame.get("path")))
    return img


def draw_dets(img, dets, raw_conf=RAW_CONF):
    import cv2
    out = img.copy()
    h, w = out.shape[:2]
    for d in dets:
        if d["score"] < raw_conf:
            continue
        x1, y1, x2, y2 = d["box_xyxy"]
        color = (40, 200, 40) if d["score"] >= OBSERVED_CONF else (0, 180, 255)
        cv2.rectangle(out, (int(x1), int(y1)), (int(x2), int(y2)), color, 2)
        text = "%s %.2f" % (d["short"], d["score"])
        ty = max(18, int(y1) - 6)
        cv2.putText(out, text, (int(x1), ty), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2, cv2.LINE_AA)
    return out


def make_sheet(tiles, out_path, cols=4, tile_w=480):
    """tiles: list of RGB PIL images already annotated. Compose with a small header."""
    from PIL import Image, ImageDraw, ImageFont
    if not tiles:
        return
    first = tiles[0]
    tile_h = round(first.height * tile_w / first.width)
    gap = 8
    rows = (len(tiles) + cols - 1) // cols
    head_h = 30
    sheet = Image.new("RGB", (cols * tile_w + (cols + 1) * gap, rows * (tile_h + head_h) + (rows + 1) * gap), (24, 26, 30))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20)
    except Exception:
        font = ImageFont.load_default()
    for i, tile in enumerate(tiles):
        r, c = divmod(i, cols)
        x = gap + c * (tile_w + gap)
        y = gap + r * (tile_h + head_h + gap)
        draw.text((x + 4, y + 2), "frame position %d/%d" % (i + 1, len(tiles)), fill=(220, 224, 230), font=font)
        sheet.paste(tile.resize((tile_w, tile_h)), (x, y + head_h))
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, quality=88)
    return out_path


def run_yolo(sample, results, review_root):
    os.environ.setdefault("YOLO_OFFLINE", "1")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    import torch
    import cv2
    import numpy as np
    from PIL import Image
    from ultralytics import YOLO

    t = time.time()
    model = YOLO(YOLO_WEIGHT)
    model.set_classes([p for p, cn, s in PROMPTS])
    names = {int(k): str(v) for k, v in model.names.items()}
    results["yolo_load_seconds"] = round(time.time() - t, 1)

    for idx, item in enumerate(sample):
        uid = item["id"]
        entry = results["clips"][uid]
        try:
            clip = entry["_clip"]
            frames = frame_positions(clip)
            imgs = []
            for pos, fi, f in frames:
                im = read_image(f)
                imgs.append(im)
            t = time.time()
            pred = model.predict(imgs, conf=RAW_CONF, imgsz=960, device=0, verbose=False)
            entry["yolo_seconds"] = round(time.time() - t, 1)
            raw = []
            for (pos, fi, f), r, img in zip(frames, pred, imgs):
                h, w = img.shape[:2]
                boxes = r.boxes
                if boxes is None:
                    continue
                xs = boxes.xyxy.cpu().tolist()
                cs = boxes.conf.cpu().tolist()
                cls = boxes.cls.cpu().tolist()
                for xyxy, score, c in zip(xs, cs, cls):
                    prompt = names.get(int(c), str(int(c)))
                    raw.append(dict(frame_pos=pos, frame_index=fi, prompt=prompt,
                                    label=LABEL_BY_PROMPT.get(prompt, prompt), short=next((s for p, cn, s in PROMPTS if p == prompt), "obj"),
                                    score=round(float(score), 4),
                                    box_xyxy=[round(float(v), 1) for v in xyxy],
                                    box_norm=[round(float(xyxy[0]) / w, 5), round(float(xyxy[1]) / h, 5),
                                              round(float(xyxy[2]) / w, 5), round(float(xyxy[3]) / h, 5)]))
            raw.sort(key=lambda d: -d["score"])
            entry["yolo_raw"] = raw
            # save review frames
            short = uid[:12]
            fdir = Path(review_root) / "frames" / short
            fdir.mkdir(parents=True, exist_ok=True)
            tiles = []
            for (pos, fi, f), img in zip(frames, imgs):
                dets = [d for d in raw if d["frame_pos"] == pos]
                ann = draw_dets(img, dets)
                ann_rgb = cv2.cvtColor(ann, cv2.COLOR_BGR2RGB)
                pil = Image.fromarray(ann_rgb)
                ww = 960
                pil = pil.resize((ww, round(pil.height * ww / pil.width)))
                pil.save(fdir / ("f%02d.jpg" % pos), quality=86)
                tiles.append(pil)
            entry["sheet"] = str((Path(review_root) / "sheets" / ("%02d_%s.jpg" % (idx + 1, short))).relative_to(PILOT))
            make_sheet(tiles, PILOT / entry["sheet"])
            entry["yolo_observed"] = aggregate_obstacles(raw)
        except Exception as exc:
            entry["yolo_error"] = "%s: %s" % (type(exc).__name__, exc)
            print("YOLO error", uid[:12], entry["yolo_error"], flush=True)
    try:
        del model
    except Exception:
        pass
    gc.collect()
    torch.cuda.empty_cache()
    return names


def aggregate_obstacles(raw):
    by = {}
    for d in raw:
        by.setdefault(d["label"], []).append(d)
    out = []
    for label, dets in sorted(by.items(), key=lambda kv: -max(x["score"] for x in kv[1])):
        best = max(x["score"] for x in dets)
        if best < OBSERVED_CONF:
            continue
        frames = sorted(set(x["frame_pos"] for x in dets))
        out.append(dict(dim="static_obstacles", label=label, score=best,
                        confidence=None, evidence_frames=frames,
                        description="YOLO-World v2 候选；最高分 %.3f，命中 %d 帧/%d 个框" % (best, len(frames), len(dets)),
                        evidence=dict(detections=dets)))
    return out


QWEN_PROMPT = """你是自动驾驶数据标注助手。下面按时间顺序给出同一段行车视频的 {k} 帧画面（帧1最早，帧{k}最晚）。
只输出一个短 JSON 对象，不要 markdown，不要解释。格式：
{{"summary":"不超过30字的概括","events":[{{"label":"简短中文事件名","description":"不超过40字，写明哪个目标、做了什么、依据哪些帧","frames":[2,5],"confidence":"high|medium|low"}}],"uncertain":["不确定的点"]}}
规则：
- 只写画面中可见的动态事件（例如：车辆变道、加塞、刹车、停车等待、行人横穿、非机动车进入车道、拥堵等）。正常的“前车在行驶”不算事件。
- 最多3个事件，同一事件只写一次；没有明确事件时 events 返回空数组。
- 不要猜测车速或意图；不确定时在 uncertain 里说明。
- frames 用 1 到 {k} 的帧号。"""


def strip_fences(raw):
    s = (raw or "").strip()
    s = re.sub(r"^```[a-zA-Z0-9_-]*\s*", "", s)
    s = re.sub(r"\s*```\s*$", "", s)
    return s.strip()


def parse_qwen(raw):
    s = strip_fences(raw)
    if not s:
        return {"_parse_error": "empty output"}
    candidates = [s]
    i, j = s.find("{"), s.rfind("}")
    if i >= 0 and j > i:
        candidates.append(s[i:j + 1])
    for c in candidates:
        for attempt in (c, re.sub(r",\s*([\]}])", r"\1", c)):
            try:
                v = json.loads(attempt)
                if isinstance(v, dict):
                    return v
                if isinstance(v, list):
                    return {"summary": "", "events": v}
            except Exception:
                pass
    return {"_parse_error": "json parse failed", "events": [], "summary": ""}


def norm_label(s):
    s = str(s or "").strip()
    s = re.sub(r"[\s。.;；,，]+$", "", s)
    return s[:80]


def normalize_qwen(parsed):
    out = dict(parsed or {})
    events = []
    evs = out.get("events")
    if isinstance(evs, str):
        evs = [evs]
    if isinstance(evs, dict):
        evs = [evs]
    if not isinstance(evs, list):
        evs = []
    seen_events = set()
    for e in evs:
        if isinstance(e, str):
            e = {"label": e}
        if not isinstance(e, dict):
            continue
        label = norm_label(e.get("label") or e.get("event") or e.get("name") or "")
        if not label:
            continue
        frames = e.get("frames")
        if isinstance(frames, int):
            frames = [frames]
        if not isinstance(frames, list):
            frames = []
        frames = [int(x) for x in frames if isinstance(x, (int, float)) and not isinstance(x, bool)]
        conf = e.get("confidence")
        conf = str(conf).strip() if conf is not None else None
        dedupe_key = (label, str(e.get("description") or "").strip())
        if dedupe_key in seen_events:
            continue
        seen_events.add(dedupe_key)
        events.append(dict(label=label, description=str(e.get("description") or "").strip(),
                           frames=frames, confidence=conf))
    out["events"] = events
    out["summary"] = str(out.get("summary") or "").strip()
    unc = out.get("uncertain")
    if not isinstance(unc, list):
        unc = [unc] if isinstance(unc, str) and unc else []
    out["uncertain"] = [str(x) for x in unc]
    return out


def run_qwen(sample, results):
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    import torch
    from PIL import Image
    import numpy as np
    import cv2
    from transformers import Qwen2VLForConditionalGeneration, AutoProcessor

    t = time.time()
    model = Qwen2VLForConditionalGeneration.from_pretrained(
        QWEN_MODEL, torch_dtype=torch.bfloat16, device_map="cuda", local_files_only=True)
    processor = AutoProcessor.from_pretrained(QWEN_MODEL, local_files_only=True,
                                              min_pixels=64 * 28 * 28, max_pixels=QWEN_MAX_PIXELS)
    results["qwen_load_seconds"] = round(time.time() - t, 1)
    prompt = QWEN_PROMPT.format(k=K)
    for idx, item in enumerate(sample):
        uid = item["id"]
        entry = results["clips"][uid]
        if entry.get("yolo_error"):
            pass  # still try Qwen; independent modalities
        try:
            clip = entry["_clip"]
            frames = frame_positions(clip)
            images = []
            for pos, fi, f in frames:
                bgr = read_image(f)
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                images.append(Image.fromarray(rgb))
            messages = [{"role": "user", "content": [{"type": "image"} for _ in images] + [{"type": "text", "text": prompt}]}]
            text = processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = processor(text=[text], images=images, padding=True, return_tensors="pt").to("cuda")
            t = time.time()
            with torch.inference_mode():
                out = model.generate(**inputs, max_new_tokens=QWEN_MAX_NEW, do_sample=False)
            entry["qwen_seconds"] = round(time.time() - t, 1)
            raw = processor.batch_decode(out[:, inputs.input_ids.shape[1]:], skip_special_tokens=True)[0]
            entry["qwen_raw"] = raw
            parsed = parse_qwen(raw)
            entry["qwen_parsed_raw"] = parsed
            norm = normalize_qwen(parsed)
            entry["qwen"] = norm
            # Map sample frame positions (1..K) to actual clip frame indices
            positions = clip["sample_positions"]
            obs = []
            for e in norm["events"]:
                actual = sorted(set(positions[p - 1] for p in e["frames"] if 1 <= p <= len(positions)))
                obs.append(dict(dim="events", label=e["label"], score=None,
                                confidence=e.get("confidence"), evidence_frames=actual,
                                sample_frame_positions=e["frames"], description=e["description"],
                                evidence=dict(frames=e["frames"], summary=norm.get("summary", ""))))
            entry["qwen_observed"] = obs
            print("Qwen ok", idx + 1, uid[:12], entry["qwen_seconds"], "s labels:", [o["label"] for o in obs], flush=True)
            del inputs, out, images
            gc.collect()
            torch.cuda.empty_cache()
        except Exception as exc:
            entry["qwen_error"] = "%s: %s" % (type(exc).__name__, exc)
            print("Qwen error", uid[:12], entry["qwen_error"], flush=True)
            try:
                gc.collect()
                torch.cuda.empty_cache()
            except Exception:
                pass
    try:
        del model
    except Exception:
        pass
    gc.collect()
    torch.cuda.empty_cache()


def write_sidecar(sample, results, run_started):
    schema = """
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS pilot_runs(run_id TEXT PRIMARY KEY, created REAL, finished REAL, policy TEXT, status TEXT, params TEXT);
    CREATE TABLE IF NOT EXISTS pilot_clips(run_id TEXT, clip_id TEXT, project TEXT, name TEXT, n INT, src_hash TEXT, selection TEXT,
        sample_positions TEXT, existing_verified TEXT, yolo_raw TEXT, yolo_observed TEXT, qwen_raw TEXT, qwen TEXT,
        yolo_seconds REAL, qwen_seconds REAL, yolo_error TEXT, qwen_error TEXT, sheet TEXT, PRIMARY KEY(run_id,clip_id));
    CREATE TABLE IF NOT EXISTS pilot_observations(id INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, clip_id TEXT, project TEXT, name TEXT,
        dim TEXT NOT NULL CHECK(dim IN ('static_obstacles','events')), label TEXT NOT NULL,
        status TEXT NOT NULL CHECK(status IN ('observed','pending')) DEFAULT 'observed',
        verified INTEGER NOT NULL DEFAULT 0 CHECK(verified=0), confidence TEXT, score REAL,
        evidence_frames TEXT, evidence TEXT, description TEXT, model TEXT, created REAL);
    CREATE TABLE IF NOT EXISTS pilot_final_tags(run_id TEXT, clip_id TEXT, tags TEXT, policy TEXT, updated REAL, PRIMARY KEY(run_id,clip_id));
    """
    out_db = PILOT / "pilot_observed.sqlite3"
    con = sqlite3.connect(str(out_db))
    con.executescript(schema)
    con.execute("BEGIN IMMEDIATE")
    for t in ("pilot_runs", "pilot_clips", "pilot_observations", "pilot_final_tags"):
        con.execute("DELETE FROM " + t + " WHERE run_id=?", (RUN_ID,))
    now = time.time()
    counts = {}
    for item in sample:
        uid = item["id"]
        e = results["clips"][uid]
        if "_clip" not in e:
            continue
        yobs = e.get("yolo_observed") or []
        qobs = e.get("qwen_observed") or []
        yraw = e.get("yolo_raw") or []
        con.execute("INSERT INTO pilot_clips VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
            RUN_ID, uid, item["project"], item["name"], item["n"], item["src_hash"], item["selection"],
            json.dumps(e["_clip"]["sample_positions"]), json.dumps(item.get("existing_verified", {}), ensure_ascii=False),
            json.dumps(yraw, ensure_ascii=False), json.dumps(yobs, ensure_ascii=False),
            e.get("qwen_raw", ""), json.dumps(e.get("qwen") or {}, ensure_ascii=False),
            e.get("yolo_seconds"), e.get("qwen_seconds"), e.get("yolo_error"), e.get("qwen_error"), e.get("sheet")))
        for o in yobs + qobs:
            con.execute("INSERT INTO pilot_observations(run_id,clip_id,project,name,dim,label,status,verified,confidence,score,evidence_frames,evidence,description,model,created) "
                        "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                            RUN_ID, uid, item["project"], item["name"], o["dim"], o["label"], "observed", 0,
                            o.get("confidence"), o.get("score"), json.dumps(o.get("evidence_frames") or [], ensure_ascii=False),
                            json.dumps(o.get("evidence") or {}, ensure_ascii=False), o.get("description") or "",
                            "YOLO-World v2" if o["dim"] == "static_obstacles" else QWEN_MODEL, now))
        tags = {
            "events": {"verified": [], "observed": sorted(set(o["label"] for o in qobs)),
                       "status": "pending" if qobs else "unknown", "policy": POLICY},
            "static_obstacles": {"verified": [], "observed": sorted(set(o["label"] for o in yobs)),
                                 "status": "pending" if yobs else "unknown", "policy": POLICY},
        }
        con.execute("INSERT INTO pilot_final_tags VALUES(?,?,?,?,?)",
                    (RUN_ID, uid, json.dumps(tags, ensure_ascii=False), POLICY, now))
        counts[uid] = dict(yolo_labels=sorted(set(o["label"] for o in yobs)), qwen_labels=sorted(set(o["label"] for o in qobs)))
    params = dict(seed=SEED, k=K, yolo_weight=YOLO_WEIGHT, qwen_model=QWEN_MODEL, yolo_threshold=OBSERVED_CONF,
                  yolo_raw_threshold=RAW_CONF, qwen_max_new=QWEN_MAX_NEW, qwen_max_pixels=QWEN_MAX_PIXELS,
                  prompts=[{"prompt": p, "label": cn, "short": s} for p, cn, s in PROMPTS])
    con.execute("INSERT INTO pilot_runs VALUES(?,?,?,?,?,?)",
                (RUN_ID, run_started, now, POLICY, "observed_only", json.dumps(params, ensure_ascii=False)))
    con.commit()
    con.close()
    return counts, tags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["all", "select"], default="all")
    args = ap.parse_args()
    PILOT.mkdir(parents=True, exist_ok=True)
    (PILOT / "review" / "frames").mkdir(parents=True, exist_ok=True)
    (PILOT / "review" / "sheets").mkdir(parents=True, exist_ok=True)
    run_started = time.time()
    sample = build_sample()
    jdump({"run_id": RUN_ID, "seed": SEED, "k": K, "clips": sample}, PILOT / "sample.json")
    print("sample", len(sample), flush=True)
    if args.stage == "select":
        return
    results = {"run_id": RUN_ID, "policy": POLICY, "started": run_started,
               "yolo_weight": YOLO_WEIGHT, "qwen_model": QWEN_MODEL, "seed": SEED, "k": K,
               "yolo_observed_conf": OBSERVED_CONF, "yolo_raw_conf": RAW_CONF, "clips": {}}
    for item in sample:
        uid = item["id"]
        try:
            clip = load_clip(uid)
            results["clips"][uid] = {"item": item, "_clip": clip}
        except Exception as exc:
            results["clips"][uid] = {"item": item, "_error": "%s: %s" % (type(exc).__name__, exc)}
            print("load error", uid[:12], results["clips"][uid]["_error"], flush=True)

    valid = [it for it in sample if "_clip" in results["clips"][it["id"]]]
    # YOLO-World first, then free its VRAM before Qwen.
    run_yolo(valid, results, PILOT / "review")
    jdump({"stage": "after_yolo", "clips": {k: {kk: vv for kk, vv in v.items() if kk != "_clip"} for k, v in results["clips"].items()}}, PILOT / "checkpoint_yolo.json")
    run_qwen(valid, results)
    results["finished"] = time.time()

    # strip heavy internals before exporting json
    exported = json.loads(json.dumps(results, ensure_ascii=False, default=str))
    for uid, e in exported["clips"].items():
        if "_clip" in e:
            clip = e.pop("_clip")
            e["sample_positions"] = clip["sample_positions"]
            e["sample_frames"] = [{"pos": pos + 1, "frame_index": fi, "path": f.get("path")} for pos, fi, f in frame_positions(clip)]
    jdump(exported, PILOT / "pilot_results.json")
    write_sidecar(sample, results, run_started)
    # jsonl export of sidecar observations
    con = sqlite3.connect(str(PILOT / "pilot_observed.sqlite3"))
    con.row_factory = sqlite3.Row
    with open(PILOT / "observations.jsonl", "w", encoding="utf-8") as f:
        for r in con.execute("SELECT * FROM pilot_observations WHERE run_id=? ORDER BY dim, score DESC, label", (RUN_ID,)):
            d = dict(r)
            for k in ("evidence_frames", "evidence"):
                try:
                    d[k] = json.loads(d[k]) if d[k] else None
                except Exception:
                    pass
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    con.close()
    print("DONE", RUN_ID, "clips", len(sample), "valid", len(valid), "seconds", round(time.time() - run_started, 1), flush=True)


if __name__ == "__main__":
    main()
