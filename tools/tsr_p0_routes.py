"""Offline handoff of render_selected QC3 routes and engine attempt audit."""
import copy
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np

if __package__:
    from . import tsr_p0_manifest as manifest
    from .render_selected import supplement_squares, square_counts
else:
    import tsr_p0_manifest as manifest
    from render_selected import supplement_squares, square_counts


def _require(ok, reason):
    if not ok:
        raise ValueError(reason)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        _require(key not in result, "duplicate_json_key")
        result[key] = value
    return result


def _read(path):
    _require(not path.is_symlink() and path.is_file(), "missing_or_linked_file")
    data = json.loads(path.read_bytes(), object_pairs_hook=_unique)
    manifest._encoded(data)
    _require(isinstance(data, dict), "invalid_document")
    return data


def _image(path, sha, frame, jpeg=False):
    _require(not path.is_symlink() and path.is_file(), "missing_image")
    data = path.read_bytes()
    _require(hashlib.sha256(data).hexdigest() == sha, "image_sha_mismatch")
    _require(data and (not jpeg or data.startswith(b"\xff\xd8")), "image_format")
    im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    _require(im is not None and im.shape[:2] == (frame["height"], frame["width"]),
             "image_dimensions")


def _box(box, frame):
    _require(isinstance(box, list) and len(box) == 4 and
             all(type(v) in (int, float) for v in box) and
             0 <= box[0] < box[2] <= frame["width"] and
             0 <= box[1] < box[3] <= frame["height"], "invalid_bbox")
    return tuple(box)


def _review(row):
    for key in ("review", "human_review", "review_status", "manual_review", "status"):
        value = row.get(key)
        if isinstance(value, dict):
            value = value.get("status")
        _require(value not in ("issue", "reject", "rejected", "disapproved"), "human_rejected")
    _require(not any(row.get(k) for k in ("rejected", "human_rejected", "manual_rejected")),
             "human_rejected")


def _replay(obj, check):
    # Reuse the producer's decision logic without invoking a model or reading a JPEG.
    class Recorded:
        def check(self, *args):
            return check

    clone = dict(obj)
    clone.pop("qc3_check", None)
    record = dict(object_index=0, status="unchecked", reason="no_matching_detection",
                  pixel_check={"passed": True})
    supplement_squares([clone], [record], square_counts(), Recorded(), None, True)
    _require(manifest._encoded(clone.get("qc3_check")) == manifest._encoded(check),
             "qc3_evidence_mismatch")


def _completed(row):
    return (row.get("completed") or row.get("passed") or
            row.get("status") in ("passed", "done", "completed"))


def _handoff(root, stem, rows, frame, ann, review):
    task = frame["source_job"][:10]
    det = ann["detection"]
    _require(isinstance(review, dict), "invalid_review")
    if "index" in frame:
        _require(type(frame["index"]) is int and frame["index"] == int(stem[-6:]), "frame_index")
    for item in (ann, det, frame, review, ann["quality"]):
        _review(item)
        manifest._check(item, {k: frame[k] for k in ("country", "source_job", "frame_id", "sha256")})
        manifest._check(item, dict(stem=stem, task=task))
    if frame.get("review_required") or ann.get("review_required") or det.get("review_required"):
        _require(review.get("status") == "approved" and
                 review.get("note") == frame["country"] + ":" + frame["sha256"], "approval_required")
    _require(det["task"] == task and det["stem"] == stem and ann["country"] == frame["country"]
             and det["model"] == frame["model"] and type(det["cut"]) in (float, int)
             and det["cut"] == frame["cut"], "detection_binding")
    source = Path(frame["path"])
    _require(ann["source_path"] == str(frame["path"]) and ann["source_image"] == source.name
             and ann["image"] == stem + "_composed.jpg" and
             all(type(ann[k]) is int and ann[k] == frame[k] for k in ("width", "height")),
             "image_binding")
    _image(source, frame["sha256"], frame)
    _image(root / ann["image"], det["output_sha"], frame, True)
    quality = ann["quality"]
    if quality["status"] == "passed" and quality["passed"] is True:
        return None, "already_passed"
    _require(quality["status"] == "unchecked" and quality["passed"] is False, "frame_quality")
    objects = ann["objects"]
    records = quality["objects"]
    _require(isinstance(objects, list) and isinstance(records, list) and
             len(objects) == len(records) > 0, "quality_count")
    indexed = {}
    for route, row in rows:
        _review(row)
        i = row["object_index"]
        _require(type(i) is int and 0 <= i < len(objects) and i not in indexed, "route_index")
        _require(row["output_sha"] == det["output_sha"] and
                 _box(row["bbox"], frame) == _box(objects[i]["bbox"], frame), "route_binding")
        indexed[i] = route
    targets = {tuple(t["box"]): t for t in frame["targets"]}
    selected, seen, boxes = set(), set(), set()
    for i, (obj, rec) in enumerate(zip(objects, records)):
        _review(obj)
        _review(rec)
        box = _box(obj["bbox"], frame)
        target = targets.get(_box(obj["source_bbox"], frame))
        _require(target and target["target_id"] not in seen and box not in boxes and
                 target["shape"] == obj["scene_shape"] == obj["shape"], "target_binding")
        _review(target)
        manifest._check(obj, dict(target_id=target["target_id"], object_index=i,
                                  country=frame["country"], frame_id=frame["frame_id"]))
        seen.add(target["target_id"])
        boxes.add(box)
        _require(type(rec["object_index"]) is int and rec["object_index"] == i and
                 obj["detection_task"] == task and obj["frame_qc"] == quality["status"],
                 "object_binding")
        _require(rec["pixel_check"]["passed"] is True and rec["status"] in ("passed", "unchecked")
                 and rec.get("context_error") is None, "quality_failed")
        if i not in indexed:
            _require("qc3_check" not in obj and rec["status"] == "passed", "incomplete_routes")
            continue
        check = obj["qc3_check"]
        _require(check["route"] == indexed[i] and rec["status"] == "unchecked" and
                 rec["reason"] == "no_matching_detection", "route_quality")
        _require(indexed[i] != "exception", "qc3_exception")
        _review(check)
        _require(obj["scene_shape"] == "square" and check["unavailable"] is False,
                 "invalid_qc3")
        _replay(obj, check)
        if target["usable"] and not _completed(target) and not _completed(obj):
            selected.add(target["target_id"])
    if not selected or _completed(frame) or _completed(ann):
        return None, "already_completed_or_disabled"
    retry = copy.deepcopy(frame)
    for target in retry["targets"]:
        target["usable"] = target["target_id"] in selected
    return retry, "retry"


def import_routes(output_dir, frames, country, source_job):
    """Require trusted, review-filtered standard frames. Fail closed per stem."""
    root = Path(output_dir)
    doc = _read(root / "qc3_routes.json")
    routes = doc["routes"]
    _require(type(doc["version"]) is int and doc["version"] == 1 and doc["model"] == "QC3"
             and doc["cut"] == .75 and doc["review_only"] is True and
             set(routes) == {"candidate", "hold", "exception"}, "route_schema")
    task = source_job[:10]
    _require(re.fullmatch("[a-f0-9]{10}", task), "source_job")
    manifest._check(doc, dict(country=country, source_job=source_job, task=task))
    if (root / "summary.json").exists():
        summary = _read(root / "summary.json")
        _require(summary["country"] == country and summary["from_detect"] == task,
                 "summary_binding")
    _require(isinstance(frames, list) and frames, "empty_frames")
    binding = manifest._binding(country, source_job, frames[0]["model"], frames[0]["cut"])
    manifest._frames(frames, binding, "targets", verify=False, frozen=True)
    by_sha = {f["sha256"]: f for f in frames}
    review_file = root / ("tsr_rc10m_" + task + ".json")
    reviews = _read(review_file) if review_file.exists() else {}
    grouped = defaultdict(list)
    for route, items in routes.items():
        _require(isinstance(items, list), "route_list")
        for row in items:
            grouped[row["stem"]].append((route, row))
    result = dict(retry_frames=[], exceptions=[], skipped=[], audit=[])
    annotations = root / "annotations"
    _require(annotations.resolve().parent == root.resolve(), "annotation_directory")
    loaded = {}
    owners = defaultdict(set)
    for stem in grouped:
        if isinstance(stem, str) and re.fullmatch("rc10m_" + task + "_[0-9]{6}", stem):
            try:
                ann = _read(annotations / (stem + ".json"))
                owners[ann["detection"]["sha"]].add(stem)
                loaded[stem] = ann
            except (ValueError, KeyError, TypeError, OSError):
                pass
    for stem, rows in grouped.items():
        audit = dict(stem=stem, routes=[dict(route=r, evidence=x) for r, x in rows])
        result["audit"].append(audit)
        try:
            _require(stem in loaded, "invalid_stem_or_annotation")
            ann = loaded[stem]
            sha = ann["detection"]["sha"]
            audit["frame_id"] = sha
            _require(sha in by_sha and len(owners[sha]) == 1, "ambiguous_or_unknown_frame")
            for _, row in rows:
                manifest._check(row, dict(country=country, source_job=source_job, task=task,
                                          frame_id=sha, sha=sha))
            retry, reason = _handoff(root, stem, rows, by_sha[sha], ann, reviews.get(stem, {}))
            if retry:
                result["retry_frames"].append(retry)
            else:
                result["skipped"].append(dict(stem=stem, reason=reason))
        except (ValueError, KeyError, TypeError, AttributeError, OSError, cv2.error) as exc:
            reason = str(exc) if isinstance(exc, ValueError) else "invalid_evidence"
            result["exceptions"].append(dict(stem=stem, reason=reason))
        audit["reason"] = reason
    return result


def consume_attempts(results):
    """Count retries by frame and keep evidence by attempt and object."""
    output = dict(frames=0, attempts=0, auto_rework=0, rework_attempts=0,
                  rework_success=0, final_exceptions=0, terminal_rejected=0,
                  passed=0, qc3_counts=dict(candidate=0, hold=0, exception=0), audit=[])
    seen = {}
    for result in results:
        fid = result["frame_id"]
        encoded = manifest._encoded(result)
        _require(isinstance(fid, str) and fid, "frame_id")
        if fid in seen:
            _require(seen[fid] == encoded, "conflicting_result")
            continue
        seen[fid] = encoded
        attempts = result["attempts"]
        _require(isinstance(attempts, list) and attempts and
                 result["status"] in ("passed", "failed"), "invalid_result")
        passed = result["status"] == "passed"
        queue_error = all(a.get("status") == "failed" and "route" not in a for a in attempts)
        events = []
        for n, attempt in enumerate(attempts, 1):
            number = attempt.get("number", n)
            route = "exception" if queue_error else attempt["route"]
            success = passed and n == len(attempts)
            _require(type(number) is int and number == n and
                     route in ("passed", "candidate", "hold", "exception") and
                     (route == "passed") == success and attempt.get("passed", False) is success,
                     "attempt_sequence")
            evidence = []
            for i, obj in enumerate(attempt.get("objects", [])):
                if "qc3_check" not in obj:
                    continue
                check = obj["qc3_check"]
                _require(check["route"] in output["qc3_counts"] and not success, "qc3_route")
                output["qc3_counts"][check["route"]] += 1
                evidence.append(dict(object_index=i, target_id=obj.get("target_id"),
                                     bbox=obj.get("bbox"), material=obj.get("material"),
                                     qc3_check=check))
            events.append(dict(number=n, route=route, reason=attempt.get("reason"),
                               image_sha256=attempt.get("image_sha256"), qc3=evidence,
                               targets=attempt.get("targets", [])))
        _require(result.get("route", route) == route, "terminal_route")
        exception = route == "exception" or any(
            e["qc3_check"]["route"] == "exception" for e in events[-1]["qc3"])
        retried = len(events) > 1 and not queue_error
        terminal = "passed" if passed else ("final_exceptions" if exception else "terminal_rejected")
        output[terminal] += 1
        output["frames"] += 1
        output["attempts"] += len(events)
        output["auto_rework"] += retried
        output["rework_attempts"] += len(events) - 1 if retried else 0
        output["rework_success"] += retried and passed
        output["audit"].append(dict(frame_id=fid, terminal=terminal, attempts=events))
    return copy.deepcopy(output)
