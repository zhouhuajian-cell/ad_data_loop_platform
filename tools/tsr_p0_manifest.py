"""Read-only TSR source adapters and immutable CLEAN snapshots (Python 3.8)."""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path


def _require(condition, field):
    if not condition:
        raise ValueError("Invalid or conflicting " + field)


def _encoded(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":")).encode("utf-8")


def _digest(data):
    return hashlib.sha256(_encoded(data)).hexdigest()


def _string(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def _prob(value):
    return type(value) in (int, float) and 0 <= value <= 1


def _binding(country, source_job, model, cut):
    _require(_string(country) and re.fullmatch("[A-Z]{2}", country), "country")
    _require(_string(source_job), "source_job")
    _require(_string(model), "model")
    _require(_prob(cut), "cut")
    return dict(country=country, source_job=source_job, model=model, cut=float(cut))


def _check(record, expected):
    _require(isinstance(record, dict), "record")
    for key, value in expected.items():
        if key in record:
            _require(record[key] == value and type(record[key]) is not bool, key)


def _verify(path, sha):
    _require(path.is_file(), "source file: %s" % path)
    digest = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
    except OSError as exc:
        raise ValueError("Cannot read source path: %s" % path) from exc
    _require(digest.hexdigest() == sha, "sha256: %s" % path)


def _frame(row, binding, key, verify=True, frozen=False):
    _check(row, binding)
    sha = row.get("sha256")
    _require(_string(sha) and re.fullmatch("[0-9a-f]{64}", sha), "sha256")
    _check(row, {"frame_id": sha})
    name = row.get("path")
    _require(_string(name) and os.path.isabs(name) and "\0" not in name, "path")
    path = Path(name)
    _require(".." not in path.parts and path.is_absolute(), "path")
    width, height = row.get("width"), row.get("height")
    _require(all(type(n) is int and n > 0 for n in (width, height)), "dimensions")

    cameras = [part for part in path.parts[:-1] if part.startswith("cam_")]
    _require(len(set(cameras)) <= 1, "camera path")
    camera = cameras[0] if cameras else row.get("camera")
    match = re.fullmatch(r"[0-9]+_([0-9]{13})_[0-9]+_[0-9]+", path.stem)
    timestamp = int(match[1]) if match else row.get("timestamp_ms")
    _require(_string(camera), "camera")
    _require(type(timestamp) is int and timestamp >= 0, "timestamp_ms")
    _check(row, dict(camera=camera, timestamp_ms=timestamp))
    if "timestamp_ms" in row:
        _require(type(row["timestamp_ms"]) is int, "timestamp_ms")
    if frozen:
        _require(set(binding).union(("camera", "timestamp_ms", "frame_id")) <= row.keys(),
                 "frozen frame metadata")

    records = row.get(key)
    _require(isinstance(records, list), key)
    targets = []
    seen = set()
    for hit in records:
        _check(hit, binding)
        box, score = hit.get("box"), hit.get("score")
        _require(isinstance(box, list) and len(box) == 4 and
                 all(type(n) is int for n in box), "box")
        x, y, r, b = box
        _require(0 <= x < r <= width and 0 <= y < b <= height, "box bounds")
        _require(tuple(box) not in seen, "duplicate box")
        seen.add(tuple(box))
        _require(_prob(score), "score")
        tid = _digest([sha, box])
        _check(hit, {"target_id": tid})
        if frozen:
            _require({"target_id", "shape", "usable"} <= hit.keys(), "target metadata")
        shape, usable = hit.get("shape", "unknown"), hit.get("usable", False)
        _require(_string(shape) and type(usable) is bool, "shape/usable")
        target = dict(target_id=tid, box=list(box), score=float(score),
                      shape=shape, usable=usable)
        if "source" in hit:
            _require(_string(hit["source"]), "source")
            target["source"] = hit["source"]
        targets.append(target)
    if verify:
        _verify(path, sha)
    return dict(binding, frame_id=sha, sha256=sha, path=name, width=width,
                height=height, camera=camera, timestamp_ms=timestamp, targets=targets)


def make_frame(row, country, source_job, model, cut, verify_files=True):
    """Verify a frame_screen source and derive IDs independent of hit order."""
    _require(type(verify_files) is bool, "verify_files")
    return _frame(row, _binding(country, source_job, model, cut), "hits", verify_files)


def _frames(rows, binding, key, verify=True, frozen=False):
    _require(isinstance(rows, list) and rows, "empty pool")
    paths, ids = set(), set()
    frames = []
    for row in rows:
        frame = _frame(row, binding, key, verify, frozen)
        path = os.path.normcase(os.path.normpath(frame["path"]))
        _require(path not in paths and frame["frame_id"] not in ids, "duplicate frame mapping")
        paths.add(path)
        ids.add(frame["frame_id"])
        frames.append(frame)
    return frames


def normalize_pool(pool, country, source_job, model, cut):
    """Arguments are trusted external bindings, never inferred from a pool ID."""
    binding = _binding(country, source_job, model, cut)
    _check(pool, dict(binding, module="TSR", state="done"))
    pid = pool.get("pool_id")
    _require(_string(pid) and re.fullmatch("(SK_OTHER_SIM_|CLEAN_)[A-Za-z0-9_]+", pid),
             "pool_id")
    legacy = pid.startswith("SK_OTHER_SIM_")
    if legacy:
        _require(pid == "SK_OTHER_SIM_" + source_job[:8], "source_job prefix")
    _require(("frames" if legacy else "items") not in pool, "ambiguous pool")
    rows = pool.get("items" if legacy else "frames")
    _require(isinstance(rows, list), "pool rows")
    _check(pool, dict(count=len(rows), frame_count=len(rows)))
    if pid.startswith("CLEAN_P0_"):
        _require(pid == _pool_id({k: v for k, v in pool.items() if k != "pool_id"}),
                 "snapshot digest")
    return _frames(rows, binding, "boxes" if legacy else "targets")


def _pool_id(payload):
    return "CLEAN_P0_" + _digest(payload)


def freeze_pool(frames, directory, verify_files=True):
    """Publish atomically without replacing existing files. Skip only prior SHA checks."""
    _require(type(verify_files) is bool, "verify_files")
    _require(isinstance(frames, list) and frames and isinstance(frames[0], dict), "empty pool")
    binding = _binding(*(frames[0].get(k) for k in ("country", "source_job", "model", "cut")))
    rows = _frames(frames, binding, "targets", verify_files, frozen=True)
    payload = dict(binding, module="TSR", state="done", frames=rows, frame_count=len(rows))
    payload["pool_id"] = _pool_id(payload)
    data = _encoded(payload)
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    dest = directory / (payload["pool_id"] + ".json")
    with tempfile.NamedTemporaryFile(dir=str(directory), delete=False) as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_bytes(data)
        try:
            os.link(str(tmp), str(dest))
        except FileExistsError:
            _require(not dest.is_symlink() and dest.read_bytes() == data, "snapshot collision")
    finally:
        tmp.unlink()
    return dest
