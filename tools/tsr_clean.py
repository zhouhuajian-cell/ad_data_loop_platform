"""Strict TSR pool creation. Run under the detector venv, never in the HTTP process."""
import collections
import fcntl
import json
import os
from pathlib import Path
import re
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
import subprocess
import sys
import tempfile
import time

import cv2
import mining_bridge as mb
from batch_replace import asset_shape, std_shape
from batch_walk import color_consistent
from sign_occlusion import detect_occluder
from tsr_semantics import candidate_shape, valid_box
from quality_contract import iou
from perception_pipeline import SIGN_MODEL, release_record

TIMES = ("白天", "黄昏", "夜晚")
CLASSES = {"speed_limit", "prohibition", "warning", "mandatory", "guide", "crosswalk"}
MIN_SIDE = 40  # sign_occlusion cannot assess smaller targets.
MIN_CONF = .65
MIN_SHARP = 60
MIN_DETAIL = 90
MAX_OCC = .15
MIN_TRIAL_CONF = .50
MIN_TRIAL_IOU = .75
RECHECK_SIDE = 32
RECHECK_CONF = .45
NIGHT_CONF = .40
RECHECK_IOU = .70


def local_confirmation(model, image, label, box, night):
    """Check a second scale in road context. Never render the enhanced crop."""
    x, y, r, b = box
    pad = max(160, round(3 * max(r-x, b-y)))
    left, top = max(0, round(x)-pad), max(0, round(y)-pad)
    chip = image[top:round(b)+pad, left:round(r)+pad]
    if night:
        lab = cv2.cvtColor(chip, cv2.COLOR_BGR2LAB)
        lab[:, :, 0] = cv2.createCLAHE(clipLimit=1.6, tileGridSize=(6, 6)).apply(lab[:, :, 0])
        chip = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
    result = model.predict(chip, imgsz=640, conf=MIN_CONF, verbose=False)[0]
    for a, t, u, v, score, cls in result.boxes.data.cpu().tolist():
        overlap = iou(box, [a+left, t+top, u+left, v+top])
        if result.names[int(cls)] == label and score >= MIN_CONF and overlap >= RECHECK_IOU:
            return dict(local_confidence=round(score, 4), local_iou=round(overlap, 4),
                        confirmation="night_crop" if night else "crop")
    if night:
        # A tightly cropped headlit sign can lose its road context. Recheck
        # the original exposure and coordinates, without changing output QC.
        result = model.predict(image, imgsz=1280, conf=MIN_CONF, verbose=False)[0]
        for a, t, u, v, score, cls in result.boxes.data.cpu().tolist():
            overlap = iou(box, [a, t, u, v])
            if result.names[int(cls)] == label and score >= MIN_CONF and overlap >= RECHECK_IOU:
                return dict(local_confidence=round(score, 4), local_iou=round(overlap, 4),
                            confirmation="night_full_1280")
    return None


def pole_across_face(roi):
    """Detect a neutral vertical strip crossing a coloured face from edge to edge."""
    saturation = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)[:, :, 1]
    width = saturation.shape[1]
    span = max(2, round(.08 * width))
    neutral = (saturation < 50).mean(axis=0)
    colour = (saturation > 75).mean(axis=0)
    for left in range(width//5, 4*width//5 - span + 1):
        if neutral[left] < .9 or neutral[left:left+span].min() < .9:
            continue
        if (colour[max(0,left-3*span):left].mean() > .55
                and colour[left+span:left+4*span].mean() > .55):
            return True
    return False


def assess(image, label, confidence, box, model=None, night=False):
    if label not in CLASSES:
        return None, "class"
    floor = (NIGHT_CONF if night else RECHECK_CONF) if model is not None else MIN_CONF
    if not floor <= confidence <= 1:
        return None, "confidence"
    if not valid_box(box, image.shape, RECHECK_SIDE if model is not None else MIN_SIDE):
        return None, "geometry"
    x, y, r, b = map(round, box)
    h, w = image.shape[:2]
    if min(x, y, w-r, h-b) < max(4, .06 * min(r-x, b-y)):
        return None, "clipped"
    roi = image[y:b, x:r]
    if pole_across_face(roi):
        return None, "occlusion"
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
    sharp = cv2.Laplacian(gray, cv2.CV_32F).var()
    # A noisy, blurred crop can have high raw Laplacian variance.
    scaled = cv2.resize(gray, (48, 48), interpolation=cv2.INTER_AREA)
    smooth = cv2.GaussianBlur(scaled, (3, 3), .8)
    detail = cv2.Laplacian(smooth, cv2.CV_32F).var()
    contrast = float(gray.std())
    weak = sharp < MIN_SHARP or contrast < 14 or detail < MIN_DETAIL
    if weak and (model is None or sharp < 25 or contrast < 10 or detail < (35 if night else 45)):
        return None, "blur"
    if label in ("speed_limit", "crosswalk") and not color_consistent(
            roi, roi, label, min_red=.04, min_blue=.06)[0]:
        return None, "color"
    shape, basis = candidate_shape(std_shape(image, box), asset_shape(label), confidence)
    if shape == "unknown":
        return None, "shape"
    mask, info = detect_occluder(image, box)
    uncertain = bool(info.get("skipped")) or info["occluder_ratio"] > MAX_OCC
    if uncertain:
        if model is None or info.get("skipped") in ("no_body", "ratio_too_high"):
            return None, "occlusion"
        # Only peripheral detections may be corners of the background.
        if not info.get("skipped"):
            dy, dx = mask.shape[0]//5, mask.shape[1]//5
            if cv2.countNonZero(mask[dy:-dy, dx:-dx]) / mask[dy:-dy, dx:-dx].size > MAX_OCC:
                return None, "occlusion"
    extra = {}
    if weak or uncertain or confidence < MIN_CONF or min(r-x,b-y) < MIN_SIDE:
        extra = local_confirmation(model, image, label, box, night)
        if not extra:
            return None, "local_mismatch"
        extra["occlusion_status"] = info.get("skipped") or "measured"
    return dict(engine="tsr_sign", label=label, confidence=round(confidence, 4),
                box=box, sharpness=round(float(sharp), 1), shape=shape, shape_basis=basis,
                detail=round(float(detail), 1), occlusion=info["occluder_ratio"], **extra), None


def fingerprint(gray):
    tiny = cv2.resize(gray, (9, 8), interpolation=cv2.INTER_AREA)
    return int("".join("1" if v else "0" for v in (tiny[:, 1:] > tiny[:, :-1]).flat), 2)


def verified_boxes(frame, record):
    if not record.get("quality", {}).get("passed") or record.get("source_path") != frame["path"]:
        return []
    accepted = []
    checks = {q["object_index"]: q for q in record["quality"].get("objects", [])}
    for index, obj in enumerate(record.get("objects", [])):
        qc = checks.get(index, {})
        match = qc.get("full_frame_check") or qc.get("model_check") or {}
        if (qc.get("status") != "passed" or not qc.get("pixel_check", {}).get("passed")
                or not match.get("confidence", 0) >= MIN_TRIAL_CONF
                or not match.get("iou", 0) >= MIN_TRIAL_IOU):
            continue
        source = obj.get("source_bbox") or []
        for box in frame["boxes"]:
            if (obj.get("orig_class") == box["label"] and len(source) == 4
                    and all(abs(a-b) <= 2 for a,b in zip(source, box["box"]))):
                accepted.append(dict(box, trial_material=obj["material"], trial_shape=obj["shape"],
                                     trial_confidence=round(match["confidence"], 4),
                                     trial_iou=round(match["iou"], 4),
                                     trial_engine=record["tsr_build"]["core_sha256"]))
                break
    return accepted


def trial(frames, country):
    """Apply the normal automatic renderer; no trial products enter the delivery index."""
    with tempfile.TemporaryDirectory(prefix="tsr-check-") as work:
        root = Path(work)
        manifest = root / "input.json"
        manifest.write_text(json.dumps({"frames": frames}), encoding="utf8")
        out = root / "trial"
        cmd = [sys.executable, str(Path(mb.__file__).with_name("batch_walk.py")),
               "--images", work, "--image-manifest", str(manifest), "--country", country,
               "--out", str(out), "--min-sign", "16", "--conf", "0.25", "--vary-class",
               "--vlm-shape", "--asset-semantic", "--shape-cache", str(root / "shapes.json")]
        env = dict(os.environ, WALK_INDEX_DB=str(root / "index.db"),
                   HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        with open("/data/render_hybrid/.objtask.lock", "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            result = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    timeout=1800)
        log = result.stdout.decode("utf8", "replace")
        if result.returncode or "预扫描失败" in log:
            raise RuntimeError("试替换失败 " + log[-180:])
        summary = json.loads((out / "summary.json").read_text(encoding="utf8"))
        if summary["fail"]:
            raise RuntimeError("试替换引擎执行异常，失败 %d 帧" % summary["fail"])
        records = {}
        for item in (out / "annotations").glob("*.json"):
            record = json.loads(item.read_text(encoding="utf8"))
            records[record["source_path"]] = record
        return records


def run(p, source, path, data, batch_size=8):
    if __package__:
        from .perception_engine import detector as YOLO
    else:
        from perception_engine import detector as YOLO
    from ultralytics.utils import DEFAULT_CFG_DICT
    import torch
    cv2.setNumThreads(2)
    target = data["target_frames"]
    country = data.get("country") or p.get("country") or "FI"
    if not re.fullmatch("[A-Z0-9_]{2,12}", country):
        raise ValueError("国家代码无效")
    quotas = [max(0, int(p.get(k + "_quota") or 0)) for k in ("day", "dusk", "night")]
    counts, rejected, reasons = (collections.Counter() for _ in range(3))
    threshold = max(0, min(20, int(p.get("dedup_threshold", 6)))) if p.get("dedup", True) else 0
    frames, hashes, paths = [], [], set()
    pending = []
    scanned = 0
    last = time.monotonic()
    data.update(req_day_quota=quotas[0], req_dusk_quota=quotas[1], req_night_quota=quotas[2],
                tsr_policy=dict(version=2, min_side=MIN_SIDE, min_conf=MIN_CONF,
                                recheck_side=RECHECK_SIDE, recheck_conf=RECHECK_CONF,
                                night_conf=NIGHT_CONF, recheck_iou=RECHECK_IOU,
                                min_trial_conf=MIN_TRIAL_CONF, min_trial_iou=MIN_TRIAL_IOU,
                                min_sharpness=MIN_SHARP, min_detail=MIN_DETAIL,
                                max_occlusion=MAX_OCC, dedup_threshold=threshold))

    def publish(final=False):
        nonlocal last
        last = time.monotonic()
        n = len(frames)
        duplicate = rejected["duplicate"]
        stats = dict(scanned_count=scanned, valid_count=n, dedup_dropped=duplicate,
                     dedup_ratio=round(100 * duplicate / max(1, scanned), 1),
                     quality_dropped=sum(rejected.values())-duplicate)
        data.update(stats, frames=frames, frame_count=n, done_detect=scanned,
                    tsr_frame_count=n, tsr_sign_total=sum(len(f["boxes"]) for f in frames),
                    tsr_model=os.path.basename(SIGN_MODEL), tsr_detected=final,
                    perception_release=release_record("tsr-clean",SIGN_MODEL))
        res = collections.Counter("%dx%d" % (f["width"], f["height"]) for f in frames)
        data["quality_summary"] = dict(stats, require_tsr=True, tsr_detected=final,
            time_dist=[dict(name=k, count=v) for k, v in counts.items()],
            res_dist=[dict(name=k, count=v) for k, v in res.most_common(5)],
            frame_rejections=dict(rejected), box_rejections=dict(reasons),
            pending_trial=len(pending), trial_country=country,
            shortfall=target-n, missing_by_time={t:q-counts[t] for t,q in zip(TIMES, quotas) if q})
        if final:
            data["state"] = "done" if n else "failed"
            data["error"] = "" if n else "没有通过替换质检的标牌帧"
            if n:
                data["common_dir"] = os.path.commonpath([os.path.dirname(f["path"]) for f in frames])
        mb._write_pool_atomic(path, data)

    def flush():
        if not pending:
            return
        data["phase"] = "trial"
        publish()
        records = trial([f for f, _ in pending], country)
        for f, value in pending:
            t = f["time_tag"]
            f["boxes"] = verified_boxes(f, records.get(f["path"], {}))
            if not f["boxes"]:
                rejected["trial_failed"] += 1
            elif len(frames) >= target or (any(quotas) and counts[t] >= quotas[TIMES.index(t)]):
                rejected["quota"] += 1
            elif threshold and any(bin(value ^ old).count("1") <= threshold for old in hashes):
                rejected["duplicate"] += 1
            else:
                hashes.append(value)
                counts[t] += 1
                frames.append(f)
        pending.clear()
        data["phase"] = "scan"
        publish()

    data["phase"] = "scan"
    publish()
    model = YOLO(SIGN_MODEL)
    gpu = torch.cuda.is_available()
    precision = {"quantize": 16 if gpu else 32} if "quantize" in DEFAULT_CFG_DICT else {"half": gpu}

    def read(candidate):
        image = cv2.imread(candidate["path"])
        if image is None or image.shape[0] < max(240, int(p.get("min_height") or 0)) or image.shape[1] < max(320, int(p.get("min_width") or 0)):
            return None
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        luma = float(gray.mean())
        if luma < 6:
            return None
        tag = TIMES[0 if luma >= 85 else 1 if luma >= 48 else 2]
        candidate.update(width=image.shape[1], height=image.shape[0], time_tag=tag, luma=round(luma, 1))
        return candidate, image, fingerprint(gray)

    def detect(items):
        nonlocal scanned
        active = []
        for row in items:
            scanned += 1
            if row is None:
                rejected["invalid_image"] += 1
                continue
            f, image, dh = row
            tag = f["time_tag"]
            if f["path"] in paths:
                rejected["duplicate"] += 1
                continue
            paths.add(f["path"])
            if any(quotas) and counts[tag] >= quotas[TIMES.index(tag)]:
                rejected["quota"] += 1
                continue
            if threshold and any(bin(dh ^ old).count("1") <= threshold for old in hashes):
                rejected["duplicate"] += 1
                continue
            active.append(row)
        if not active:
            return
        # Use the checkpoint's inference size, just like replace_sign.detect_signs.
        results = model.predict([row[1] for row in active], conf=.25, device=0 if gpu else "cpu",
                                verbose=False, **precision)
        if len(results) != len(active):
            raise RuntimeError("TSR detector batch size mismatch")
        for (f, image, dh), result in zip(active, results):
            boxes = []
            for x, y, r, b, conf, cl in result.boxes.data.cpu().tolist():
                box, reason = assess(image, result.names[int(cl)], conf, [x, y, r, b],
                                     model=model, night=f["time_tag"] == TIMES[2])
                if reason:
                    reasons[reason] += 1
                else:
                    boxes.append(box)
            if not boxes:
                rejected["no_usable_sign" if len(result.boxes) else "no_detection"] += 1
                continue
            f["boxes"] = boxes
            pending.append((f, dh))

    with ThreadPoolExecutor(max_workers=8) as readers:
        while len(frames) < target:
            batch = list(islice(source, max(1, min(batch_size, 8))))
            if not batch:
                break
            detect(readers.map(read, batch))
            batch_limit = 12 if not frames and not rejected["trial_failed"] else 64
            if len(pending) >= min(batch_limit, max(8, 2*(target-len(frames)))):
                flush()
            elif time.monotonic()-last >= 3:
                publish()
    flush()
    data["phase"] = "finished"
    publish(True)
