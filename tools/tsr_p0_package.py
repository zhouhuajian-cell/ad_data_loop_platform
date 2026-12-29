"""Offline single-camera TSR delivery. See docs/tsr-p0-package.md."""
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import tempfile
import xml.etree.ElementTree as ET

import cv2
import numpy as np


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      separators=(",", ":")).encode("utf8")


def _load(data):
    value = json.loads(data)
    _check(isinstance(value, dict) and data == _json(value), "invalid canonical JSON")
    return value


def _digest(value):
    _check(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "invalid SHA256")
    return value


def _string(value, field):
    _check(isinstance(value, str) and value.strip() and value.isprintable(), "invalid " + field)
    return value


def _box(box, frame):
    _check(isinstance(box, list) and len(box) == 4 and all(type(v) is int for v in box)
           and 0 <= box[0] < box[2] <= frame["width"]
           and 0 <= box[1] < box[3] <= frame["height"], "invalid bbox")
    return tuple(box)


def _decode(data, frame, jpeg=False):
    if jpeg:
        _check(data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"), "expected JPEG")
    _check(data, "empty image")
    image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
    _check(image is not None and image.shape[:2] == (frame["height"], frame["width"]),
           "image decode or size mismatch")


def _policy(mode):
    _check(mode in ("preview", "prelabel", "formal"), "unsupported mode")
    formal = mode == "formal"
    return dict(mode=mode, training_eligible=formal, labels_complete=formal,
                label_status="source_matched" if formal else "synthetic_only",
                training_scope="single_camera" if formal else "none",
                sensor_fusion_eligible=False, multi_camera_eligible=False,
                training_blockers=[] if formal else ["synthetic_only"])


def _shape(value):
    name = _string(value, "shape").upper()
    return {"ROUND": "CIRCLE", "RECT": "RECTANGLE", "SQUARE": "RECTANGLE",
            "TRIANGLE_UP": "TRIANGLE", "TRIANGLE_DOWN": "TRIANGLE"}.get(name, name)


def _label(obj, frame, formal):
    _box(obj["bbox"], frame)
    cls = _string(obj["class"], "class")
    shape = _shape(obj["shape"])
    if formal:
        _check(cls.lower() not in ("unknown", "other", "unverified", "none")
               and shape in ("CIRCLE", "RECTANGLE", "TRIANGLE", "DIAMOND", "OCTAGON"),
               "unknown formal semantics")


def _merge(record, truth, mode):
    f = record["frame"]
    fid = _digest(f["frame_id"])
    _check(fid == f["sha256"] and bool(re.fullmatch(r"[A-Z]{2}", f["country"])), "source digest or country")
    for field in ("width", "height"):
        _check(type(f[field]) is int and f[field] > 0, field)
    _check(type(f["timestamp_ms"]) is int, "timestamp_ms")
    for field in ("camera", "source_job", "model", "cut"):
        _check(f.get(field) is not None and f[field] != "", "missing " + field)
    _string(f["camera"], "camera")
    _check(type(f["cut"]) in (int,float) and 0 <= f["cut"] <= 1, "invalid cut")
    _check(type(f["timestamp_ms"]) is int and f["timestamp_ms"]>=0, "invalid timestamp")
    for path in (f["path"], record["image"]):
        _check(isinstance(path, str) and (path.startswith("/") or PureWindowsPath(path).is_absolute()),
               "absolute paths required")
    _check(_digest(record["image_sha256"]) != fid, "unchanged source image")
    qc = record["quality"]
    _check(qc.get("status") == "passed" and qc.get("passed") is True
           and qc.get("rc10m") is True, "whole-frame QC failed")
    targets = {}
    _check(isinstance(f["targets"], list), "targets")
    for t in f["targets"]:
        tid = _digest(t["target_id"])
        _check(tid not in targets and type(t["usable"]) is bool, "duplicate or invalid target")
        _box(t["box"], f)
        _string(t["shape"], "shape")
        _check(type(t["score"]) in (int, float) and 0 <= t["score"] <= 1, "score")
        targets[tid] = t

    formal = mode == "formal"
    original = {}
    if formal:
        _check(isinstance(truth, dict) and truth.get("sha256") == fid
               and truth.get("trusted") is True and truth.get("complete") is True,
               "missing trusted complete truth for " + fid)
        _string(truth.get("source"), "truth source")
        _check(isinstance(truth.get("objects"), list) and truth["objects"], "empty truth")
        for old in truth["objects"]:
            _label(old, f, True)
            _check(old.get("semantic_verified", True) is True
                   and old.get("synthetic", False) is False, "invalid original truth")
            key = tuple(old["bbox"])
            _check(key not in original, "ambiguous truth bbox")
            original[key] = old
    else:
        _check(truth is None, "unexpected truth")

    objects = record["objects"]
    _check(isinstance(objects, list) and objects, "empty synthetic labels")
    labels = []
    used = set()
    for obj in objects:
        _label(obj, f, formal)
        _string(obj["material"], "material")
        tid = _digest(obj["target_id"])
        target = targets.pop(tid, None)
        key = _box(obj["source_bbox"], f)
        _check(target and target["usable"] and target["box"] == obj["source_bbox"]
               and key not in used, "missing, duplicate or mismatched source target")
        used.add(key)
        _check(type(obj.get("semantic_verified")) is bool, "semantic_verified")
        _check(_shape(obj["shape"]) == _shape(target["shape"]), "inconsistent target shape")
        if formal:
            _check(obj["semantic_verified"], "unverified replacement")
            _check(key in original, "no exact truth match")
            old = original.pop(key)
            _check(_shape(old["shape"]) == _shape(obj["shape"]), "truth shape mismatch")
        labels.append(dict(obj, synthetic=True))
    labels.extend(dict(old, synthetic=False) for old in original.values())
    _check(len({tuple(o["bbox"]) for o in labels}) == len(labels), "duplicate output bbox")
    return dict(record=record, truth=truth, objects=labels, **_policy(mode))


def _xml(annotation):
    f = annotation["record"]["frame"]
    root = ET.Element("Image", width=str(f["width"]), height=str(f["height"]),
                      filename=f["frame_id"] + ".jpg", camera=f["camera"],
                      labelStatus=annotation["label_status"],
                      trainingEligible=str(annotation["training_eligible"]).lower())
    group = ET.SubElement(ET.SubElement(root, "LabelInfo"), "TrafficSign")
    group.set("Amount", str(len(annotation["objects"])))
    for i, obj in enumerate(annotation["objects"], 1):
        cls = obj["class"]
        family = {"warning": "WARNING", "mandatory": "INDICATION",
                  "prohibition": "PROHIBIT"}.get(cls.split("_")[0], "OTHER")
        attrs = dict(ID=str(i), shape=_shape(obj["shape"]), semanticClass=cls,
                     firstAttribute=family, labelType="POS",
                     definition="verified" if annotation["training_eligible"] else "unverified",
                     isVirtualScene=str(obj["synthetic"]).lower())
        speed = re.fullmatch(r"(?:speed_limit_(?:zone_)?|max_speed_)(\d+)(?:_v\d+)?", cls)
        if speed:
            value = int(speed.group(1))
            _check(1 <= value <= 300, "speed outside range")
            attrs.update(firstAttribute="LIMIT", LimitType="SPEED", fValue=str(value))
        for field, value in zip(("00X", "00Y", "01X", "01Y"), obj["bbox"]):
            attrs["edgePts" + field] = str(value) + ".00"
        if not obj["synthetic"] and obj.get("xml_attributes"):
            # Preserve original precision and semantic attributes for untouched signs.
            original = obj["xml_attributes"]
            for axis, v in zip(("00X","00Y","01X","01Y"), obj["bbox"]):
                coord = float(original["edgePts"+axis])
                _check(0 <= (coord-v if axis.startswith("00") else v-coord) < 1,
                       "original XML geometry drift")
            _check(int(float(original["fValue"]))==int(attrs["fValue"]), "speed mismatch")
            attrs.update(sorted(original.items()))
            attrs.update(ID=str(i), sourceID=original["ID"], isVirtualScene="false")
        elif speed:
            attrs["type"]="MAXSPEED"
        ET.SubElement(group, "Object", attrs)
    return root


def _summary(mode, rows):
    _check(rows, "empty package")
    countries = {r["country"] for r in rows}
    _check(len(countries) == 1, "country mismatch")
    cameras = {r["camera"] for r in rows}
    _check(mode != "formal" or len(cameras) == 1, "formal requires one camera")
    _check(len({r["frame_id"] for r in rows}) == len(rows), "duplicate frame")
    _check(len({r["image_sha256"] for r in rows}) == len(rows), "duplicate JPEG")
    return dict(schema=1, country=rows[0]["country"], frames=rows, frame_count=len(rows),
                object_count=sum(r["object_count"] for r in rows),
                qc_passed=len(rows), auto_qc_rate=1.0, **_policy(mode))


def _row(annotation, data, xml, image):
    f = annotation["record"]["frame"]
    digest = _sha(image)
    _check(digest == annotation["record"]["image_sha256"], "JPEG digest mismatch")
    _decode(image, f, True)
    return dict(frame_id=f["frame_id"], country=f["country"], camera=f["camera"], image_sha256=digest,
                json_sha256=_sha(data), xml_sha256=_sha(xml),
                object_count=len(annotation["objects"]))


def _verify(root, digest):
    raw = (root / "manifest.json").read_bytes()
    _check(_sha(raw) == digest, "manifest digest mismatch")
    manifest = _load(raw)
    mode = manifest["mode"]
    _policy(mode)
    rows = []
    names = {"manifest.json"}
    for row in manifest["frames"]:
        fid = _digest(row["frame_id"])
        names.update(fid + ext for ext in (".json", ".xml", ".jpg"))
        data = (root / (fid + ".json")).read_bytes()
        xml = (root / (fid + ".xml")).read_bytes()
        image = (root / (fid + ".jpg")).read_bytes()
        ann = _load(data)
        expected = _merge(ann["record"], ann["truth"], mode)
        _check(_json(expected) == data, "merged JSON mismatch")
        _check(b"<!" not in xml, "invalid XML declaration")
        parsed = ET.fromstring(xml)
        _check(ET.tostring(parsed) == ET.tostring(_xml(expected)), "XML label mismatch")
        rows.append(_row(expected, data, xml, image))
    _check(_json(_summary(mode, rows)) == raw, "manifest entries mismatch")
    _check({p.name for p in root.iterdir()} == names, "unexpected package contents")
    return manifest


def readback(path):
    root = Path(path)
    _check(not root.is_symlink() and root.is_dir() and
           all(p.is_file() and not p.is_symlink() for p in root.iterdir()), "unsafe package")
    return _verify(root, _digest(root.name))


def build_package(records, output_dir, mode="prelabel", truth=None):
    _policy(mode)
    parent = Path(output_dir)
    parent.mkdir(parents=True, exist_ok=True)
    rows = []
    with tempfile.TemporaryDirectory(dir=str(parent), prefix=".tsr-") as temp:
        root = Path(temp) / "package"
        root.mkdir()
        for record in records:
            record = _load(_json(record))
            f = record["frame"]
            fid = _digest(f["frame_id"])
            source = truth.get(fid) if mode == "formal" and isinstance(truth, dict) else None
            ann = _merge(record, source, mode)
            src = Path(f["path"]).read_bytes()
            _check(_sha(src) == fid, "source digest mismatch")
            _decode(src, f)
            image = Path(record["image"]).read_bytes()
            data = _json(ann)
            xml = ET.tostring(_xml(ann), encoding="utf-8", xml_declaration=True)
            rows.append(_row(ann, data, xml, image))
            for ext, content in ((".jpg", image), (".xml", xml), (".json", data)):
                with (root / (fid + ext)).open("xb") as fp:
                    fp.write(content)
        raw = _json(_summary(mode, rows))
        (root / "manifest.json").write_bytes(raw)
        digest = _sha(raw)
        _verify(root, digest)
        dest = parent / digest
        if os.path.lexists(dest):
            raise FileExistsError(dest)
        root.rename(dest)
        return dest
