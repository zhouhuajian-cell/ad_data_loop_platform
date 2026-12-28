"""Offline import of one verified RO frame-screen snapshot."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

from dashboard.center_inventory import _read, _validate, load_inventory

TASK = "890de4a3a0d44535826c9caf53492da4"
MODEL = "rc10m-front-v1-4178ea42ca6b-acb72cb22996"
SOURCE = "/mnt/logs_new/018_LYNK01-001/overseas/Europe/RO/20260916/Vin_device_2M"
CAMERA = "cam_st_x2f_front"
TARGET = "交通标牌"
CUT = 0.89
PATH = re.compile(re.escape(SOURCE) + rf"/0916-[0-9]+/vin_device_2M/{CAMERA}/"
                  r"[A-Za-z0-9_-]+/(([0-9]{1,18})_([0-9]{13})(?:_[0-9]+)*\.jpg)")


def _local(path):
    for part in (path, *path.parents):
        if (str(part).startswith(("//", "\\\\")) or part.is_symlink()
                or getattr(part, "is_junction", lambda: False)()):
            raise ValueError("仅支持本地非链接路径")


def _load(folder, name, kind):
    path = folder / (name + ".json")
    _local(path)
    data = _read(path)
    if not isinstance(data, kind):
        raise ValueError(name)
    return data


def _matches(obj, **fields):
    return isinstance(obj, dict) and all(obj.get(k) == v for k, v in fields.items())


def _sim_index(sim):
    index = {}
    if not _matches(sim, model=MODEL, country="RO", task=TASK[:10], cut=CUT):
        return index
    results = sim.get("results")
    if not isinstance(results, list):
        return index
    records = [r for r in results if isinstance(r, dict)]
    counts = {k: Counter(r[k] for r in records if isinstance(r.get(k), str))
              for k in ("sha", "stem", "path")}
    for r in records:
        if all(isinstance(r.get(k), str) and counts[k][r[k]] == 1 for k in counts):
            index[r["sha"]] = r
    return index


def _bind(record, path, boxes):
    if not _matches(record, path=path, width=1920, height=1080, country="RO",
                    model=MODEL, task=TASK[:10]):
        return None
    if (record.get("cut", CUT) != CUT or not re.fullmatch(r"[a-zA-Z0-9_-]+", record["stem"])
            or not isinstance(record.get("dets"), list)):
        return None
    flags = {}
    for det in record["dets"]:
        if not isinstance(det, dict) or type(det.get("usable")) is not bool:
            return None
        key = _key(det.get("bbox"), det.get("conf"))
        if not key or key in flags:
            return None
        flags[key] = det["usable"]
    count = record.get("usable")
    if not (count is True or type(count) is int and count == sum(flags.values())):
        return None
    keys = [_key(b["box"], b["score"]) for b in boxes]
    if set(keys) != flags.keys() or not any(flags.values()):
        return None
    for box, key in zip(boxes, keys):
        box["usable"] = flags[key]
    return record["stem"]


def _key(box, score):
    if (type(score) in (float, int) and CUT <= score <= 1
            and isinstance(box, list) and len(box) == 4
            and all(type(x) in (float, int) for x in box)
            and 0 <= box[0] < box[2] <= 1920 and 0 <= box[1] < box[3] <= 1080):
        return (*box, score)


def _boxes(row):
    hits = row.get("hits")
    if not isinstance(hits, list) or not hits or type(row.get("score")) not in (float, int):
        raise ValueError("metadata")
    keys = set()
    for hit in hits:
        if not _matches(hit, label=TARGET, source=MODEL, tsr_class="traffic sign"):
            raise ValueError("hit")
        key = _key(hit.get("box"), hit.get("score"))
        if not key:
            raise ValueError("box")
        keys.add(key)
    if row["score"] != max(k[-1] for k in keys):
        raise ValueError("score")
    return [dict(box=list(k[:4]), score=float(k[-1]), usable=False) for k in sorted(keys)]


def _stage(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        try:
            f.write(data)
            f.flush()
        except BaseException:
            f.close()
            temp.unlink(missing_ok=True)
            raise
    return temp


def _publish(root, rows, evidence):
    root.mkdir(parents=True, exist_ok=True)
    inv, ev = root / "inventory.json", root / "ro-evidence.json"
    marker = root / "demo.marker"
    for path in (inv, ev, marker):
        _local(path)
    if marker.exists() or inv.exists() != ev.exists():
        raise ValueError("非独立 RO 库存")
    old = None
    if inv.exists():
        previous = _read(ev)
        existing = load_inventory(root)
        if (previous["summary"]["task_id"] != TASK
                or set(previous["items"]) != {r["id"] for r in existing}
                or any(r["task_id"] != TASK or r["source_id"] != "frame_screen"
                       or r["id"] != "ro_" + r["image_sha256"] for r in existing)):
            raise ValueError("库存来源冲突")
        old = ev.read_bytes()
    temps = []
    try:
        for path, obj in ((ev, evidence), (inv, _validate(rows))):
            data = json.dumps(obj, ensure_ascii=False, allow_nan=False, sort_keys=True).encode()
            temps.append(_stage(path, data))
        temps[0].replace(ev)
        try:
            temps[1].replace(inv)
        except BaseException:
            if old is None:
                ev.unlink()
            else:
                temps.append(_stage(ev, old))
                temps[-1].replace(ev)
            raise
    finally:
        for temp in temps:
            temp.unlink(missing_ok=True)


def build_snapshot(snapshot: Path, root: Path) -> dict:
    snapshot, root = snapshot.absolute(), root.absolute()
    _local(snapshot)
    _local(root)
    cfg = _load(snapshot, "config", dict)
    state = _load(snapshot, "status", dict)
    if (snapshot.name != TASK or state.get("id") != TASK
            or not _matches(cfg, country="RO", detector=MODEL, confidence=CUT, source_root=SOURCE)
            or not (cfg.get("target") == TARGET or
                    cfg.get("target") == "" and cfg.get("labels") == [TARGET])):
        raise ValueError("任务配置不匹配")
    if not isinstance(state.get("state"), str) or not state["state"].strip():
        raise ValueError("state")
    progress = {k: state.get(k) for k in ("scanned", "planned", "matched")}
    if any(type(v) is not int or v < 0 for v in progress.values()):
        raise ValueError("progress")
    verified = _load(snapshot, "verified", dict)
    errors = _load(snapshot, "errors", dict)
    excluded = set(_load(snapshot, "excluded", list))
    sim = snapshot / "sim.json"
    _local(sim)
    index = _sim_index(_read(sim)) if sim.exists() else {}
    thumbs = snapshot.parents[2] / "thumbs"
    _local(thumbs)
    reasons = Counter()
    items, rows = {}, []
    source_rows = _load(snapshot, "rows", list)
    paths = {}
    for row in source_rows:
        if isinstance(row, dict) and isinstance(row.get("path"), str):
            path = row["path"]
            if paths.setdefault(path, row.get("sha256")) != row.get("sha256"):
                paths[path] = None
    for row in source_rows:
        try:
            if not _matches(row, width=1920, height=1080, ext="jpg"):
                raise ValueError("metadata")
            sha, path = row.get("sha256"), row.get("path")
            if not isinstance(sha, str) or not re.fullmatch("[a-f0-9]{64}", sha):
                raise ValueError("sha")
            match = isinstance(path, str) and PATH.fullmatch(path)
            if not match or paths[path] != sha:
                raise ValueError("path")
            if sha in excluded or sha in errors or sha not in verified:
                raise ValueError("excluded" if sha in excluded else "unverified")
            boxes = _boxes(row)
            key = "ro_" + sha
            if key in items:
                raise ValueError("duplicate")
            thumb = thumbs / (sha + ".jpg")
            if thumb.is_symlink() or not thumb.is_file() or not thumb.stat().st_size:
                raise ValueError("thumbnail")
            if sha256(thumb.read_bytes()).hexdigest() != verified[sha]:
                raise ValueError("thumbnail")
        except ValueError as error:
            reasons[str(error)] += 1
            continue
        except OSError:
            reasons["thumbnail"] += 1
            continue
        name, frame, ms = match.groups()
        captured = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=int(ms))
        stem = _bind(index.get(sha), path, boxes)
        items[key] = dict(width=1920, height=1080, score=float(row["score"]), boxes=boxes,
                          sim_stem=stem, thumb_sha256=verified[sha], image_sha256=sha)
        binding = json.dumps([MODEL, CUT, items[key]], sort_keys=True).encode()
        rows.append(dict(id=key, name=name, source_id="frame_screen", asset_key=path,
                         path=path, camera=CAMERA, frame=int(frame), asset_sha256=sha,
                         captured_at=captured.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
                         image_sha256=sha, country="RO", origin="real", scene="前视",
                         target=TARGET, target_id=sha256(binding).hexdigest(), task_id=TASK,
                         decision="pending", review_id="pending", readable=True, eligible=True))
    summary = dict(progress, task_id=TASK, state=state["state"], model=MODEL, cut=CUT,
                   available=len(rows), excluded=sum(reasons.values()), reasons=dict(reasons),
                   sim_ready=sum(bool(i["sim_stem"]) for i in items.values()))
    _publish(root, rows, dict(summary=summary, items=items))
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", required=True, type=Path)
    parser.add_argument("--root", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(build_snapshot(args.snapshot, args.root), ensure_ascii=False))
