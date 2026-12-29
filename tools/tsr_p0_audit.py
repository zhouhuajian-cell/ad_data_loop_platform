"""Offline reconciliation of a sealed TSR queue and optional delivery."""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import tempfile

import cv2
import numpy as np

from tsr_p0_manifest import normalize_pool
from tsr_p0_package import readback


class Invalid(ValueError):
    pass


def check(ok, code):
    if not ok:
        raise Invalid(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False).encode()


def pairs(items):
    data = dict(items)
    check(len(data) == len(items), "duplicate_key")
    return data


def load(raw):
    data = json.loads(raw, object_pairs_hook=pairs)
    encode(data)
    return data


def digest(value):
    check(re.fullmatch("[0-9a-f]{64}", value), "digest")
    return value


def image(path, expected, frame=None):
    raw = path.read_bytes()
    check(sha(raw) == expected, "image_digest")
    pixels = cv2.imdecode(np.frombuffer(raw, np.uint8), -1)
    check(pixels is not None, "decode")
    if frame:
        check(raw.startswith(b"\xff\xd8\xff") and raw.endswith(b"\xff\xd9")
              and pixels.shape == (frame["height"], frame["width"], 3), "jpeg")


def inputs(root, job):
    pid = job["pool_id"]
    check(re.fullmatch("CLEAN_P0_[0-9a-f]{64}", pid), "pool_id")
    raw = (root / "pools" / (pid + ".json")).read_bytes()
    pool = load(raw)
    country = job["country"]
    check(job["job_id"] == root.name and pool["pool_id"] == pid
          and sha(raw) == job["pool_sha256"] and pool["country"] == country
          and pool["source_job"] == job["source_job"] and pool["module"] == "TSR"
          and pool["state"] == "done", "binding")
    frames = normalize_pool(pool, country, job["source_job"], pool["model"], pool["cut"])
    check(encode(frames) == encode(pool["frames"]), "frame")
    for key in ("scanned", "valid", "excluded", "detected", "boxes", "candidates", "batch_size"):
        check(type(job[key]) is int and job[key] >= 0, "count")
    targets = [t for f in frames for t in f["targets"]]
    check(job["batch_size"] and job["scanned"] == job["valid"] + job["excluded"]
          and job["valid"] >= job["detected"] >= job["candidates"] == len(frames)
          and job["boxes"] >= len(targets) and pool["frame_count"] == len(frames), "coverage")
    if "stages" in job and "unusable" in job["stages"]:
        s = Counter(job["stages"])
        check(s["candidate"]==len(frames) and s["unusable"]+len(frames)==job["detected"],
              "imported candidate totals")
    elif "stages" in job:
        s = Counter(job["stages"])
        check(s["candidate"] == len(frames) and s["excluded"] == job["excluded"]
              and s["boxes"] == job["boxes"] and not s["invalid"]
              and sum(s[k] for k in ("candidate", "shape", "aspect", "small")) == job["detected"]
              and s["usable_boxes"] == sum(t["usable"] for t in targets), "stages")
    for frame in frames:
        raw = Path(frame["path"]).read_bytes()
        pixels = cv2.imdecode(np.frombuffer(raw, np.uint8), 1)
        check(pixels is not None and pixels.shape[:2] == (frame["height"], frame["width"]),
              "source_size")
    for t in targets:
        check(t["score"] >= pool["cut"] and
              ("snapshot" not in job or t["source"] == pool["model"]), "target")
    materials = load((root / "materials.json").read_bytes())
    check(sha(encode(materials)) == job["material_digest"], "catalog")
    seen = set()
    for shape, assets in materials.items():
        for m in assets:
            path = Path(m["path"])
            check(path.is_absolute() and not path.is_symlink() and path.name == m["material"]
                  and path.parent.name.split("_")[0].upper() == country
                  and m["shape"] == shape and m["sha256"] not in seen
                  and m["class"] and type(m["semantic_verified"]) is bool, "material")
            image(path, m["sha256"])
            seen.add(m["sha256"])
    check(seen, "empty_catalog")
    return frames, materials


def plans(frame, materials):
    pins = {"circle": "speed_limit_50.png", "square": "ro_road_sign_f06.png",
            "triangle": "warning_slippery.png"}
    items = []
    for t in frame["targets"]:
        if t["usable"]:
            shape = t["shape"]
            options = sorted(materials.get(shape, []), key=lambda m: (
                m["material"] != pins.get(shape), sha((t["target_id"] + m["sha256"]).encode())))
            items.append((t, options[:5]))
    check(items, "no_usable")
    rounds = [[(t, opts[i]) for t, opts in items if i < len(opts)] for i in range(5)]
    if len(items) > 1:
        rounds.extend([(t, opts[0])] for t, opts in sorted(
            items, key=lambda pair: -pair[0]["score"])[:3] if opts)
    unique = []
    for plan in rounds:
        if plan and plan not in unique:
            unique.append(plan)
    return unique or [[]]


def prob(x, minimum=0):
    return type(x) in (float, int) and minimum <= x <= 1


def hit(h, minimum):
    check(prob(h["iou"], .5) and prob(h["confidence"], minimum)
          and type(h["class_id"]) is int and 0 <= h["class_id"] < 7, "detection")


def independent(r, index):
    check(type(r["object_index"]) is int and r["object_index"] == index
          and r["status"] in ("failed", "unchecked", "passed") and r["reason"], "qc_index")
    pixel = r.get("pixel_check", {})
    if r["status"] == "failed":
        check(r["reason"] not in ("OK", "no_matching_detection") and
              (r["reason"] != "pixel_check_failed" or pixel["passed"] is False), "failed_qc")
    elif r["status"] == "passed":
        check(r["reason"] == "OK" and pixel["passed"] is True
              and abs(pixel.get("bright_diff", 0)) <= 38 and pixel.get("edge_jump", 0) <= 38
              and not r.get("context_error"), "pixel")
        hit(r.get("full_frame_check") or r["model_check"], .35)
    elif r["reason"] == "no_matching_detection":
        check(r["status"] == "unchecked" and pixel["passed"] is True
              and not r.get("full_frame_check")
              and (not r.get("model_check") or r["model_check"]["iou"] < .5), "miss")
    elif r["status"] == "unchecked":
        check(r["reason"] in ("target_too_small", "crop_too_small"), "unchecked")


def secondary(o, r, cut, squares):
    rc = o["rc10m_check"]
    confidence = rc["confidence"]
    check(rc["cut"] == cut and not rc.get("unavailable") and prob(rc["iou"])
          and (rc["iou"] <= .5 if confidence is None else
               prob(confidence) and rc["iou"] >= .5)
          and rc["matched"] is (confidence is not None and confidence >= cut), "rc10m")
    square = o["shape"] == "square"
    check(("square_qc" in o) == square and
          ("qc3_check" in o) == (square and r["reason"] == "no_matching_detection"), "square")
    if not square:
        return
    hints = o["square_qc"]
    squares["total"] += 1
    squares["wide"] += int(hints["location"] == "wide")
    decision = hints["decision"]
    check(decision in ("original_pass", "review_missing", "review_located",
                       "review_defect", "blocked"), "decision")
    squares[decision] += 1
    if "qc3_check" not in o:
        return
    q = o["qc3_check"]
    check(q["model"] == "QC3" and q["cut"] == .75 and q["review_only"] is True
          and q["unavailable"] is False and type(q["matched"]) is bool, "qc3")
    if q["matched"]:
        hit(q, .75)
        check(q["mode"] in ("full", "crop"), "qc3_mode")
    route = "exception"
    bad = {"review_unavailable", "defect_analysis_error", "invalid_image",
           "image_size_mismatch", "invalid_bbox", "invalid_object"}
    if hints["location"] != "unavailable" and not bad.intersection(hints["defects"]):
        if decision == "review_defect":
            route = "hold"
        elif decision in ("review_missing", "review_located") and hints["defects"] == []:
            if not q["matched"]:
                route = "hold"
            elif rc["matched"] and hints["semantic"] != "conflict" and q["class_id"] not in (2, 5):
                route = "candidate"
    check(q["route"] == route, "qc3_route")
    squares["qc3_" + route] += 1
    squares["qc3_hits"] += int(q["matched"])
    squares["qc3_checked"] += 1


def outcome(a, plan, frame, folder, qc3):
    entries = a["targets"]
    check(len(entries) == len(plan), "plan")
    rendered = []
    for e, (t, m) in zip(entries, plan):
        check(e["target_id"] == t["target_id"] and e["material"] == m["material"]
              and e["material_sha256"] == m["sha256"] and e["reason"], "choice")
        if e["reason"] == "rendered":
            rendered.append((t, m))
    check(a["rendered"] is bool(rendered), "rendered")
    if not rendered:
        check(not set(a).intersection(("objects", "image", "image_sha256", "records", "quality")), "empty")
        return (entries[0]["reason"] if entries else "no_asset"), "hold"
    objects, records = a["objects"], a["records"]
    check(len(rendered) == len(objects) == len(records), "object_count")
    output = digest(a["image_sha256"])
    for i, ((t, m), o, r) in enumerate(zip(rendered, objects, records)):
        check(o["target_id"] == t["target_id"] and o["source_bbox"] == t["box"]
              and o["scene_shape"] == o["shape"] == t["shape"]
              and o["material"] == m["material"] and o["material_sha256"] == m["sha256"]
              and o["class"] == m["class"] and o["semantic_verified"] is m["semantic_verified"],
              "object")
        x, y, right, bottom = o["bbox"]
        check(all(type(v) is int for v in o["bbox"]) and 0 <= x < right <= frame["width"]
              and 0 <= y < bottom <= frame["height"], "bbox")
        for previous in objects[:i]:
            l, top, u, v = previous["bbox"]
            check(u <= x or v <= y or right <= l or bottom <= top, "overlap")
        if r["status"] == "passed":
            check(min(right - x, bottom - y) >= 24, "small_pass")
        independent(r, i)
    for r in records:
        if r["status"] == "failed":
            check("image" not in a and "quality" not in a, "early_failure")
            return r["reason"], "hold"
    path = folder / (output + ".jpg")
    check(str(path) == a["image"] and path.resolve() == path and output != frame["frame_id"], "output")
    image(path, output, frame)
    squares = Counter()
    cut=frame["cut"]
    if frame["model"]=="sk-tsr-v3":
        from rc10m_countries import rules,threshold
        cut=threshold(frame["country"],rules())
    for o, r in zip(objects, records):
        secondary(o, r, cut, squares)
    check(all(a["squares"].get(k) == v for k, v in squares.items()) and
          all(squares[k] == v for k, v in a["squares"].items()), "square_counts")
    qc3.update({k: squares["qc3_" + k] for k in ("candidate", "hold", "exception")})
    passed = all(r["status"] == "passed" for r in records)
    rc = all(o["rc10m_check"]["matched"] for o in objects)
    q = a["quality"]
    check(q["passed"] is passed and q["status"] == ("passed" if passed else "unchecked")
          and q["rc10m"] is rc and q["cut"] == cut and q["min_iou"] == .5
          and q["detector"] == "4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd",
          "quality")
    if any(o.get("square_qc", {}).get("defects") for o in objects):
        return "defect_hint", "hold"
    if not passed:
        return "independent_unmatched", ("exception" if squares["qc3_exception"] else
                                         "candidate" if squares["qc3_candidate"] else "hold")
    if not rc:
        return "rc10m_unmatched", "exception"
    if any(o.get("square_qc", {}).get("semantic") == "conflict" for o in objects):
        return "semantic_conflict", "exception"
    if frame["country"] == "DE" and any(
            not o["semantic_verified"] or (r.get("full_frame_check") or r["model_check"])["class_id"] != 0
            for o, r in zip(objects, records)):
        return "speed_check_failed", "exception"
    return "ok", "passed"


def terminal(root, frame, materials, result, batch, qc3):
    fid = frame["frame_id"]
    folder = root / "attempts" / fid / digest(result["token"])
    expected = plans(frame, materials)
    attempts = result["attempts"]
    check(type(result["batch_id"]) is int and result["batch_id"] == batch
          and 1 <= len(attempts) <= len(expected), "batch_or_attempts")
    for i, a in enumerate(attempts, 1):
        reason, route = outcome(a, expected[i-1], frame, folder, qc3)
        passed = route == "passed"
        check(a["number"] == i and type(a["number"]) is int and a["passed"] is passed
              and a["reason"] == reason and a["route"] == route
              and (not passed or i == len(attempts)), "attempt_chain")
    check(result["route"] == route and result["reason"] == reason
          and result["status"] == ("passed" if passed else "failed")
          and ("record" in result) == passed and (passed or len(expected) == len(attempts)), "terminal")
    if passed:
        record = dict(frame=frame, **{k: a[k] for k in ("image", "image_sha256", "objects", "quality")})
        if "batch_id" in result["record"]:
            record["batch_id"] = batch
        check(encode(record) == encode(result["record"]), "record")


def queue(root, job, frames, materials, db):
    name, size = root.name, job["batch_size"]
    check(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "database")
    check(db.execute("SELECT job, stopped, size, n FROM jobs").fetchall()
          == [(name, 0, size, len(frames))], "queue_job")
    db.row_factory = sqlite3.Row
    stats, qc3, routes = Counter(), Counter(), Counter()
    batches, winners, tokens, outputs, rejected = [], {}, set(), set(), set()
    reasons = Counter()
    for seq, row in enumerate(db.execute("SELECT * FROM items ORDER BY seq")):
        frame = frames[seq]
        fid = frame["frame_id"]
        check(row["job"] == name and row["seq"] == seq and row["fid"] == fid
              and encode(load(row["frame"])) == encode(frame), "queue_frame")
        check(row["state"] in ("done", "failed") and row["result"]
              and all(row[k] is None for k in ("expires", "token", "owner")), "unfinished")
        result = load(row["result"])
        failures = load(row["failures"])
        check(result["frame_id"] == fid and isinstance(failures, list) and
              all(f["status"] == "failed" and f["reason"] for f in failures), "result")
        batch = seq // size + 1
        if seq % size == 0:
            n = min(size, len(frames) - seq)
            batches.append(dict(id=batch, total=n, done=n, passed=0, failed=0))
        if row["state"] == "failed":
            check(len(failures) == 3 and result == dict(frame_id=fid, status="failed",
                  attempts=failures, reason=failures[-1]["reason"]), "worker_failure")
            stats["worker_failed"] += 1
        else:
            terminal(root, frame, materials, result, batch, qc3)
            check(len(failures) < 3 and result["token"] not in tokens, "lease")
            tokens.add(result["token"])
        stats["worker_failures"] += len(failures)
        attempts = result["attempts"]
        stats["attempts"] += len(attempts)
        stats["rendered"] += int(any(a.get("rendered") for a in attempts))
        stats["retried"] += int(len(attempts) > 1 and row["state"] == "done")
        stats["done"] += 1
        routes[result.get("route", "worker_failed")] += 1
        batches[-1][result["status"]] += 1
        if result["status"] == "passed":
            record = result["record"]
            check(record["image_sha256"] not in outputs, "duplicate_output")
            outputs.add(record["image_sha256"])
            winners[fid] = (record, batch)
            stats["first_passed"] += int(len(attempts) == 1)
            stats["qc_passed"] += 1
            stats["objects"] += len(record["objects"])
            if len(attempts) > 1:
                stats["recovered_objects"] += len(record["objects"])
            stats["recovered"] += int(len(attempts) > 1)
        else:
            stats["failed"] += 1
            reasons[result["reason"]] += 1
            rejected.update(a.get("image_sha256") for a in attempts)
    check(stats["done"] == len(frames), "missing_frame")
    stats["exceptions"] = routes["exception"]
    check(not rejected.intersection(outputs), "failed_image")
    return stats, batches, winners, qc3, routes, reasons


def delivery(package, winners, job):
    manifest = readback(package)
    check(manifest["country"] == job["country"] and
          {r["frame_id"] for r in manifest["frames"]} == set(winners), "package_coverage")
    explicit = 0
    for row in manifest["frames"]:
        fid = row["frame_id"]
        ann = load((package / (fid + ".json")).read_bytes())
        expected, batch = winners[fid]
        actual = ann["record"]
        present = False
        for item in (row, ann, actual):
            if "batch_id" in item:
                check(type(item["batch_id"]) is int and item["batch_id"] == batch, "package_batch")
                present = True
            check(item.get("job_id", job["job_id"]) == job["job_id"], "package_job")
        explicit += int(present)
        if "batch_id" not in expected:
            actual.pop("batch_id", None)
        check(encode(actual) == encode(expected) and row["image_sha256"] == expected["image_sha256"],
              "package_record")
    return dict(frames=len(winners), explicit_batches=explicit, mode=manifest["mode"],
                training_eligible=manifest["training_eligible"])


def audit(root, package=None):
    root = Path(root).resolve(strict=True)
    dbfile = root / "queue.db"
    files = [dbfile, root / "queue.db-wal", root / "job.json", root / "summary.json",
             root / "materials.json"]
    job = load(files[2].read_bytes())
    check(re.fullmatch("CLEAN_P0_[0-9a-f]{64}", job["pool_id"]), "pool_id")
    files.append(root / "pools" / (job["pool_id"] + ".json"))

    def stamp():
        return [(p.stat().st_mtime_ns, p.stat().st_size) if p.exists() else None for p in files]

    before = stamp()
    check(encode(job) == encode(load(files[2].read_bytes())), "changed")
    summary = load(files[3].read_bytes())
    check(summary["state"] in ("processed", "delivered", "completed", "done"), "unfinished")
    frames, materials = inputs(root, job)
    # Even SQLite mode=ro can create -shm files. Replay WAL only on a private copy.
    with tempfile.TemporaryDirectory() as tmp:
        for f in files[:2]:
            if f.exists():
                shutil.copyfile(f, Path(tmp) / f.name)
        with closing(sqlite3.connect(str(Path(tmp) / dbfile.name))) as db:
            db.execute("PRAGMA query_only=ON")
            counts, batches, winners, qc3, routes, reasons = queue(root, job, frames, materials, db)
    check(all(summary[k] == job[k] for k in ("job_id", "country", "source_job"))
          and summary["reasons"] == reasons, "summary")
    for k in ("scanned", "excluded", "valid", "detected", "boxes", "candidates"):
        counts[k] = job[k]
    for k in ("queued", "running", "done", "failed", "qc_passed", "attempts", "exceptions",
              "rendered", "recovered", "scanned", "excluded", "valid", "detected", "boxes", "candidates"):
        check(summary["counts"][k] == counts[k], "summary_counts")
        counts.setdefault(k, 0)
    check(not counts["worker_failed"], "worker_failed")
    check(encode(summary["batches"]) == encode(batches), "summary_batches")
    report = summary.get("delivery", {})
    result = delivery(Path(package), winners, job) if package else None
    if summary["state"] == "delivered":
        check(report.get("readback") is True, "delivery_state")
    if report.get("readback"):
        check(result and summary["counts"]["delivered"] == report["count"] == len(winners)
              and report["mode"] == result["mode"]
              and report["training_eligible"] is result["training_eligible"], "delivery")
    else:
        check(not summary["counts"]["delivered"], "delivered")
    check(before == stamp(), "changed")
    for k in ("first_passed", "objects", "retried"):
        counts.setdefault(k, 0)
    counts["first_objects"] = counts["objects"] - counts["recovered_objects"]
    counts.setdefault("recovered_objects", 0)
    return dict(ok=True, country=job["country"], counts=dict(counts), batches=batches,
                qc3=dict(qc3), routes=dict(routes), package=result)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--package", type=Path)
    args = parser.parse_args()
    try:
        result = audit(args.root, args.package)
    except Exception as exc:
        result = dict(ok=False, error=str(exc) if isinstance(exc, Invalid) else type(exc).__name__)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
