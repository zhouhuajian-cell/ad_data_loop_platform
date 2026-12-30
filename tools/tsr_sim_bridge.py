"""Frame-screen review to render_selected and TSR Sim V2 slots, without detection.

Default output is isolated. --register adds immutable RC10M job sidecars needed by
render_selected --list <out>/render-list.json --country <country>. The V2 pool
is a data contract only; the legacy SK runner owns fixed destructive output paths.
"""
import argparse
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

import rc10m_countries as countries
import rc10m_loop as loop
from tsr_qc3_cpu import SHA as QC_SHA

FRAME_ROOT = Path("/data/avsynth/state/frame_screen")
POLICIES = {loop.VERSION + "+qc3-075" + suffix for suffix in ("", "-b2")}
FINE = {"rc16sem-lite-v2", "rc16sem-full-v2"}


def _read(path):
    return json.loads(path.read_bytes())


def _encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, sort_keys=True).encode()


def _local(folder):
    folder = Path(folder).absolute()
    if folder.resolve(strict=True) != folder or not folder.is_dir():
        raise ValueError("need an existing local directory, no links")
    if os.name == "nt":
        import ctypes
        if ctypes.windll.kernel32.GetDriveTypeW(folder.anchor) != 3:
            raise ValueError("fixed local drive required")
    elif subprocess.check_output(["findmnt", "-T", str(folder), "-no", "FSTYPE"],
                                 text=True).strip() not in ("ext4", "xfs", "btrfs"):
        raise ValueError("local disk required")
    return folder


def _attach(folder, state, rows):
    # Reuse the online classifier overlay, including human corrections and triage.
    path = countries.DASHBOARD / "fine35.py"
    if not path.is_file():
        path = Path("/opt/ue5_synth/dashboard/fine35.py")
    spec = importlib.util.spec_from_file_location("review_overlay", path)
    overlay = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(overlay)
    overlay.attach(folder, state, rows)


def _stamp(folder):
    result = {}
    for file in ("status.json", "config.json", "rows.json", "approved.json", "excluded.json",
                 "fine35-2.sqlite3", "face-review.json", "tsr-human.sqlite3", "tsr-human.sqlite3-wal"):
        p = folder / file
        if p.is_symlink():
            raise ValueError("linked review file")
        if p.exists():
            st = p.stat()
            result[file] = (st.st_ino, st.st_mtime_ns, st.st_size)
    return result


def _selection(rows, tracks):
    if tracks is None:
        return None
    selected = set()
    for track in tracks["tracks"]:
        best = track["best"]
        i, j = best["row_index"], best["hit_index"]
        if (type(i) is not int or type(j) is not int or not 0 <= i < len(rows)
                or not 0 <= j < len(rows[i]["hits"]) or (i, j) in selected):
            raise ValueError("invalid track selection")
        if best.get("sha256", rows[i]["sha256"]) != rows[i]["sha256"]:
            raise ValueError("track source mismatch")
        selected.add((i, j))
    return selected


def _image(row):
    from PIL import Image
    import cv2
    import io
    import numpy as np
    p = Path(row["path"])
    if not p.is_absolute() or p.suffix.lower() not in loop.EXT or p.resolve(strict=True) != p:
        raise ValueError("only original image paths supported")
    raw = p.read_bytes()
    if hashlib.sha256(raw).hexdigest() != row["sha256"]:
        raise ValueError("source changed")
    with Image.open(io.BytesIO(raw)) as pic:
        if pic.getexif().get(274, 1) != 1:
            raise ValueError("EXIF orientation")
    im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if im is None or im.shape[:2] != (row["height"], row["width"]):
        raise ValueError("source geometry changed")
    return im


def _geometry(image, box):
    from batch_replace import std_shape
    return std_shape(image, box)


def _record(row, number, task, country, cfg, min_px, selected, rules, info):
    path = Path(row["path"])
    countries.choose(country, path.parent, rules)
    cut = max(countries.threshold(country, rules), cfg["confidence"])
    if not .01 <= cut <= .99:
        raise ValueError("invalid cutoff")
    stem = f"rc10m_{task}_{number:06d}"
    record = dict(stem=stem, path=str(path), file=path.name, seq=path.parent.name,
                  sha=row["sha256"], width=row["width"], height=row["height"],
                  n=len(row["hits"]), usable=0, dets=[], country=country, model=loop.VERSION,
                  cut=cut, min_px=min_px, task=task, review_required=country not in rules["existing"],
                  source_job=info["source_job"], fine_model=info["model"], route=cfg["tsr_route"])
    if number > 999999:
        raise ValueError("frame index exceeds RC10M contract")
    countries.check_review(record)
    image = _image(row)
    slots = []
    for j, h in enumerate(row["hits"]):
        box = h["box"]
        x, y, r, b = box
        qc = h["qc3_check"]
        if (not 0 <= x < r <= row["width"] or not 0 <= y < b <= row["height"]
                or h["source"] != loop.VERSION or h.get("country") not in (country, "")
                or h["cut"] != cut or not cut <= h["score"] <= 1
                or h.get("fine_model") != info["model"] or box != h["review_box"]
                or h.get("detector_box", box) != box or h["label"] not in info["classes"]):
            raise ValueError("source box, model or score mismatch")
        shape = _geometry(image, box)
        index = h.get("source_index", j)
        reason = ""
        if h.get("face_group", "front") != "front" or h.get("simulation_only"):
            reason = "not_front"
        elif selected is not None and (number, index) not in selected:
            reason = "not_best"
        elif (qc.get("unavailable") is not False or qc.get("matched") is not True
              or not .75 <= qc["confidence"] <= 1 or not .5 <= qc["iou"] <= 1):
            reason = "qc3_hold"
        elif min(r-x, b-y) < min_px or shape not in loop.SHAPES:
            reason = "geometry"
        det = dict(bbox=box, conf=h["score"], w=r-x, h=b-y, shape=shape, usable=not reason,
                   hold=reason, fine_code=h["label"], fine_conf=h["fine_conf"], qc3_check=qc,
                   source_index=index, **{"class": h["label"]})
        record["dets"].append(det)
        if not reason:
            slots.append(dict(path=str(path), sha256=row["sha256"], box=box, shape=shape,
                              clip=path.parent.name, width=row["width"], height=row["height"],
                              area=(r-x)*(b-y), det=h["score"], sharp=h.get("sharpness"),
                              source_job=info["source_job"], country=country, stem=stem,
                              hit_index=index, fine_code=h["label"], fine_model=info["model"],
                              qc3_check=qc, training_eligible=False))
    record["usable"] = len(slots)
    return record, slots


def build_candidates(job_dir, country, tracks=None, min_px=24):
    """Create an in-memory plan. Other can be a replacement slot, never a target class."""
    folder = _local(job_dir)
    if not re.fullmatch("[0-9a-f]{32}", folder.name) or not 16 <= min_px <= 512:
        raise ValueError("invalid job or minimum side")
    stamp = _stamp(folder)
    state = _read(folder / "status.json")
    cfg = state["config"]
    route = cfg["tsr_route"]
    if (state["id"] != folder.name or state["state"] not in ("review", "ready", "delivered")
            or cfg.get("mode") != "object" or cfg.get("validation_only") or cfg.get("paint_trial")
            or _read(folder / "config.json").get("tsr_route") != route
            or route["policy"] not in POLICIES or route["sha256"] != loop.WEIGHT
            or route["fusion_sha256"] != loop.POLICY or route["qc3_sha256"] != QC_SHA
            or route["qc3_cut"] != .75 or route["qc3_iou"] != .5):
        raise ValueError("not a completed RC10M + QC3 job")
    country = countries.normalize(country)
    rules = countries.rules()
    rows = _read(folder / "rows.json")
    indices = {r["sha256"]: i for i, r in enumerate(rows)}
    if len(indices) != len(rows) or not all(re.fullmatch("[a-f0-9]{64}", k) for k in indices):
        raise ValueError("duplicate or invalid frame digest")
    approved = set(_read(folder / "approved.json"))
    excluded = set(_read(folder / "excluded.json")) if "excluded.json" in stamp else set()
    selected = _selection(rows, tracks)
    _attach(folder, state, rows)
    fine = state.get("fine35") or {}
    if (fine.get("version") not in FINE or not fine.get("completed") or fine.get("errors")
            or fine["boxes"] != fine["classified"] or "Other" not in fine["classes"]):
        raise ValueError("requires complete RC16 v2 overlay")
    info = dict(source_job=folder.name, model=fine["version"], classes=fine["classes"])
    key = [folder.name, route, country, min_px, info["model"],
           sorted(selected) if selected is not None else None]
    task = hashlib.sha256(_encode(key)).hexdigest()[:10]
    records, slots, audit = [], [], []
    counts = Counter(total_frames=len(indices), eligible_frames=0, eligible_boxes=0,
                     hidden_by_review=len(indices)-len(rows))
    for row in rows:
        sha = row["sha256"]
        i = indices[sha]
        reason = "excluded" if sha in excluded else "unapproved" if sha not in approved else ""
        counts["other_boxes"] += sum(h["label"] == "Other" for h in row["hits"])
        if not reason:
            try:
                record, useful = _record(row, i, task, country, cfg, min_px, selected, rules, info)
                counts.update(d["hold"] for d in record["dets"] if d["hold"])
                if useful:
                    records.append(record)
                    slots.extend(useful)
                    counts["eligible_frames"] += 1
                    counts["eligible_boxes"] += len(useful)
                else:
                    reason = "no_usable_box"
            except (ValueError, OSError) as exc:
                reason = str(exc)
        if reason:
            counts["held_frames"] += 1
            audit.append(dict(row_index=i, sha256=sha, reason=reason))
    if _stamp(folder) != stamp:
        raise RuntimeError("review changed during planning")
    return dict(task=task, country=country, source_job=folder.name, model=info["model"],
                summary=dict(counts), audit=audit, records=records,
                render_list=[dict(path=r["path"], stem=r["stem"]) for r in records],
                pool=dict(country=country, items=slots, count=len(slots), source_job=folder.name,
                          shape_counts=dict(Counter(x["shape"] for x in slots)),
                          review_only=True, training_eligible=False))


def _register(records):
    jobs = _local(loop.BASE / "jobs")
    for record in records:
        if not re.fullmatch("rc10m_[0-9a-f]{10}_[0-9]{6}", record["stem"]):
            raise ValueError("invalid stem")
        dest = jobs / (record["stem"]+".json")
        data = _encode(record)
        with tempfile.NamedTemporaryFile(dir=jobs) as temp:
            temp.write(data)
            temp.flush()
            try:
                os.link(temp.name, dest)
            except FileExistsError:
                if dest.is_symlink() or dest.read_bytes() != data:
                    raise ValueError("existing RC10M record conflict")


def export(job_dir, country, out, tracks=None, min_px=24, register=False):
    out = Path(out).absolute()
    parent = _local(out.parent)
    if os.path.lexists(out):
        raise FileExistsError(out)
    if register and Path(job_dir).absolute().parent != FRAME_ROOT:
        raise ValueError("register only approved platform tasks")
    job = _local(job_dir)
    before = _stamp(job)
    plan = build_candidates(job, country, tracks, min_px)
    temp = Path(tempfile.mkdtemp(dir=parent))
    try:
        (temp / "jobs").mkdir()
        for r in plan["records"]:
            (temp / "jobs" / (r["stem"]+".json")).write_bytes(_encode(r))
        (temp / "pool.json").write_bytes(_encode(plan["pool"]))
        (temp / "render-list.json").write_bytes(_encode(plan["render_list"]))
        (temp / "manifest.json").write_bytes(_encode(
            {k:v for k,v in plan.items() if k not in ("records","pool","render_list")}))
        if _stamp(job) != before:
            raise RuntimeError("review changed before export")
        if register:
            _register(plan["records"])
        temp.rename(out)
    finally:
        if temp.exists():
            shutil.rmtree(temp)
    return plan["summary"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-dir", required=True, type=Path)
    parser.add_argument("--country", required=True)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--tracks", type=Path)
    parser.add_argument("--min-px", type=int, default=24)
    parser.add_argument("--register", action="store_true")
    args = parser.parse_args()
    print(json.dumps(export(args.job_dir, args.country, args.out,
                            _read(args.tracks) if args.tracks else None,
                            args.min_px, args.register), ensure_ascii=False))
