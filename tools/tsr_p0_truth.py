"""Extract a bounded DE single-stream truth set from archived human TSR XML."""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

import cv2
import numpy as np


ROOT = Path("/mnt/done_data_new/05_tlts/TLTS_overseas/ocr_overseas_label_done")
INDEX = Path("/data/models/tsr_sign_global/runs/v3-ro-20261226")
CAMERA = "LYNK01_DE_2M_TLTS"
SIZE = (2912, 1184)
SOURCE = re.compile(
    r"([0-9]{8}_overseas_tsr_DE_[0-9]+)/DE/"
    r"[0-9]{8}(?:-[0-9]+)?_LYNK01_DE_2M(?:[ _]night)?_TLTS_[A-Za-z0-9_-]+/"
    r"([0-9]{10})\.([0-9]{3})\.xml")
EDGES = ("edgePts00X", "edgePts00Y", "edgePts01X", "edgePts01Y")


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _require(test, reason):
    if not test:
        raise ValueError(reason)


def _candidates(index):
    selected = json.loads((index / "sources.json").read_bytes())["selected"]
    rows = []
    with (index / "copies.jsonl").open(encoding="utf8") as stream:
        for line in stream:
            rel, xml_sha, fid = json.loads(line)
            match = SOURCE.fullmatch(rel)
            if not match or re.search(r"pre.?label|simulat|synthetic|_sim_", rel, re.I):
                continue
            entry = selected.get(fid, {})
            if (entry.get("country") != "DE" or entry.get("split") != "train"
                    or entry.get("path") != rel[:-4] + ".jpg"):
                continue
            rows.append((rel, xml_sha, fid, match[1], int(match[2] + match[3])))
    return sorted(rows, key=lambda row: ("_Max_Speed_" not in row[0], row[0]))


def _parse(data, fid):
    _require(b"<!" not in data, "xml_declaration")
    root = ET.fromstring(data)
    _require(root.tag == "Image" and len(root.findall("LabelInfo")) == 1
             and len(root.findall(".//TrafficSign")) == 1, "xml_layout")
    group = root.find("LabelInfo/TrafficSign")
    missed = root.findall("LabelInfo/MissedLabel")
    _require(len(missed) == 1 and missed[0].get("Amount") == "0"
             and not len(missed[0]), "missing_labels")
    _require(group is not None and len(group) >= 2
             and group.get("Amount") == str(len(group)), "count")
    width, height = SIZE
    for node in root.iter():
        for key, value in node.attrib.items():
            if key.lower() in ("width", "imagewidth", "height", "imageheight"):
                _require(value == str(width if "width" in key.lower() else height), "xml_size")
        if node.tag.lower() in ("width", "imagewidth", "height", "imageheight"):
            _require(node.text == str(width if "width" in node.tag.lower() else height), "xml_size")

    labels, targets = [], []
    ids, boxes = set(), set()
    required = dict(shape="CIRCLE", firstAttribute="LIMIT", LimitType="SPEED",
                    type="MAXSPEED", LimitTypeOverseas="no", isVirtualScene="false",
                    labelType="POS", definition="obvious", isCovered="Level0")
    for node in group:
        attrs = node.attrib
        _require(node.tag == "Object" and all(attrs.get(k) == v for k, v in required.items()),
                 "not_clear_speed_only")
        _require(attrs.get("limitTypeOverseasDistance", "0") == "0", "conditional_speed")
        oid = attrs.get("ID")
        _require(oid and oid not in ids, "object_id")
        ids.add(oid)
        value = attrs.get("fValue", "")
        _require(re.fullmatch(r"[1-9][0-9]{0,2}(?:\.0+)?", value), "speed")
        speed = int(float(value))
        _require(speed <= 300, "speed")
        _require({k for k in attrs if k.startswith("edgePts")} == set(EDGES), "geometry")
        coords = [float(attrs[k]) for k in EDGES]
        x, y, r, b = coords
        _require(0 <= x < r <= width and 0 <= y < b <= height, "bounds")
        box = [math.floor(x), math.floor(y), math.ceil(r), math.ceil(b)]
        _require(tuple(box) not in boxes, "duplicate_box")
        _require(all(box[2] <= l or box[3] <= t or box[0] >= right or box[1] >= bottom
                     for l, t, right, bottom in boxes), "overlapping_boxes")
        boxes.add(tuple(box))
        labels.append({"class": "speed_limit_%d" % speed, "shape": "circle",
                       "bbox": box, "semantic_verified": True, "xml_attributes": attrs})
        short, long = sorted((r - x, b - y))
        if (speed != 70 and short >= 36 and short >= .90 * long
                and box[0] > 0 and box[1] > 0 and box[2] < width and box[3] < height):
            tid = _sha((fid + ":" + oid).encode("utf8"))
            targets.append(dict(target_id=tid, box=box, score=1.0, shape="circle", usable=True))
    _require(targets, "no_replacement")
    return labels, targets


def _bytes(root, path, digest):
    resolved = path.resolve(strict=True)
    _require(resolved == path and root in resolved.parents, "source_path")
    data = resolved.read_bytes()
    _require(_sha(data) == digest, "digest")
    return data


def collect(root=ROOT, index=INDEX):
    root = Path(root).resolve(strict=True)
    frames, truth, timestamps = [], {}, set()
    counts = Counter()
    for rel, xml_sha, fid, batch, stamp in _candidates(Path(index)):
        if fid in truth or stamp in timestamps:
            continue
        xml = root / rel
        image = xml.with_suffix(".jpg")
        try:
            labels, targets = _parse(_bytes(root, xml, xml_sha), fid)
            data = _bytes(root, image, fid)
            _require(data.startswith(b"\xff\xd8\xff") and data.endswith(b"\xff\xd9"), "jpeg")
            pixels = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
            _require(pixels is not None and pixels.shape == (SIZE[1], SIZE[0], 3), "image_size")
        except (OSError, ValueError, ET.ParseError, cv2.error) as exc:
            counts[str(exc) if type(exc) is ValueError and str(exc).isidentifier()
                   else "invalid_source"] += 1
            continue
        timestamps.add(stamp)
        frames.append(dict(frame_id=fid, sha256=fid, country="DE", camera=CAMERA,
                           timestamp_ms=stamp, path=str(image), width=SIZE[0], height=SIZE[1],
                           source_job=batch, model="original_tsr_xml", cut=1.0, targets=targets))
        truth[fid] = dict(sha256=fid, trusted=True, complete=True, source=rel,
                          xml_sha256=xml_sha, objects=labels)
        if len(frames) == 40:
            break
    print("selected=%d/40 rejected=%s" % (len(frames), dict(counts)), file=sys.stderr)
    _require(frames, "no qualifying DE truth frames")
    return dict(frames=frames, truth=truth)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    result = collect()
    with args.out.open("x", encoding="utf8") as stream:
        json.dump(result, stream, ensure_ascii=False, allow_nan=False)


if __name__ == "__main__":
    main()
