"""Run the shared Clip evidence pipeline on production inputs without publishing Clip labels.

Only source references and evidence are persisted. The temporary evidence database
has its own queue and is never connected to the historical Clip database.
"""
import argparse
import perception_pipeline as core
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zlib

from perception_pipeline import RELEASE, OBJECT_MODEL, SIGN_MODEL, release_record

INTEGRATION_RELEASE = "1.5.0"


def source_release():
    from perception_pipeline import model_identity
    root = Path(__file__).resolve().parent
    names = ("production_perception.py", "perception_pipeline.py", "clip_evidence.py", "clip_review_worker.py",
             "clip_refresh.py", "clip_production_rules.py", "clip_context_fusion.py", "clip_dimension_completion.py",
             "clip_weak_evidence.py", "clip_sensor_manifest.py", "clip_lidar_events.py", "clip_visual_corrections.py",
             "clip_static_obstacle_worker.py", "clip_sign_panels.py")
    import perception_visual
    if perception_visual.enabled():
        names += ("perception_visual.py","perception_features.py")
    import importlib.util
    files = {}
    for name in names:
        path = root / name
        if not path.is_file():
            path = Path(importlib.util.find_spec(path.stem).origin)
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    result = release_record("production-source", OBJECT_MODEL, SIGN_MODEL, core.WORLD)
    from huggingface_hub.constants import HF_HUB_CACHE
    context_models = []
    for name in (core.CLIP, core.SIGLIP):
        cached = Path(HF_HUB_CACHE) / ("models--"+name.replace("/","--"))
        ref = cached / "refs" / "main"
        revisions = [ref.read_text().strip()] if ref.is_file() else sorted(p.name for p in (cached/"snapshots").glob("*") if p.is_dir())
        context_models.append(dict(name=name,revisions=revisions, files=[model_identity(str(file)) for revision in revisions
                                   for file in sorted((cached/"snapshots"/revision).glob("*")) if file.is_file()]))
    result.update(integration=INTEGRATION_RELEASE, code_sha256=files,
                  context_models=context_models,
                  road_model_files=[model_identity(str(p)) for p in sorted(Path(core.ROAD_MODEL).glob("*")) if p.is_file()])
    return result


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, value):
    path = Path(path)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        json.dump(value, f, ensure_ascii=False, separators=(",", ":"))
        name = f.name
    os.replace(name, path)


def source_record(paths, timestamps=None):
    paths = [os.path.realpath(str(path)) for path in paths]
    source = Path(paths[0]).parent
    video = paths[0].split("/.ad-ref-v1/", 1)[0] if "/.ad-ref-v1/" in paths[0] else str(source)
    record = dict(clip_id=source.name, video_id=video, frame_paths=paths,
                  start_timestamp=0, end_timestamp=0, native_sensor=False)
    stat = Path(video).stat()
    record["source_revision"] = f"{stat.st_size}:{stat.st_mtime_ns}"
    try:
        times = list(timestamps) if timestamps is not None else [float(Path(path).stem) for path in paths]
    except ValueError:
        return record
    if len(times) < 2 or any(b <= a or b-a > 2 for a, b in zip(times, times[1:])):
        return record
    if timestamps is None and not all(Path(path).parent == source for path in paths):
        return record
    record.update(frame_timestamps=times, start_timestamp=times[0], end_timestamp=times[-1])
    root = source.parent
    if source.name == "cam_st_x2f_front" and (root / "lidar_hs_pandar128_topmiddle").is_dir():
        record.update(sensor_root=str(root), native_sensor=True)
    return record


def load_indexed_evidence(lineages, paths):
    """Read the precise evidence revision already admitted by a pool or task."""
    if not lineages:
        return []
    import clip_flow as flow
    from clip_evidence import frame_version
    wanted = {os.path.realpath(path) for path in paths}
    records = []
    with flow.db() as db:
        for uid, revision in lineages.items():
            row = db.execute("SELECT * FROM evidence_records WHERE id=?", (uid,)).fetchone()
            if row is None or flow.evidence_revision(row) != revision:
                row = db.execute("SELECT * FROM evidence_versions WHERE id=? AND revision=?", (uid, revision)).fetchone()
            if row is None or not row["context"]:
                continue
            context = json.loads(zlib.decompress(row["context"]))
            origin = context.get("perception_release") or {"release":context.get("ru_focus_revision") or context.get("context_fusion_policy") or row["policy"]}
            reviewed = origin.get("release") == "ru-focus-reviewed-v1" and context.get("weak_review_policy") == "reviewed-weak-evidence-v2"
            if not reviewed and (origin.get("release") != RELEASE or origin.get("build") != core.release_id()):
                continue
            storage = json.loads(zlib.decompress(row["evidence"]))
            frames = [f for f in storage["detection"]["frames"] if os.path.realpath(f["path"]) in wanted]
            if not frames or any(not f.get("source_sha256") or frame_version(f["path"]) != f.get("source_version") for f in frames):
                continue
            records.append(dict(uid=uid, revision=revision, origin_release=origin, frames=frames, summary=storage["summary"],
                                context=context, confirmed=json.loads(row["confirmed"]), evidence_kind="indexed"))
    return records


def isolated_stage(stage, path):
    # Imported after CLIP_FLOW_DIR has been set in the child process.
    parent = Path(path).resolve().parent
    if not parent.name.startswith('production-evidence-') or os.environ.get('CLIP_FLOW_DIR') != str(parent / 'state'):
        raise ValueError("production perception requires an isolated temporary evidence database")
    import clip_flow as flow
    import clip_review_worker as worker
    if stage == "detect":
        flow.register_intake_records("production", read_json(path))
    column, pending = ("state", "queued") if stage == "detect" else ("context_state", "waiting")
    with flow.db() as db:
        rows = list(db.execute(f"SELECT c.id,c.tags,c.src_hash,c.n FROM clips c JOIN evidence_queue q USING(id) WHERE q.{column}=?", (pending,)))
        db.executemany(f"UPDATE evidence_queue SET {column}='running' WHERE id=?", [(row["id"],) for row in rows])
    (worker.detect if stage == "detect" else worker.context)(rows)
    with flow.db() as db:
        errors = list(db.execute(f"SELECT error FROM evidence_queue WHERE {column}!='done'"))
        if errors:
            raise RuntimeError(f"{stage} evidence failed: {errors[0][0]}")
        if stage == "context":
            result = []
            for row in db.execute("SELECT * FROM evidence_records"):
                actual = json.loads(zlib.decompress(row["evidence"]))
                context = json.loads(zlib.decompress(row["context"]))
                temporal = len(actual["detection"]["frames"]) >= 5
                if not temporal:
                    context.get("no_label", {}).pop("events", None)
                result.append(dict(uid=row["id"], revision=flow.evidence_revision(row), frames=actual["detection"]["frames"],
                                   summary=actual["summary"], context=context, temporal_assessed=temporal,
                                   confirmed=json.loads(row["confirmed"]), evidence_kind="standalone"))
            write_json(Path(path).with_name("result.json"), result)


def infer(records):
    if not records:
        return []
    with tempfile.TemporaryDirectory(prefix="production-evidence-") as work:
        path = Path(work) / "sources.json"
        write_json(path, records)
        env = dict(os.environ, CLIP_FLOW_DIR=str(Path(work) / "state"), HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1")
        for stage in ("detect", "context"):
            subprocess.run([sys.executable, __file__, stage, str(path)], check=True, env=env)
        return read_json(Path(work) / "result.json")


def task_evidence(out):
    out = Path(out)
    source_path = out / "source_files.json"
    if not source_path.is_file():
        return None
    source = read_json(source_path)
    paths = [x["path"] for x in source["files"]]
    if not paths:
        return None
    digest = hashlib.sha256(source_path.read_bytes()).hexdigest()
    target = out / "perception_evidence.json"
    models = source_release()
    if target.is_file():
        existing = read_json(target)
        provenance_path = out / "provenance.json"
        bound = read_json(provenance_path).get("perception_evidence_sha256") if provenance_path.is_file() else None
        if bound:
            verify_task_evidence(out)
            core.check_release(existing["perception_release"])
            return existing
        if existing.get("source_manifest_sha256") == digest and existing.get("perception_release") == models:
            bind_task_evidence(out, target)
            return existing
    lineages = {}
    task = out / "task.json"
    if task.is_file():
        lineage = read_json(task).get("clip_lineage") or {}
        if lineage.get("clip_uid"):
            lineages[lineage["clip_uid"]] = lineage["evidence_revision"]
    pool = out / "source_pool.json"
    if pool.is_file():
        for frame in read_json(pool).get("frames", []):
            if frame.get("clip_uid") and frame.get("evidence_revision"):
                lineages[frame["clip_uid"]] = frame["evidence_revision"]
    evidence = []
    if pool.is_file():
        pool_data = read_json(pool)
        link = pool_data.get("production_perception") or {}
        if link.get("file"):
            sidecar = Path(link["file"])
            if hashlib.sha256(sidecar.read_bytes()).hexdigest() != link.get("sha256"):
                raise ValueError("cleaning perception snapshot changed")
            previous = read_json(sidecar)
            if previous.get("perception_release") == models:
                evidence = previous["evidence"]
    if not evidence:
        evidence = load_indexed_evidence(lineages, paths)
    evidence = complete_evidence(paths, evidence, bool(source.get("source_directory") and not pool.is_file()))
    expected = {os.path.realpath(f["path"]):f["sha256"] for f in source["files"]}
    for record in evidence:
        for frame in record["frames"]:
            if "/.ad-ref-v1/" not in frame["path"] and expected[os.path.realpath(frame["path"])] != frame["source_sha256"]:
                raise ValueError("perception evidence image content differs from task source snapshot")
    result = dict(schema=1, perception_release=models, source_manifest_sha256=digest,
                  frame_count=len(paths), evidence=evidence)
    write_json(target, result)
    bind_task_evidence(out, target)
    return result


def bind_task_evidence(out, target):
    provenance_path = out / "provenance.json"
    if not provenance_path.is_file():
        return
    provenance = read_json(provenance_path)
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    previous = provenance.get("perception_evidence_sha256")
    if previous and previous != digest:
        raise ValueError("existing production perception snapshot differs")
    provenance["perception_evidence_sha256"] = digest
    provenance["perception_build"] = core.release_id()
    provenance["perception_release"] = RELEASE
    write_json(provenance_path, provenance)


def verify_task_evidence(out):
    out = Path(out)
    path = out / "perception_evidence.json"
    provenance = read_json(out / "provenance.json") if (out / "provenance.json").is_file() else {}
    digest = provenance.get("perception_evidence_sha256")
    if not digest:
        if provenance.get("perception_build"):
            raise ValueError("missing perception evidence binding")
        return None
    if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError("production perception evidence snapshot missing or changed")
    value = read_json(path)
    if value.get("source_manifest_sha256") != provenance.get("source_files_sha256"):
        raise ValueError("production perception evidence does not match source manifest")
    build = value["perception_release"].get("build")
    if build and hashlib.sha256((out/"source_files.json").read_bytes()).hexdigest()!=value["source_manifest_sha256"]:
        raise ValueError("source manifest changed after perception")
    if provenance.get("perception_build") != build:
        raise ValueError("perception build differs from provenance")
    return dict(sha256=digest, release=value["perception_release"], frame_count=value["frame_count"])


def complete_evidence(paths, evidence, temporal):
    from clip_evidence import frame_version
    wanted = {os.path.realpath(path) for path in paths}
    evidence = [dict(record, frames=[f for f in record["frames"] if os.path.realpath(f["path"]) in wanted
                                     and f.get("source_sha256") and frame_version(f["path"]) == f.get("source_version")]) for record in evidence]
    evidence = [record for record in evidence if record["frames"]]
    observed = {os.path.realpath(f["path"]) for record in evidence for f in record["frames"]}
    missing = [path for path in paths if os.path.realpath(path) not in observed]
    # For unindexed inputs only associate adjacent real camera timestamps;
    # the ordering of an arbitrary image collection is not temporal evidence.
    groups = []
    camera_frames = {}
    video_frames = {}
    for path in missing:
        if "/.ad-ref-v1/" in path:
            video, tail = path.rsplit("/.ad-ref-v1/",1)
            if not tail.startswith("image/"):
                _,index,_ = tail.split("/",2)
                video_frames.setdefault(video,[]).append((int(index),path))
                continue
        directory = Path(path).parent
        try:
            timestamp = float(Path(path).stem)
        except ValueError:
            timestamp = 0
        if timestamp > 1e9 and (temporal or directory.name.startswith("cam_")):
            camera_frames.setdefault(directory, []).append((timestamp, path))
        else:
            groups.append(source_record([path]))
    for sequence in camera_frames.values():
        window = []
        for timestamp, path in sorted(sequence):
            if window and (len(window) >= 50 or timestamp-window[-1][0] > 1 or timestamp <= window[-1][0]):
                groups.append(source_record([p for _,p in window]))
                window = []
            window.append((timestamp,path))
        if window:
            groups.append(source_record([p for _,p in window]))
    for video, entries in video_frames.items():
        import cv2
        import source_frames
        reader = source_frames.reader()
        if reader.is_vin(video):
            from vin_reader import index as vin_index
            native = vin_index(video, reader.version(video))
            times = [(native[i].ns-native[0].ns)/1e9 for i,_ in sorted(entries)]
        else:
            cap = reader.capture(video)
            try:
                fps = cap.get(cv2.CAP_PROP_FPS)
                if not cap.isOpened() or not 0 < fps < 1000:
                    raise ValueError("invalid video FPS")
                times = [i/fps for i,_ in sorted(entries)]
            finally:
                cap.release()
        window = []
        for timestamp, (_,path) in zip(times,sorted(entries)):
            if window and (len(window)>=50 or timestamp-window[-1][0]>1 or timestamp<=window[-1][0]):
                groups.append(source_record([p for _,p in window], [t for t,_ in window]))
                window = []
            window.append((timestamp,path))
        if window:
            groups.append(source_record([p for _,p in window], [t for t,_ in window]))
    evidence.extend(infer(groups))
    observed = {os.path.realpath(f["path"]) for record in evidence for f in record["frames"] if f.get("readable")}
    if observed != {os.path.realpath(path) for path in paths}:
        raise ValueError("production perception source coverage incomplete")
    from perception_engine import attach_bumps as attach
    for record in evidence:
        # Enrich legacy indexed frames only in the new production snapshot.
        record["frames"] = [dict(frame) for frame in record["frames"]]
        attach(record["frames"])
    return evidence


def cleaning_evidence(manifest):
    """Enrich only selected frames, after the fast production quality gate."""
    manifest = Path(manifest)
    pool = read_json(manifest)
    if pool.get("review_only") or pool.get("pool_type") == "tsr-back-review":
        raise ValueError("复核池不能直接参与生产感知")
    paths = [frame["path"] for frame in pool.get("frames", [])]
    if not paths:
        raise ValueError("cleaning pool has no selected frames")
    lineages = {frame["clip_uid"]: frame["evidence_revision"] for frame in pool["frames"]
                if frame.get("clip_uid") and frame.get("evidence_revision")}
    directory = manifest.parent / "perception"
    directory.mkdir(exist_ok=True)
    output = directory / (manifest.stem + ".json")
    evidence = complete_evidence(paths, load_indexed_evidence(lineages, paths), False)
    result = dict(schema=1, perception_release=source_release(),
                  frame_count=len(paths), evidence=evidence)
    write_json(output, result)
    references = {}
    for record in evidence:
        context = record.get("context") or {}
        for frame in record["frames"]:
            references[os.path.realpath(frame["path"])] = dict(revision=record["revision"], frame_index=frame["index"],
                speed_bumps=frame.get("speed_bumps"),
                confirmed=record["confirmed"], weak_tags=context.get("weak_tags", {}), no_label=context.get("no_label", {}),
                temporal_assessed=record.get("temporal_assessed", record["summary"].get("unique_frames", 0)>=5),
                origin_release=record.get("origin_release",context.get("perception_release")))
    keyframes={}
    for record in evidence:
        paths_by_index={f["index"]:os.path.realpath(f["path"]) for f in record["frames"]}
        for category,observations in record["summary"].get("keyframes",{}).items():
            for observation in observations:
                path=paths_by_index.get(observation["frame"])
                if path:
                    keyframes.setdefault(path,[]).append(dict(observation,category=category))
    for frame in pool["frames"]:
        frame["representative_targets"]=keyframes.get(os.path.realpath(frame["path"]),[])
        frame["source_perception"] = references[os.path.realpath(frame["path"])]
    pool["production_perception"] = dict(file=str(output), sha256=hashlib.sha256(output.read_bytes()).hexdigest(),
                                         frame_count=len(paths), release=RELEASE)
    pool["state"] = "done"
    pool["phase"] = "done"
    write_json(manifest, pool)


def prepare_task(out):
    """Run in a fresh process to release all detector VRAM before rendering."""
    try:
        subprocess.run([sys.executable, __file__, "task", str(out)], check=True)
    except subprocess.CalledProcessError as exc:
        raise ValueError("source perception failed; see task log") from exc


def frame_evidence_lookup(out):
    path = Path(out) / "perception_evidence.json"
    if not path.is_file():
        return {}
    result = {}
    for record in read_json(path)["evidence"]:
        context = record.get("context") or {}
        by_index = {}
        accepted = set(record["confirmed"].get("objects", []))
        for label, tracks in record["summary"].get("proof", {}).get("objects", {}).items():
            if label not in accepted or not isinstance(tracks,list):
                continue
            for track in tracks:
                if track.get("source") == "xml_annotation":
                    continue
                indices = track.get("frames", [])
                if len(set(indices)) < 3:
                    continue
                scores = track.get("scores") or [track.get("max_conf", 0)]*len(indices)
                for index, box, score in zip(indices, track.get("boxes", []), scores):
                    by_index.setdefault(index, []).append(dict(label=label, box=box, score=score,
                        track_support=len(set(indices)), source="fused_track"))
        marker = context.get("static_obstacle_observations") or record["summary"].get("static_obstacle_observations") or {}
        accepted_static = set(record["confirmed"].get("static_obstacles", []))
        for observation in marker.get("observations", []):
            if observation.get("label") not in accepted_static:
                continue
            boxes = observation.get("boxes", [])
            count = len({b["frame_index"] for b in boxes})
            if count < 3:
                continue
            for box in boxes:
                by_index.setdefault(box["frame_index"], []).append(dict(label=observation["label"],
                    box=box["box_norm"],score=box["score"],track_support=count,source="fused_static"))
        sign_by_index = {}
        for label, tracks in record["summary"].get("proof", {}).get("traffic_sign", {}).items():
            if label not in record["confirmed"].get("traffic_sign", []) or not isinstance(tracks,list):
                continue
            for track in tracks:
                frames = track.get("frames", [])
                if track.get("source") == "xml_annotation" or len(set(frames)) < 3:
                    continue
                scores = track.get("scores") or [track.get("max_conf", 0)]*len(frames)
                for index, box, score in zip(frames, track.get("boxes", []), scores):
                    sign_by_index.setdefault(index, []).append(dict(label=label,box=box,score=score,track_support=len(set(frames))))
        for frame in record["frames"]:
            result[os.path.realpath(frame["path"])] = dict(
                speed_bumps=frame.get("speed_bumps"),
                visual_evidence=frame.get("visual_evidence"),
                revision=record["revision"], frame_index=frame["index"],
                temporal_assessed=record.get("temporal_assessed", record["summary"].get("unique_frames", 0) >= 5),
                confirmed=record["confirmed"], weak_tags=context.get("weak_tags", {}),
                no_label=context.get("no_label", {}), sensor_state=(context.get("lidar_events") or {}).get("state") or (context.get("production_recovery") or {}).get("sensor_state", "not_available"),
                objects=[d for d in frame.get("objects", []) if not d.get("visual_rejection")] + by_index.get(frame["index"], []),
                signs=frame.get("signs", []), sign_tracks=sign_by_index.get(frame["index"], []))
    return result


def sign_candidates(detections, item, width, height, min_side=16):
    """Keep the TSR geometry gate, but exclude positively identified signal heads."""
    import math
    def valid(box, w, h):
        return (isinstance(box, (tuple,list)) and len(box)==4
                and all(isinstance(v,(int,float)) and math.isfinite(v) for v in box)
                and 0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h)
    detections = [d for d in detections if valid(list(d["bbox"]), width, height)]
    if not item:
        return detections
    from clip_evidence import overlap
    lights = [d["box"] for d in item["objects"] if d.get("label") in ("traffic light", "signal")
              and d.get("lamp") and d.get("score", 0) >= .65 and not d.get("blue_lane_panel")]
    result = [d for d in detections if not any(overlap([d["bbox"][0]/width, d["bbox"][1]/height,
                                                       d["bbox"][2]/width, d["bbox"][3]/height], light) >= .5
                                          for light in lights)]
    labels = {"限速":"speed_limit", "禁令标志":"prohibition", "警告标志":"warning", "指示标志":"mandatory", "指路标志":"guide"}
    from perception_pipeline import resolve_overlaps
    fused=resolve_overlaps(item.get("sign_tracks", []),overlap,exclusive=True)
    for sign in fused:
        if sign.get("ambiguous"):continue
        if sign.get("label") not in labels or sign.get("score",0)<.55:
            continue
        if not valid(sign.get("box"), 1, 1) or not math.isfinite(sign["score"]):
            continue
        x1,y1,x2,y2 = sign["box"]
        box = [x1*width,y1*height,x2*width,y2*height]
        w,h = box[2]-box[0],box[3]-box[1]
        if min(w,h)<min_side or any(overlap(box,d["bbox"])>=.35 for d in result):
            continue
        if any(overlap(sign["box"],light)>=.5 for light in lights):
            continue
        result.append(dict(bbox=box,w=w,h=h,**{"class":labels[sign["label"]]},conf=sign["score"],source="fused_temporal_track"))
    if item.get("visual_evidence"):
        from perception_engine import corroborate
        for candidate in result:
            box = [v/side for v,side in zip(candidate["bbox"],(width,height,width,height))]
            support = corroborate(item["visual_evidence"],box,"sign")
            if support:
                candidate["visual_support_score"] = support["score"]
    return result


def protected_regions(item, image_shape, K=None, D=None):
    """Conservative visual protection in the renderer's undistorted image space."""
    import cv2
    import numpy as np
    height, width = image_shape[:2]
    result = np.zeros((height, width), dtype=np.uint8)
    if not item:
        return result.astype(bool)
    labels = {"person", "car", "truck", "bus", "motorcycle", "bicycle", "train", "行人", "小车", "大车", "公交车", "两轮车", "火车", "施工机械",
              "锥桶", "水马", "路桩", "防撞桶", "隔离墩", "施工围挡", "警示柱", "护栏", "停车挡车器", "路障", "隔离设施"}
    for det in item["objects"]:
        supported = det.get("track_support",0)>=3 and det.get("score",0)>=.45
        if det.get("label") not in labels:
            continue
        box = np.asarray(det.get("box"), dtype=float)
        if box.shape != (4,) or not np.isfinite(box).all() or not np.isfinite(det.get("score",0)):
            continue
        x1, y1, x2, y2 = np.clip(box, 0, 1)
        if x2 <= x1 or y2 <= y1 or det.get("visual_rejection"):
            continue
        if item.get("visual_evidence") and det.get("score",0)>=.65 and not supported:
            from perception_engine import corroborate
            supported = bool(corroborate(item["visual_evidence"],box,det["label"]))
        if det.get("score",0)<.8 and not supported:
            continue
        corners = np.array([[x1*width, y1*height], [x2*width, y1*height], [x2*width, y2*height], [x1*width, y2*height]], dtype=np.float32)
        if K is not None and D is not None and len(D):
            # Sample curved edges as well as corners under radial distortion.
            edge = np.roll(corners, -1, axis=0) - corners
            corners = np.concatenate([corners + t*edge for t in (0., .25, .5, .75)])
            corners = cv2.undistortPoints(corners.reshape(-1, 1, 2), K, D, P=K).reshape(-1, 2)
        if np.isfinite(corners).all():
            cv2.fillConvexPoly(result, cv2.convexHull(np.rint(corners).astype(np.int32)), 1)
    return result.astype(bool)


def frame_reference(item):
    if not item:
        return None
    return {key:item[key] for key in ("revision", "frame_index", "confirmed", "weak_tags", "no_label", "sensor_state", "temporal_assessed")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("detect", "context", "task", "clean"))
    parser.add_argument("path")
    args = parser.parse_args()
    if args.stage == "task":
        if not task_evidence(args.path):
            raise ValueError("production source manifest missing or empty")
    elif args.stage == "clean":
        cleaning_evidence(args.path)
    else:
        isolated_stage(args.stage, args.path)
