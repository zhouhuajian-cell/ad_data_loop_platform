"""Persist the actual inputs and configuration used by a task."""
import hashlib
import glob
import json
import os
import re
import time


def hash_file(path):
    import source_frames
    digest = hashlib.sha256()
    if source_frames.is_reference(path):
        before=source_frames.stat(path)
        raw=source_frames.read_bytes(path)
        after=source_frames.stat(path)
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
            raise ValueError("源文件在计算摘要时发生变化：" + path)
        return {"path":path,"size":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
    with open(path, "rb") as f:
        before = os.fstat(f.fileno())
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            digest.update(chunk)
        after = os.fstat(f.fileno())
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError("源文件在计算摘要时发生变化：" + path)
    return {"path": path, "size": after.st_size, "sha256": digest.hexdigest()}


def verify_source_files(out):
    provenance_path = os.path.join(out, "provenance.json")
    if os.path.isfile(provenance_path):
        with open(provenance_path, encoding="utf-8") as f:
            provenance = json.load(f)
        pool_hash = provenance.get("source_pool_sha256")
        if pool_hash:
            pool_path = os.path.join(out, "source_pool.json")
            if not os.path.isfile(pool_path) or hash_file(pool_path)["sha256"] != pool_hash:
                raise ValueError("源清洗池快照已变更或缺失")
    path = os.path.join(out, "source_files.json")
    if not os.path.isfile(path):
        try:
            with open(os.path.join(out, "provenance.json"), encoding="utf-8") as f:
                provenance = json.load(f)
            if provenance.get("source_files_sha256"):
                raise ValueError("源图片摘要清单缺失")
        except FileNotFoundError:
            pass
        return
    with open(path, "rb") as f:
        raw = f.read()
    with open(os.path.join(out, "provenance.json"), encoding="utf-8") as f:
        provenance = json.load(f)
    if hashlib.sha256(raw).hexdigest() != provenance.get("source_files_sha256"):
        raise ValueError("源图片摘要清单已变化")
    expected = json.loads(raw)
    directory = expected.get("source_directory")
    if directory:
        current = set(glob.glob(os.path.join(directory, "*.jpg")) + glob.glob(os.path.join(directory, "*.png")))
        if current != {entry["path"] for entry in expected.get("files", [])}:
            raise ValueError("源片段图片列表已变化：" + directory)
    for entry in expected.get("files", []) + expected.get("companions", []):
        try:
            actual = hash_file(entry["path"])
        except OSError as exc:
            raise ValueError("源图片无法读取：" + entry["path"]) from exc
        if actual["size"] != entry["size"] or actual["sha256"] != entry["sha256"]:
            raise ValueError("源图片内容已变化：" + entry["path"])


def record_integrity_failure(out, error):
    path = os.path.join(out, "task.json")
    try:
        with open(path, encoding="utf-8") as f:
            task = json.load(f)
    except (OSError, ValueError):
        task = {}
    task.update(failure="源图片校验失败：" + str(error), state="failed", deferred=False)
    tmp = path + ".integrity.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(task, f, ensure_ascii=False)
    os.replace(tmp, path)


def reconstruct_provenance(out, job):
    """Collect existing evidence without claiming it is an original snapshot."""
    evidence = {}
    for name in ("task.json", "summary.json", "config.json", "dataset.json"):
        try:
            with open(os.path.join(out, name), encoding="utf-8") as f:
                value = json.load(f)
            if isinstance(value, dict):
                evidence[name] = value
        except (OSError, ValueError):
            pass
    if not evidence:
        return None
    task = evidence.get("task.json", {})
    summary = evidence.get("summary.json", {})
    config = evidence.get("config.json", {})
    source = task.get("source") or summary.get("source_root") or config.get("source") or config.get("images") or ""
    if not source:
        annotations = os.path.join(out, "annotations")
        try:
            for name in sorted(os.listdir(annotations)):
                if name.endswith(".json"):
                    with open(os.path.join(annotations, name), encoding="utf-8") as f:
                        annotation = json.load(f)
                    source = annotation.get("source_path") or ""
                    if source:
                        evidence["annotations/" + name] = {"source_path": source}
                        break
        except (OSError, ValueError, AttributeError):
            pass
    return {"schema": 1, "job": job, "module": task.get("module") or summary.get("module") or "",
            "source_path": source, "config": config or None,
            "versions": task.get("versions") or {}, "assets": task.get("asset_specs") or [], "reconstructed": True,
            "evidence_files": list(evidence), "source_content_verified": False}


def load_pool_snapshot(pool_id, module, country):
    if not re.fullmatch(r"CLEAN_[A-Za-z0-9_]+", str(pool_id or "")):
        raise ValueError("清洗池 ID 无效")
    try:
        from tools import mining_bridge
    except ImportError:
        import mining_bridge
    path = os.path.join(mining_bridge.POOLS_DIR, pool_id + ".json")
    try:
        with open(path, "rb") as f:
            raw = f.read()
        pool = json.loads(raw)
    except (OSError, ValueError) as exc:
        raise ValueError("清洗池不存在或无法读取") from exc
    if pool.get("review_only") or mining_bridge.is_back_pool(pool):
        raise ValueError("复核池不能直接参与仿真生产")
    if pool.get("state", "done") != "done" or str(pool.get("module") or "TSR").upper() != module.upper():
        raise ValueError("请选择已完成且模块匹配的清洗池")
    if str(pool.get("country") or "").upper() != country.upper():
        raise ValueError("清洗池国家与任务不一致")
    frames = pool.get("frames") or []
    if not isinstance(frames, list) or not frames or any(not isinstance(f, dict) or not isinstance(f.get("path"), str) or not os.path.isabs(f["path"]) for f in frames):
        raise ValueError("清洗池图片列表无效")
    return raw, pool


def write_provenance(out, job, module, source, config, versions, pool_id=None, pool_bytes=None, assets=None, source_paths=None, source_directory=None, companion_paths=None):
    config_data = json.dumps(config, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    data = {"schema": 1, "job": job, "module": module.upper(), "source_path": source,
            "config_sha256": hashlib.sha256(config_data).hexdigest(), "config": config,
            "versions": versions, "created": time.time()}
    if assets is not None:
        data["assets"] = assets
    if pool_bytes is not None:
        pool = json.loads(pool_bytes)
        paths = list(dict.fromkeys(frame["path"] for frame in pool["frames"]))
    else:
        paths = list(dict.fromkeys(source_paths or []))
    if paths:
        source_files = {"schema": 1, "algorithm": "sha256", "files": [hash_file(path) for path in paths]}
        if source_directory:
            source_files["source_directory"] = source_directory
        if companion_paths:
            source_files["companions"] = [hash_file(p) for p in sorted(set(companion_paths))]

        source_bytes = json.dumps(source_files, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
        with open(os.path.join(out, "source_files.json"), "wb") as f:
            f.write(source_bytes)
        data.update(source_files_sha256=hashlib.sha256(source_bytes).hexdigest(), source_file_count=len(paths))
    if pool_bytes is not None:
        with open(os.path.join(out, "source_pool.json"), "wb") as f:
            f.write(pool_bytes)
        data.update(source_pool_id=pool_id, source_pool_sha256=hashlib.sha256(pool_bytes).hexdigest())
    target = os.path.join(out, "provenance.json")
    with open(target + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    os.replace(target + ".tmp", target)
    return data
