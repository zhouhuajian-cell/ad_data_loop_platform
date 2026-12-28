"""Offline inventory for independent images. Never dereference candidate paths."""
import argparse
from dataclasses import fields
from hashlib import sha256
import json
from pathlib import Path, PureWindowsPath
import re

from dashboard.center_manifest import Candidate


_FIELDS = {f.name for f in fields(Candidate)}
_CONTEXT = ("source_id", "country", "origin", "scene", "camera", "captured_at", "target")


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"重复字段 {key}")
        result[key] = value
    return result


def _read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_object)


def _string(value, key):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(key)
    value.encode("utf-8")
    return value


def _validate(rows):
    if not isinstance(rows, list):
        raise ValueError("库存必须是数组")
    ids = set()
    for index, row in enumerate(rows, 1):
        try:
            if not isinstance(row, dict) or row.keys() != _FIELDS | {"id", "name", "eligible"}:
                raise ValueError("字段不完整或存在额外字段")
            Candidate(**{key: row[key] for key in _FIELDS})
            for key in (_FIELDS | {"id", "name"}) - {"frame", "readable"}:
                _string(row[key], key)
            if not re.fullmatch(r"[a-zA-Z0-9_-]+", row["id"]) or row["id"] in ids:
                raise ValueError("ID 非法或重复")
            ids.add(row["id"])
            if type(row["eligible"]) is not bool:
                raise ValueError("eligible")
            if row["origin"] not in ("real", "synthetic"):
                raise ValueError("origin")
            if row["decision"] not in ("pending", "approved", "withdrawn", "rejected"):
                raise ValueError("decision")
            if row["decision"] == "approved" and not (row["eligible"] and row["readable"]):
                raise ValueError("不可批准")
            for key in ("image_sha256", "asset_sha256"):
                if not re.fullmatch("[a-f0-9]{64}", row[key]):
                    raise ValueError(key)
        except ValueError as exc:
            raise ValueError(f"库存第 {index} 行错误 {exc}") from exc
    return rows


def load_inventory(root: Path) -> list[dict]:
    try:
        rows = _read(root / "inventory.json")
    except FileNotFoundError:
        return []
    return _validate(rows)


def _create(root, rows, *, demo=False):
    data = json.dumps(_validate(rows), ensure_ascii=False, indent=2)
    root.mkdir(parents=True, exist_ok=True)
    marker = root / "demo.marker"
    if marker.exists() or marker.is_symlink():
        raise FileExistsError(marker)
    with (root / "inventory.json").open("x", encoding="utf-8") as out:
        out.write(data)
    if demo:
        with marker.open("x", encoding="utf-8") as out:
            out.write("centers-demo-v1")


def _digest(value):
    return sha256(value.encode()).hexdigest()


def seed_demo(root: Path):
    rows = []
    for i, key in enumerate(("real-1", "real-2", "real-3", "real-copy", "sim-1",
                             "sim-2", "sim-blocked", "unreadable", "other-country")):
        digest = _digest("real-1" if key == "real-copy" else key)
        name = key + ".jpg"
        rows.append(dict(id=key, name=name, source_id="demo-" + key, asset_key=name,
                         path="demo/" + name, camera="front", frame=0,
                         captured_at=f"2026-01-01T00:00:0{i}Z", asset_sha256=digest,
                         image_sha256=digest, country="DE" if key == "other-country" else "RO",
                         origin="synthetic" if key.startswith("sim-") else "real",
                         scene="前视", target="交通标牌", target_id="sign", task_id="demo",
                         decision="pending", review_id="pending", readable=key != "unreadable",
                         eligible=key != "sim-blocked"))
    _create(root, rows, demo=True)


def _resolve(key, *sources):
    values = {_string(s[key], key) for s in sources if key in s}
    if len(values) != 1:
        raise ValueError(f"{key} 缺失或冲突")
    return values.pop()


def import_frame_screen(root: Path, snapshot: Path, **defaults):
    """Import a single copied task directory with a single target per image."""
    if str(snapshot).startswith(("//", "\\" * 2)):
        raise ValueError("仅支持本地快照")
    for path in (snapshot, snapshot / "config.json", snapshot / "rows.json"):
        if path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction()):
            raise ValueError("???????")
    config = _read(snapshot / "config.json")
    items = _read(snapshot / "rows.json")
    if not isinstance(config, dict) or not isinstance(items, list) or not items:
        raise ValueError("快照格式错误或无候选")
    rows = []
    assets = {}
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            raise ValueError(f"候选第 {index} 行格式错误")
        context = {k: _resolve(k, defaults, config, item) for k in _CONTEXT}
        task = _resolve("task_id", config, item, {"task_id": snapshot.resolve().name})
        path = _string(item.get("path"), "path")
        name = PureWindowsPath(path).name
        if PureWindowsPath(path).suffix.lower() not in {".jpg", ".jpeg", ".png", ".webp", ".bmp"} or "://" in path:
            raise ValueError("仅支持独立图片路径")
        digest = _string(item.get("sha256"), "sha256")
        for key in ("asset_sha256", "image_sha256"):
            _resolve(key, item, {key: digest})
        asset = _string(item.get("asset_key", path), "asset_key")
        if assets.setdefault((context["source_id"], asset), digest) != digest:
            raise ValueError("?????????")
        target_id = item.get("target_id", context["target"])
        identity = json.dumps([task, context["source_id"], asset, target_id], sort_keys=True)
        rows.append(dict(context, id="fs-" + _digest(identity), task_id=task, path=path,
                         name=name, asset_key=asset, target_id=target_id, frame=item.get("frame", 0),
                         asset_sha256=digest, image_sha256=digest, eligible=False,
                         readable=False, decision="pending", review_id="pending"))
    _create(root, rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo")
    demo.add_argument("--root", required=True, type=Path)
    offline = commands.add_parser("import-frame-screen")
    offline.add_argument("--root", required=True, type=Path)
    offline.add_argument("--snapshot", required=True, type=Path)
    for key in _CONTEXT:
        offline.add_argument("--" + key.replace("_", "-"))
    args = parser.parse_args()
    try:
        if args.command == "demo":
            seed_demo(args.root)
        else:
            defaults = {k: vars(args)[k] for k in _CONTEXT if vars(args)[k] is not None}
            import_frame_screen(args.root, args.snapshot, **defaults)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
