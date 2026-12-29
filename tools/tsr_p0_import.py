"""Read-only production TSR import. See docs/tsr_p0_import.md."""
import argparse
import hashlib
import json
from pathlib import Path
import re

import cv2
import numpy as np

if __package__:
    from . import rc10m_countries as countries, tsr_p0_manifest as manifest
    from .rc10m_infer import VERSION
else:
    import rc10m_countries as countries
    import tsr_p0_manifest as manifest
    from rc10m_infer import VERSION


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON field")
    return obj


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Inputs:
    def __init__(self):
        self.hashes = {}

    def read(self, path, default=None):
        path = Path(path)
        require(not path.is_symlink(), "linked metadata")
        if default is not None and not path.exists():
            self.hashes[str(path)] = None
            return default
        raw = path.read_bytes()
        digest = sha(raw)
        require(self.hashes.setdefault(str(path), digest) == digest, "metadata changed")
        return json.loads(raw, object_pairs_hook=unique)

    def verify(self):
        for name, digest in self.hashes.items():
            p = Path(name)
            require(not p.is_symlink() and
                    (not p.exists() if digest is None else sha(p.read_bytes()) == digest),
                    "source metadata changed: " + name)


def index(rows):
    require(isinstance(rows, list) and rows, "empty pool")
    by_path = {r["path"]: r for r in rows}
    require(len(rows) == len(by_path), "duplicate path")
    return by_path


def prescreen(inputs, path, binding, root, minimum, reviews, required):
    job = binding["source_job"]
    require(binding["model"] == VERSION and re.fullmatch("[a-f0-9]{10}", job),
            "RC10M model/task")
    doc = inputs.read(path)
    expected = dict(country=binding["country"], model=VERSION, cut=binding["cut"],
                    min_px=minimum)
    manifest._check(doc, dict(binding, task=job, dir=str(root)))
    # rc10m_replay_task publishes a task ID instead of ok, without the UI limit.
    replay = "ok" not in doc and doc.get("task") == job
    require((replay or doc.get("ok") is True) and doc["finished"] is True and not doc.get("error")
            and doc["done"] == doc["total"] and 1 <= doc["total"] <= (1000000 if replay else 3000)
            and doc["source_dir"] == str(root), "incomplete or wrong prescreen")
    require(type(doc["total"]) is int and type(doc["done"]) is int, "prescreen counts")
    if Path(path).name.startswith("prescreen_"):
        require(Path(path).name == "prescreen_" + job + ".json", "prescreen filename")
    rows = index(doc["results"])
    manifest._check(doc, dict(usable=len(rows), usable_hits=len(rows)))
    require(Path(reviews).is_dir(), "trusted reviews directory required")
    decisions = inputs.read(Path(reviews) / ("tsr_rc10m_" + job + ".json"), {})
    stems = set()
    for rec in rows.values():
        for obj in (doc, rec):
            manifest._check(obj, dict(expected, task=job, source_job=job))
            require(expected.keys() <= obj.keys() and type(obj["review_required"]) is bool,
                    "missing detector binding")
        stem = rec["stem"]
        require(rec["task"] == job and re.fullmatch("rc10m_" + job + "_[0-9]{6}", stem)
                and int(stem[-6:]) < doc["total"] and stem not in stems, "prescreen stem")
        stems.add(stem)
        decision = decisions.get(stem, {})
        require(decision.get("status") in (None, "approved"), "rejected review")
        if required or doc["review_required"] or rec["review_required"]:
            require(decision.get("status") == "approved" and
                    decision.get("note") == binding["country"] + ":" + rec["sha"],
                    "missing country approval")
        hits = []
        for det in rec["dets"]:
            manifest._check(det, dict(binding, source=VERSION, box=det["bbox"],
                                      score=det["conf"], **{"class": "traffic sign"}))
            hits.append(dict(det, box=det["bbox"], score=det["conf"], source=VERSION))
        manifest._check(rec, dict(sha256=rec["sha"], n=len(hits),
                                  usable=sum(h["usable"] is True for h in hits)))
        require(any(h["usable"] is True for h in hits), "empty prescreen candidate")
        rec.update(sha256=rec["sha"], hits=hits)
    return rows


def single_boxes(items, binding):
    """Group the early SK export without treating a path as a whole-frame selection."""
    groups = {}
    for item in items:
        manifest._check(item, dict(binding, task=binding["source_job"], source="sk-tsr-v3",
                                   label="OTHER"))
        box = item.get("box")
        require(not {"boxes", "targets", "hits"}.intersection(item)
                and isinstance(box, list) and len(box) == 4 and all(type(x) is int for x in box)
                and manifest._prob(item.get("det")), "invalid SK single box")
        name = item["path"]
        group = groups.setdefault(name, {})
        key = tuple(box)
        if key in group:
            require(manifest._encoded(group[key]) == manifest._encoded(item),
                    "conflicting SK duplicate")
        group[key] = item
    return groups


def match_single_boxes(group, frame, hits):
    by_box = {tuple(h["box"]): h for h in hits}
    require(len(by_box) == len(hits), "ambiguous SK evidence")
    for box, item in group.items():
        hit = by_box.get(box)
        require(hit and hit["label"] == "OTHER" and manifest._prob(hit.get("detection"))
                and item["det"] == hit["detection"], "unmatched SK detection")
        manifest._check(item, dict(score=hit["score"], detection=hit["detection"],
                                   **{k: frame[k] for k in ("sha256", "width", "height",
                                                            "camera", "timestamp_ms", "frame_id")}))
        require("sha256" in item and all(type(item.get(k)) is int for k in ("width", "height")),
                "missing SK image evidence")


def screen(inputs, folder, binding, root, required, single=False):
    folder = Path(folder)
    status = inputs.read(folder / "status.json")
    cfg = status["config"]
    require(status["id"] == binding["source_job"] and status["state"] in ("done", "review")
            and cfg["directory"] == str(root) and cfg["policy"] == binding["model"]
            and cfg["confidence"] == binding["cut"], "frame_screen binding")
    if single:
        require(cfg.get("source_root") == str(root), "SK source root")
        manifest._check(cfg, {"detector": binding["model"]})
        manifest._check(status, binding)
    else:
        require(cfg.get("country") == binding["country"] and cfg.get("detector") == binding["model"],
                "frame_screen country/detector")
    manifest._check(cfg, dict(binding, task=binding["source_job"]))
    if binding["model"] == VERSION and cfg.get("parent_job"):
        raise ValueError("RC10M replay requires prescreen and its task reviews")
    labels = cfg["labels"]
    require(isinstance(labels, list) and labels and all(map(manifest._string, labels)),
            "empty task labels")
    rows = index(inputs.read(folder / "rows.json"))
    manifest._check(status, dict(matched=len(rows)))
    excluded = inputs.read(folder / "excluded.json", [])
    approved = inputs.read(folder / "approved.json", [])
    require(isinstance(excluded, list) and isinstance(approved, list), "review lists")
    for row in rows.values():
        require(all(h.get("label") in labels for h in row["hits"]), "task label mismatch")
        row["_blocked"] = row["sha256"] in excluded or (required and row["sha256"] not in approved)
    return rows


def import_frames(source, *, root, country, source_job, model, cut, min_px=24,
                  screen_dir=None, prescreen_file=None, reviews=None, std_shape=None,
                  expected_snapshot=None):
    """Return (frames, info) for tsr_p0_run.prepare. Inputs must be trusted exports."""
    binding = manifest._binding(country, source_job, model, cut)
    require(.01 <= cut <= .99 and type(min_px) is int and 16 <= min_px <= 512,
            "threshold")
    require(not model.lower().startswith("rc10m") or model == VERSION, "unknown RC10M")
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root and root.is_dir()
            and root.parent != root, "source root")
    config = countries.rules()
    required = country not in config["existing"]
    inputs = Inputs()
    source = Path(source)
    doc = inputs.read(source)
    manifest._check(doc, dict(binding, module="TSR", state="done", task=source_job))
    legacy = False
    groups = {}
    skipped = set()
    if "pool_id" in doc:
        pid = doc["pool_id"]
        require(re.fullmatch("(SK_OTHER_SIM_|CLEAN_)[A-Za-z0-9_]+", pid)
                and "results" not in doc, "pool identity")
        legacy = pid.startswith("SK_OTHER_SIM_")
        if legacy:
            prefix = "SK_OTHER_SIM_" + source_job[:8]
            items = doc.get("items")
            require(isinstance(items, list) and items, "empty legacy pool")
            if any("box" in item for item in items):
                require(model == "sk-tsr-v3" and country == "SK"
                        and re.fullmatch("[0-9a-f]{32}", source_job)
                        and countries.path_codes(root, config) == {"SK"}, "SK task scope")
                groups = single_boxes(items, binding)
            require((pid == prefix or (groups and pid == prefix + "_clean"))
                    and doc["source_job"] == source_job
                    and screen_dir and "frames" not in doc, "legacy evidence required")
        else:
            require(doc["country"] == country and "items" not in doc, "CLEAN country")
        if groups:
            selected = {name: next(iter(group.values())) for name, group in groups.items()}
            manifest._check(doc, dict(count=len(items), frame_count=len(selected)))
        else:
            selected = index(doc["items" if legacy else "frames"])
            manifest._check(doc, dict(count=len(selected), frame_count=len(selected)))
        require(bool(screen_dir) != bool(prescreen_file), "choose one trusted detector export")
    else:
        require(not screen_dir and not prescreen_file and "frames" not in doc and "items" not in doc,
                "ambiguous prescreen")
        selected = index(doc["results"])
        prescreen_file = source

    if screen_dir:
        require(not reviews, "use prescreen-file for RC10M task reviews")
        evidence = screen(inputs, screen_dir, binding, root, required, bool(groups))
    else:
        require(reviews, "reviews required")
        evidence = prescreen(inputs, prescreen_file, binding, root, min_px, reviews, required)
    require(selected.keys() <= evidence.keys(), "missing detector evidence")
    frames, seen = [], set()
    boxes = 0
    for name, item in selected.items():
        path = Path(name)
        require(path.is_absolute() and root in path.parents and ".." not in path.parts
                and (groups or "无用数据" not in path.parts) and path.suffix.lower() in (".jpg", ".jpeg", ".png")
                and path.resolve(strict=True) == path and path.is_file()
                and countries.choose(country, path.parent, config) == country, "source scope")
        row = evidence[name]
        require(not row.get("_blocked"), "excluded or unapproved frame")
        manifest._check(row, dict(binding, task=source_job, source=model))
        manifest._check(item, dict(binding, task=source_job, source=model,
                                  **{k: row[k] for k in ("sha256", "width", "height")}))
        if "targets" in item:
            require(all(t.get("source") == model for t in item["targets"]), "target source")
        hits = row["hits"]
        require(hits and all(h["source"] == model and not h.get("manual_reclassified")
                             and (not legacy or bool(groups) or h["label"] == "OTHER") for h in hits),
                "detector source or label")
        merged = dict(row)
        for key in ("camera", "timestamp_ms", "frame_id"):
            if key in item:
                manifest._check(row, {key: item[key]})
                merged[key] = item[key]
        frame = manifest.make_frame(merged, **binding, verify_files=False)
        if groups:
            match_single_boxes(groups[name], frame, hits)
            if "无用数据" in path.parts:
                skipped.add(name)
                continue
        elif legacy or "targets" in item:
            key = "boxes" if legacy else "targets"
            original = manifest.make_frame(dict(item, hits=item[key], camera=frame["camera"],
                                                 timestamp_ms=frame["timestamp_ms"]), **binding,
                                           verify_files=False)
            def signature(f):
                return sorted((t["box"], t["score"], t.get("source", model)) for t in f["targets"])
            require(signature(original) == signature(frame), "detector boxes differ")
            if legacy:
                det = {tuple(h["box"]): h.get("detection", .5) for h in hits}
                require(all(b["det"] == det[tuple(b["box"])] for b in item[key]), "det mismatch")
        require(frame["sha256"] not in seen, "duplicate content")
        seen.add(frame["sha256"])
        raw = path.read_bytes()
        require(sha(raw) == frame["sha256"], "image changed")
        image = cv2.imdecode(np.frombuffer(raw, np.uint8),
                             cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        require(image is not None and image.shape[:2] == (frame["height"], frame["width"]),
                "image geometry")
        if std_shape is None:
            if __package__:
                from .batch_replace import std_shape
            else:
                from batch_replace import std_shape
        for target, hit in zip(frame["targets"], hits):
            require(target["score"] >= cut, "below cut")
            x, y, r, b = target["box"]
            shape = std_shape(image, target["box"])
            require(shape in ("circle", "triangle", "square", "unknown"), "shape")
            usable = shape != "unknown" and min(r-x, b-y) >= min_px
            manifest._check(hit, {"shape": shape})
            require(hit.get("usable", usable) is usable, "usable mismatch")
            selected_box = not groups or tuple(target["box"]) in groups[name]
            target.update(shape=shape, usable=usable and selected_box)
        if "targets" in item:
            require(original == frame, "CLEAN targets changed")
        boxes += len(hits)
        if any(t["usable"] for t in frame["targets"]):
            frames.append(frame)
    require(frames, "no executable frames")
    if doc.get("pool_id", "").startswith("CLEAN_P0_"):
        require(manifest.normalize_pool(doc, **binding) == frames, "snapshot mismatch")
    for name in selected.keys() - skipped:
        path = Path(name)
        require(path.resolve(strict=True) == path, "source path changed")
        manifest._verify(path, evidence[name]["sha256"])
    inputs.verify()
    snapshot = manifest._digest([binding, str(root), min_px, config, inputs.hashes, frames])
    require(expected_snapshot is None or snapshot == expected_snapshot, "source snapshot changed")
    n = len(selected)
    valid = n - len(skipped)
    return frames, dict(binding, snapshot=snapshot, scanned=n, excluded=len(skipped),
                        valid=valid, detected=valid,
                        boxes=boxes, candidates=len(frames), stages=dict(candidate=len(frames),
                        unusable=valid-len(frames)), inputs=inputs.hashes, min_px=min_px)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    for name in ("root", "country", "source-job", "model"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument("--cut", type=float, required=True)
    parser.add_argument("--min-px", type=int, default=24)
    for name in ("screen-dir", "prescreen-file", "reviews", "expected-snapshot"):
        parser.add_argument("--" + name)
    args = vars(parser.parse_args())
    output = args.pop("output").resolve()
    root = Path(args["root"]).resolve()
    require(output != root and root not in output.parents, "output inside source")
    frames, info = import_frames(**args)
    pool = manifest.freeze_pool(frames, output)
    print(json.dumps(dict(pool=str(pool), info=info), ensure_ascii=False))


if __name__ == "__main__":
    main()
