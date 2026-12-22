#!/usr/bin/env python3
"""Resumable YOLO-World static-obstacle evidence and Clip backfill.

Normal-length Clips use every source frame with bounded GPU batches. Low-score
detections require spatially continuous evidence from distinct source images;
strong single-frame detections can still establish short-lived obstacles.
The context pass independently adds semantic barrier and guardrail contours.
The worker retains observed boxes, source frame indices and model revisions.
"""
import argparse
import gc
import json
import os
import sqlite3
import sys
import time
import traceback
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(os.environ.get("CLIP_FLOW_DIR", "/data/avsynth/state/clip_flow"))
DB = ROOT / "clips.db"
STATE_DB = ROOT / "static_obstacle_backfill.sqlite3"
LOCK_FILE = ROOT / "static_obstacles.lock"
GPU_LOCK = "/data/render_hybrid/.objtask.lock"
if __package__:
    from . import perception_pipeline as core
else:
    import perception_pipeline as core

WEIGHT = core.WORLD
MODEL_NAME = "yolov8l-worldv2.pt"
POLICY = "clip-static-obstacles-yoloworld-v2-dense"
K = 96
RAW_CONF = 0.03
OBS_CONF = 0.18
DEFAULT_BATCH = 128
IDLE_SLEEP = 15.0
GPU_YIELD_SECONDS = 2.0  # let the main detect/context workers grab the shared GPU lock between batches
RETRY_FAILED_AFTER = 600.0

PROMPTS = [
    ("traffic cone", "锥桶"),
    ("water-filled barrier", "水马"),
    ("bollard", "路桩"),
    ("crash barrel", "防撞桶"),
    ("concrete barrier", "隔离墩"),
    ("construction fence", "施工围挡"),
    ("traffic delineator post", "警示柱"),
    ("guardrail", "护栏"),
    ("parking wheel stop", "停车挡车器"),
    ("roadblock", "路障"),
    ("construction vehicle", "施工机械"),
    ("construction sign", "施工牌"),
    ("road sign", "指路标志"),
]
LABEL_BY_PROMPT = dict(PROMPTS)
PARTICIPANT_LABELS = {"施工机械"}
SIGN_FALLBACK_LABELS = {"指路标志"}


def split_participant_observations(observations):
    """施工机械 belongs to traffic participants (objects), not static obstacles."""
    static_obs, participant_obs = [], []
    for obs in observations or []:
        if obs.get("label") in PARTICIPANT_LABELS:
            participant_obs.append(obs)
        else:
            static_obs.append(obs)
    return static_obs, participant_obs


def participant_tracks(participants):
    """Preserve each actual open-vocabulary box, including multiple targets."""
    result={}
    for obs in participants:
        label=obs.get("label")
        if not label:
            continue
        for b in obs.get("boxes") or []:
            fi=b.get("frame_index")
            box=b.get("box_norm")
            if fi is None or not box:
                continue
            score=b.get("score") or 0
            result.setdefault(label,[]).append(dict(
                frames=[fi],boxes=[box],scores=[score],max_conf=score,
                class_votes={label:1},source="vision_open_vocab"))
    return result


def log(*a):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), *a, flush=True)


def load_static_model(prompts=None, weight=WEIGHT):
    """Load YOLO-World v2 with the static-obstacle prompt vocabulary."""
    if core.service_endpoint():
        if __package__:
            from .perception_rpc import detector
        else:
            from perception_rpc import detector
        model = detector(weight, prompts if prompts is not None else [p for p,_ in PROMPTS])
        return model, model.names
    os.environ.setdefault("YOLO_OFFLINE", "1")
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    # Ultralytics resolves its CLIP text encoder as cwd/weights/clip/ViT-B-32.pt.
    # The worker is also launched from dashboard/ or other cwds, where that path
    # is missing and set_classes() tries to download (and fails offline). Load the
    # text model from the tools working directory that has the cached weights.
    old_cwd = os.getcwd()
    try:
        os.chdir("/opt/ue5_synth/tools")
        import torch  # noqa: F401  (ensures CUDA is initialised before ultralytics)
        from ultralytics import YOLO
        model = YOLO(weight)
        model.set_classes(prompts if prompts is not None else [p for p, l in PROMPTS])
        return model, {int(k): str(v) for k, v in model.names.items()}
    finally:
        os.chdir(old_cwd)


def merge_into_summary(summary, observations, raw_count=0, yolo_seconds=0.0, diagnostics=None):
    """Merge YOLO-World static-obstacle detections into detect's evidence summary.

    Called inside clip_review_worker.detect before refresh.stage(); the normal
    clip_refresh.publish() path then promotes these labels to verified and carries
    static_obstacle_observations into the context record (for Clip playback).
    """
    observations, participant_obs = split_participant_observations(observations)
    sign_obs = [o for o in observations if o.get("label") in SIGN_FALLBACK_LABELS]
    observations = [o for o in observations if o.get("label") not in SIGN_FALLBACK_LABELS]
    labels = sorted(set(o["label"] for o in observations))
    confirmed = summary.setdefault("confirmed", {})
    old = set(confirmed.get("static_obstacles") or [])
    if labels:
        confirmed["static_obstacles"] = sorted(old | set(labels))
    if participant_obs:
        confirmed["objects"] = sorted(set(confirmed.get("objects") or []) | {o["label"] for o in participant_obs})
    marker = dict(policy=POLICY, model=MODEL_NAME, weight=WEIGHT, threshold=OBS_CONF, raw_conf=RAW_CONF,
                  k=K, labels=labels, observations=observations, updated=time.time(),
                  verified=True, review_status="verified", promotion="merged-detect",
                  raw_count=raw_count, yolo_seconds=yolo_seconds,diagnostics=diagnostics or {})
    summary["static_obstacle_observations"] = marker
    if labels:
        summary.setdefault("proof", {})["static_obstacles"] = dict(
            method="YOLO-World v2-l 连续帧视觉证据",
            model=MODEL_NAME, labels=labels, observations=observations)
    if participant_obs:
        objects = summary.setdefault("proof", {}).setdefault("objects", {})
        for label, tracks in participant_tracks(participant_obs).items():
            objects.setdefault(label, []).extend(tracks)
    # Open-vocabulary fallback for overhead guide boards the TSR classifier misses.
    # Only a high-confidence, large road-sign detection can add 指路标志, and only
    # when TSR did not already confirm a guide/mandatory sign.
    def guide_panel(o):
        boxes=[]
        for b in o.get("boxes",[]):
            x1,y1,x2,y2=b["box_norm"]
            if b["score"]>=.58 and x2-x1>=.05 and (x2-x1)>=1.3*(y2-y1) and (y1+y2)/2<.55:
                boxes.append(b)
        return dict(o,boxes=boxes) if len({b["frame_index"] for b in boxes})>=3 and max(b["score"] for b in boxes)>=.65 else None

    strong_signs=[p for o in sign_obs for p in [guide_panel(o)] if p is not None]
    # The open-vocabulary model proposes guide panels; the context stage
    # must corroborate the actual sign pixels before confirming a label.
    if strong_signs:
        summary["sign_observations"]=strong_signs
    return summary


def mark_pipeline_done(uid, src_hash, evidence_updated, evidence_revision, observations, raw_count=0, yolo_seconds=0.0):
    """Record that the merged detect/context pipeline already ran static detection for this clip.

    Prevents the separate backfill worker from running YOLO-World a second time for new clips.
    """
    sc = init_state()
    observations, _participants = split_participant_observations(observations)
    labels = sorted(set(o["label"] for o in observations))
    scores = [o.get("score") for o in observations if o.get("score") is not None]
    sc.execute("""INSERT OR REPLACE INTO static_passes
                  (clip_id,src_hash,state,evidence_updated,evidence_revision,labels,max_score,raw_count,yolo_seconds,updated,error,observations)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
               (uid, src_hash, "done", evidence_updated, evidence_revision,
                json.dumps(labels, ensure_ascii=False), max(scores) if scores else None,
                raw_count or 0, yolo_seconds or 0.0, time.time(), "",
                json.dumps(observations or [], ensure_ascii=False)))
    sc.commit()
    sc.close()


def init_state():
    c = sqlite3.connect(str(STATE_DB), timeout=30)
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript("""
    CREATE TABLE IF NOT EXISTS static_passes(
      clip_id TEXT PRIMARY KEY, src_hash TEXT, state TEXT, evidence_updated REAL,
      evidence_revision TEXT, labels TEXT DEFAULT '[]', max_score REAL,
      raw_count INT DEFAULT 0, yolo_seconds REAL, updated REAL, error TEXT DEFAULT '',
      observations TEXT DEFAULT '[]'
    );
    CREATE INDEX IF NOT EXISTS static_passes_state ON static_passes(state,updated);
    """)
    c.commit()
    return c


def eligible_clips(limit):
    """Context-done clips whose current evidence revision has not been processed."""
    rc = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=30)
    rc.row_factory = sqlite3.Row
    sc = sqlite3.connect("file:%s?mode=ro" % STATE_DB, uri=True, timeout=30)
    sc.row_factory = sqlite3.Row
    known = {r["clip_id"]: dict(r) for r in sc.execute("SELECT clip_id,src_hash,state,evidence_updated,updated FROM static_passes")}
    sc.close()
    now = time.time()
    todo = []
    total = 0
    for r in rc.execute("""SELECT c.id,c.src_hash,e.updated AS evidence_updated
                           FROM clips c JOIN evidence_queue q ON q.id=c.id
                           JOIN evidence_records e ON e.id=c.id AND e.source_hash=c.src_hash
                           WHERE c.active=1 AND q.state='done' AND q.context_state='done' AND e.context IS NOT NULL
                           ORDER BY c.id"""):
        total += 1
        k = known.get(r["id"])
        if k and k["src_hash"] == r["src_hash"] and k["state"] == "done" and k["evidence_updated"] == r["evidence_updated"]:
            continue
        if k and k["state"] == "failed" and (now - (k["updated"] or 0)) < RETRY_FAILED_AFTER:
            continue
        todo.append(dict(r))
        if limit and len(todo) >= limit:
            break
    rc.close()
    return total, todo


def main_queue_busy():
    """True while detect/context still have runnable main-pipeline work.

    The merged detect worker now produces static obstacles for every new Clip itself,
    so the independent backfill must not compete with the main pipeline for the GPU.
    It only drains its legacy backlog once the main queue is idle.
    """
    try:
        rc = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=20)
        row = rc.execute("""SELECT 1 FROM evidence_queue
                            WHERE state IN ('queued','running')
                               OR context_state IN ('waiting','running') LIMIT 1""").fetchone()
        rc.close()
        return row is not None
    except sqlite3.Error:
        return False


def load_evidence(uid):
    c = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=30)
    c.row_factory = sqlite3.Row
    row = c.execute("""SELECT c.id,c.project,c.name,c.n,c.src_hash,c.active,
                              e.confirmed,e.pending,e.context,e.evidence,e.source_hash,e.updated
                       FROM clips c JOIN evidence_records e ON e.id=c.id
                       WHERE c.id=? AND c.active=1 AND e.source_hash=c.src_hash""", (uid,)).fetchone()
    c.close()
    if not row:
        raise ValueError("Clip/evidence missing")
    stored = json.loads(zlib.decompress(row["evidence"]))
    detection = stored.get("detection") or stored
    frames = detection.get("frames") or []
    return row, frames


def sample_positions(n):
    return sorted(set(round(i * (n - 1) / (K - 1)) for i in range(K))) if n >= K else list(range(n))


def predict_clip(model, names, frames, frame_cache=None, diagnostics=None):
    """Return compact observation list and raw detection count for one clip."""
    sys.path.insert(0, "/opt/ue5_synth/tools")
    import clip_evidence as E
    n = len(frames)
    if n == 0:
        return [], 0, 0.0
    positions = sample_positions(n)
    selected = [frames[i] for i in positions]
    t0 = time.time()
    def read_selected(frame):
        cached=(frame_cache or {}).get(frame["path"])
        if cached is not None:
            image,version,digest=cached
            if (image is not None and version==frame.get("source_version") and
                digest==frame.get("source_sha256") and E.frame_version(frame["path"])==version):
                return image
        return E.read_matching_frame(frame)
    from ultralytics.utils import DEFAULT_CFG_DICT
    precision={"quantize":16} if "quantize" in DEFAULT_CFG_DICT else {"half":True}
    raw = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        pending=[ex.submit(read_selected,frame) for frame in selected[:8]]
        for start in range(0,len(selected),8):
            chunk=selected[start:start+8]
            imgs=[future.result() for future in pending]
            pending=[ex.submit(read_selected,frame) for frame in selected[start+8:start+16]]
            if any(im is None for im in imgs):
                raise ValueError("静态障碍物源帧读取失败")
            results=model.predict(imgs,conf=RAW_CONF,imgsz=960,device=0,verbose=False,**precision)
            for pos,frame,im,r in zip(range(start+1,start+1+len(chunk)),chunk,imgs,results):
                h,w=im.shape[:2]
                if r.boxes is None:
                    continue
                for x1,y1,x2,y2,score,c in r.boxes.data.cpu().tolist():
                    prompt=names.get(int(c),str(int(c)))
                    raw.append(dict(frame_pos=pos,frame_index=frame["index"],prompt=prompt,
                        label=LABEL_BY_PROMPT.get(prompt,prompt),score=round(float(score),4),
                        box_norm=[round(x1/w,5),round(y1/h,5),round(x2/w,5),round(y2/h,5)]))
    versions={f["index"]:f.get("source_sha256") or f.get("path") for f in selected}
    by = {}
    for d in raw:
        by.setdefault(d["label"], []).append(d)
    observations = []
    for label, dets in sorted(by.items(), key=lambda kv: -max(x["score"] for x in kv[1])):
        accepted = [d for d in dets if d["score"] >= OBS_CONF]
        if not accepted:
            continue
        best = max(accepted,key=lambda x:x["score"])
        # Distinct, spatially related observations are needed for ambiguous
        # low-confidence open-vocabulary detections. One very strong frame
        # can still establish a short-lived visible obstacle.
        strong_threshold=.55 if label in PARTICIPANT_LABELS|SIGN_FALLBACK_LABELS else .50
        supported=[]
        for det in accepted:
            if det["score"]>=strong_threshold or any(
                0<abs(det["frame_index"]-other["frame_index"])<=3 and
                versions.get(det["frame_index"])!=versions.get(other["frame_index"]) and
                E.overlap(det["box_norm"],other["box_norm"])>=.18 and
                max(det["score"],other["score"])>=.28
                for other in accepted):
                supported.append(det)
        if not supported:
            continue
        accepted=supported
        best=max(accepted,key=lambda x:x["score"])
        if label in PARTICIPANT_LABELS:
            # Generic trucks often trigger the construction-vehicle prompt.
            # Require substantially stronger category evidence before adding
            # a construction-machine label to the confirmed participants.
            distinct={d["frame_index"] for d in accepted if d["score"]>=.45}
            if best["score"]<.60 or (len(distinct)<2 and best["score"]<.75):
                continue
        observations.append(dict(
            label=label, score=round(float(best["score"]), 4),
            evidence_frames=sorted(set(d["frame_pos"] for d in accepted)),
            actual_frame_indices=sorted(set(d["frame_index"] for d in accepted)),
            best_frame_pos=best["frame_pos"], best_frame_index=best["frame_index"],
            best_box_norm=best["box_norm"], detections=len(accepted), raw_detections=len(dets),
            # Every above-threshold box (for Clip playback overlays and review).
            boxes=[dict(frame_pos=d["frame_pos"], frame_index=d["frame_index"],
                        score=d["score"], box_norm=d["box_norm"])
                   for d in sorted(accepted, key=lambda x: -x["score"])],
            per_frame_max={str(p): round(max([x["score"] for x in dets if x["frame_pos"] == p] or [0]), 4)
                           for p in sorted(set(x["frame_pos"] for x in dets))},
        ))
    if diagnostics is not None:
        diagnostics.update(sampled_frames=len(selected),source_frames=n,
            plausible_static=sum(d["label"] not in PARTICIPANT_LABELS|SIGN_FALLBACK_LABELS and d["score"]>=OBS_CONF for d in raw),
            plausible_sign=sum(d["label"] in SIGN_FALLBACK_LABELS and d["score"]>=.35 for d in raw))
    return observations, len(raw), round(time.time() - t0, 2)


def attach_observed(uid, src_hash, observations):
    """Write YOLO-World static-obstacle labels directly into verified (confirmed)."""
    import clip_flow as flow
    observations, participant_obs = split_participant_observations(observations)
    observations=[o for o in observations if o.get("label") not in SIGN_FALLBACK_LABELS]
    participant_labels = sorted(set(o["label"] for o in participant_obs))
    labels = sorted(set(o["label"] for o in observations))
    result = dict(added=[], updated=None, revision=None)
    with flow.db() as c:
        c.execute("BEGIN IMMEDIATE")
        row = c.execute("""SELECT c.project,c.src_hash,c.active,e.source_hash,e.confirmed,e.pending,e.context,e.evidence,e.updated
                           FROM evidence_records e JOIN clips c ON c.id=e.id WHERE e.id=?""", (uid,)).fetchone()
        if not row or not row["active"] or row["src_hash"] != src_hash or row["source_hash"] != src_hash:
            raise ValueError("Clip/evidence revision changed during pass")
        confirmed = json.loads(row["confirmed"])
        pending = json.loads(row["pending"])
        old_verified = set(confirmed.get("static_obstacles") or [])
        new_labels = [l for l in labels if l not in old_verified]
        all_verified = sorted(old_verified | set(labels))
        confirmed["static_obstacles"] = all_verified
        if participant_labels:
            confirmed["objects"] = sorted(set(confirmed.get("objects") or []) | set(participant_labels))
        ctx = json.loads(zlib.decompress(row["context"])) if row["context"] else {}
        if not isinstance(ctx, dict):
            ctx = {}
        candidate = ctx.setdefault("candidate", {})
        if not isinstance(candidate, dict):
            candidate = {}
            ctx["candidate"] = candidate
        old_cand = set(candidate.get("static_obstacles") or [])
        candidate["static_obstacles"] = sorted(old_cand | set(labels))
        if observations or not ctx.get("static_obstacle_observations"):
            ctx["static_obstacle_observations"] = dict(
                policy=POLICY, model=MODEL_NAME, weight=WEIGHT, threshold=OBS_CONF, raw_conf=RAW_CONF,
                k=K, labels=labels, observations=observations, updated=time.time(),
                verified=True, review_status="verified", promotion="operator-approved-20261220",
            )
        if participant_labels:
            candidate["objects"] = sorted(set(candidate.get("objects") or []) | set(participant_labels))
        old_pending = set(pending.get("static_obstacles") or [])
        pending["static_obstacles"] = sorted(old_pending - set(labels))
        now = time.time()
        # UPDATE confirmed fires publish_evidence_update -> clips.tags + facet (9 dims).
        c.execute("UPDATE evidence_records SET confirmed=?,pending=?,context=?,updated=? WHERE id=?",
                  (json.dumps(confirmed, ensure_ascii=False), json.dumps(pending, ensure_ascii=False),
                   flow.pack(ctx), now, uid))
        # The existing trigger list omits static_obstacles, so add those facet rows explicitly.
        if all_verified:
            c.executemany("INSERT OR IGNORE INTO verified_facet VALUES(?,?,?,?)",
                          [(uid, row["project"], "static_obstacles", l) for l in all_verified])
            c.executemany("INSERT OR IGNORE INTO review_facet VALUES(?,?,?,?)",
                          [(uid, row["project"], "static_obstacles", l) for l in all_verified])
            c.executemany("INSERT OR IGNORE INTO facet VALUES(?,?,?,?)",
                          [(uid, row["project"], "static_obstacles", l) for l in all_verified])
        if participant_labels:
            c.executemany("INSERT OR IGNORE INTO verified_facet VALUES(?,?,?,?)",
                          [(uid, row["project"], "objects", l) for l in participant_labels])
            c.executemany("INSERT OR IGNORE INTO review_facet VALUES(?,?,?,?)",
                          [(uid, row["project"], "objects", l) for l in participant_labels])
            c.executemany("INSERT OR IGNORE INTO facet VALUES(?,?,?,?)",
                          [(uid, row["project"], "objects", l) for l in participant_labels])
        flow.publish_final_tags(c, uid, row["project"], "clip-refresh-v3")
        flow.refresh_quality(c, uid)
        rev = flow.evidence_revision(c.execute("SELECT evidence,confirmed,context FROM evidence_records WHERE id=?", (uid,)).fetchone())
        c.execute("UPDATE clip_refresh SET new_revision=? WHERE id=? AND completed IS NOT NULL", (rev, uid))
        result = dict(added=new_labels, updated=now, revision=rev)
    return result


def record_state(sc, uid, src_hash, state, evidence_updated, revision, labels, max_score, raw_count, seconds, error="", observations=None):
    sc.execute("""INSERT OR REPLACE INTO static_passes
                  (clip_id,src_hash,state,evidence_updated,evidence_revision,labels,max_score,raw_count,yolo_seconds,updated,error,observations)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
               (uid, src_hash, state, evidence_updated, revision,
                json.dumps(labels or [], ensure_ascii=False), max_score, raw_count or 0, seconds,
                time.time(), (error or "")[-1500:], json.dumps(observations or [], ensure_ascii=False)))
    sc.commit()


def run_batch(todo, state_conn):
    """Load YOLO-World once, process one batch, then free the GPU."""
    import torch
    model, names = load_static_model()
    stats = dict(done=0, observed=0, clips_with_hits=0, errors=0, labels={})
    try:
        for r in todo:
            uid, src = r["id"], r["src_hash"]
            try:
                row, frames = load_evidence(uid)
                observations, raw_count, yola = predict_clip(model, names, frames)
                static_observations, _participants = split_participant_observations(observations)
                if observations:
                    out = attach_observed(uid, src, observations)
                    added = out["added"]
                    new_updated = out["updated"]
                    revision = out["revision"]
                    stats["observed"] += len(added)
                    stats["clips_with_hits"] += 1
                    for l in added:
                        stats["labels"][l] = stats["labels"].get(l, 0) + 1
                else:
                    added = []
                    new_updated = row["updated"]
                    revision = None
                max_score = max((o["score"] for o in static_observations), default=None)
                record_state(state_conn, uid, src, "done", new_updated, revision, [o["label"] for o in static_observations],
                             max_score, raw_count, yola, observations=static_observations)
                stats["done"] += 1
                if stats["done"] % 10 == 0 or observations:
                    log("done", stats["done"], "/", len(todo), uid[:12], r.get("project") or row["project"],
                        "added", added, "raw", raw_count, "yolo", yola)
            except Exception as exc:
                stats["errors"] += 1
                err = traceback.format_exc()
                log("ERROR clip", uid[:12], type(exc).__name__, str(exc)[:200])
                try:
                    cur = sqlite3.connect("file:%s?mode=ro" % DB, uri=True, timeout=10).execute("SELECT updated FROM evidence_records WHERE id=?", (uid,)).fetchone()
                    record_state(state_conn, uid, src, "failed", cur[0] if cur else None, None, [], None, 0, 0, error=err)
                except Exception:
                    log("could not record failed state", traceback.format_exc()[-500:])
    finally:
        try:
            del model
        except Exception:
            pass
        gc.collect()
        try:
            torch.cuda.empty_cache()
        except Exception:
            pass
    return stats


def main():
    import fcntl
    ap = argparse.ArgumentParser()
    ap.add_argument("--batch", type=int, default=DEFAULT_BATCH)
    ap.add_argument("--limit", type=int, default=0, help="process at most N clips then exit (test)")
    ap.add_argument("--once", action="store_true", help="one batch only (test/bench)")
    ap.add_argument("--idle-sleep", type=float, default=IDLE_SLEEP)
    args = ap.parse_args()
    sys.path.insert(0, "/opt/ue5_synth/tools")
    ROOT.mkdir(parents=True, exist_ok=True)
    own = open(LOCK_FILE, "a")
    try:
        fcntl.flock(own, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("another static obstacle worker already holds", LOCK_FILE)
        return 0
    state_conn = init_state()
    log("worker start; total eligible scan; weight", WEIGHT, "policy", POLICY, "batch", args.batch)
    processed = 0
    idle = 0
    busy_yield_logged = False
    while True:
        if not args.once and not args.limit and main_queue_busy():
            if not busy_yield_logged:
                log("main queue busy: independent static backfill yielding GPU to detect/context")
                busy_yield_logged = True
            time.sleep(max(5.0, args.idle_sleep))
            continue
        busy_yield_logged = False
        total, todo = eligible_clips(0)
        if args.limit:
            todo = todo[:max(0, args.limit - processed)]
        if not todo:
            log("idle: eligible", total, "processed_this_run", processed)
            if args.once or args.limit:
                break
            time.sleep(args.idle_sleep)
            continue
        idle = 0
        for start in range(0, len(todo), args.batch):
            chunk = todo[start:start + args.batch]
            if args.limit:
                chunk = chunk[:max(0, args.limit - processed)]
            if not chunk:
                break
            with open(GPU_LOCK, "a") as gpu:
                fcntl.flock(gpu, fcntl.LOCK_EX)
                try:
                    t0 = time.time()
                    stats = run_batch(chunk, state_conn)
                    log("BATCH done", stats["done"], "errors", stats["errors"], "clips_with_hits", stats["clips_with_hits"],
                        "labels_added", stats["observed"], "seconds", round(time.time() - t0, 1), "label_counts", stats["labels"])
                finally:
                    fcntl.flock(gpu, fcntl.LOCK_UN)
            if not args.once:
                time.sleep(GPU_YIELD_SECONDS)
            processed += len(chunk)
            if args.limit and processed >= args.limit:
                break
        if args.once or (args.limit and processed >= args.limit):
            break
    log("worker stopped; processed", processed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
