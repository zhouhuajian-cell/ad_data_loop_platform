"""Package verified TSR JPEG/XML pairs locally. Never publish or modify a source."""
from collections import Counter
import hashlib
from io import BytesIO
import json
import math
import os
from pathlib import Path, PureWindowsPath
import re
import stat
import sys
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image

if __package__:
    from .tsr_country import COUNTRIES, country as resolve_country, digest, xml_attributes
    from .tsr_geometry import bounds
    from .tsr_mining import iou
else:
    from tsr_country import COUNTRIES, country as resolve_country, digest, xml_attributes
    from tsr_geometry import bounds
    from tsr_mining import iou

VERSION = "tsr-pack-1.0-rc2"


def _local(path):
    """Reject shares and links before creating anything, including scratch space."""
    path = Path(path)
    drive = PureWindowsPath(str(path)).drive
    if drive.startswith("\\\\") or (os.name != "nt" and drive) or ".." in path.parts:
        raise PermissionError("Local output directory required")
    path = path.absolute()
    drive = PureWindowsPath(str(path)).drive
    if os.name == "nt":
        import ctypes
        if not drive or ctypes.windll.kernel32.GetDriveTypeW(path.anchor) != 3:
            raise PermissionError("Fixed local disk required")
    elif sys.platform.startswith("linux"):
        if path.parts[:2] == ("/", "mnt"):
            raise PermissionError("Read-only network mount")
        matches = []
        for line in Path("/proc/self/mountinfo").read_text().splitlines():
            left, right = line.split(" - ", 1)
            name = re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), left.split()[4])
            mount = Path(name)
            if mount == path or mount in path.parents:
                matches.append((len(mount.parts), right.split()[0]))
        allowed = {"ext2", "ext3", "ext4", "xfs", "btrfs", "tmpfs", "overlay", "zfs"}
        if not matches or any(kind not in allowed for _, kind in matches):
            raise PermissionError("Cannot verify local filesystem")
    else:
        raise PermissionError("Unverified output filesystem")
    for parent in (*reversed(path.parents), path):
        try:
            info = parent.lstat()
        except FileNotFoundError:
            break
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            raise PermissionError("Output cannot traverse a link or a non-directory")
    return path


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _box(box, width, height):
    _check(len(box) == 4 and all(type(x) in (int, float) and math.isfinite(x) for x in box)
           and 0 <= box[0] < box[2] <= width and 0 <= box[1] < box[3] <= height,
           "Sign outside JPEG")


def _quality(value, minimum):
    return type(value) in (int, float) and minimum <= value <= 1


def _xml(xml, size, rec, attrs):
    _check(len(xml) <= 8 * 1024 * 1024 and b"<!DOCTYPE" not in xml.upper() and b"\x00" not in xml,
           "Unsupported XML")
    tree = ET.fromstring(xml)
    groups = tree.findall("./LabelInfo/TrafficSign")
    _check(tree.tag == "Image" and len(groups) == 1, "Expected one TrafficSign group")
    for key, dim in zip(("width", "height"), size):
        for tag, value in tree.attrib.items():
            if tag.lower() in (key, "image" + key):
                _check(int(value) == dim, "JPEG/XML dimensions differ")
        for value in (tree.findtext(key), tree.findtext("size/" + key)):
            if value is not None:
                _check(int(value) == dim, "JPEG/XML dimensions differ")
    objects = groups[0].findall("Object")
    _check(int(groups[0].get("Amount", len(objects))) == len(objects), "TrafficSign count mismatch")
    matches = 0
    for obj in objects:
        box = bounds(obj.attrib)
        _box(box, *size)
        if obj.get("isVirtualScene") != "true":
            continue
        matches += 1
        _check(box == list(rec["box"]) and obj.get("shape") == rec["shape"].upper()
               and obj.get("labelType", "POS") == "POS", "Virtual sign geometry mismatch")
        for alias in ("trafficReduceSubType", "TrafficReduceSubType", "trafficReduceSubtype",
                      "TrafficReduceSubtype", "trafficReduceType", "LimitTypeOverseasTrafficReduce",
                      "limitTypeOverseasTrafficReduce"):
            if alias in obj.attrib:
                _check(obj.get(alias) == attrs.get("TrafficReduceType"), "Conflicting XML subtype")
        for k in ("firstAttribute", "LimitType", "type", "LimitTypeOverseas", "TrafficReduceType", "fValue"):
            _check(obj.get(k) == attrs.get(k), "Virtual sign XML class mismatch")
    _check(matches == 1, "Expected exactly one verified virtual sign")


def _validate(item, release, cc):
    jpg, xml, rec = item["jpg"], item["xml"], item["record"]
    code, category = rec["code"], release.classes[rec["code"]]
    _check(rec["country"] == cc and rec["release"] == release.pin, "Country or release mismatch")
    _check(code != "Other" and type(rec["id"]) is int and category["id"] == rec["id"],
           "Invalid replacement class")
    route = release.data["routes"][cc]
    _check(code in route["labels"] and rec["shape"] in
           {"rect", "rectangle", "square", "circle", "triangle", "octagon", "hexagon", "diamond"},
           "Unrecognized class or shape")
    asset = route["assets"][code]
    _check(digest(release.asset(cc, code)) == rec["asset_sha256"] == asset["sha256"], "Material drift")
    _check(_quality(rec["geometry_iou"], .72) and _quality(rec["mask_iou"], .72), "Bad render fit")
    attrs = xml_attributes(category)
    if "speed" in asset or code == "max_speed":
        speed = asset["speed"]
        _check(type(speed) is int and 0 < speed <= 200, "Speed not approved")
        attrs["fValue"] = str(speed)
    _check(rec["xml"] == attrs, "Taxonomy mismatch")
    _check(isinstance(jpg, bytes) and isinstance(xml, bytes) and jpg.endswith(b"\xff\xd9"), "Expected JPEG/XML bytes")
    with Image.open(BytesIO(jpg)) as image:
        _check(image.format == "JPEG" and image.width * image.height <= 40_000_000, "Invalid JPEG")
        image.load()
        size = image.size
    _box(rec["box"], *size)
    source_hit, hit = rec["source"], rec["verification"]
    for h in (source_hit, hit):
        _box(h["box"], *size)
        _check(h["country"] == cc and h["tsr_release"] == release.pin
               and h.get("decision", "front") == "front" and not h.get("simulation_only")
               and h.get("needs_review") is False and not h.get("expanded")
               and h["fine_code"] in route["labels"] and h["fine_code"] != "Other"
               and _quality(h["fine_score"], .7), "Invalid or unverified sign")
    overlap = iou(hit["box"], rec["box"])
    _check(source_hit["fine_code"] != code and hit["fine_code"] == code
           and hit.get("fine_id", rec["id"]) == rec["id"] and overlap >= .5,
           "Replacement failed JPEG recheck")
    _xml(xml, size, rec, attrs)
    label_doc = ET.fromstring(xml)
    scope = label_doc.get("annotationScope", "unspecified")
    source, frame, source_sha = item["source"], item["source_frame"], item["source_sha"]
    _check(isinstance(source, str) and source.strip() and resolve_country(source, cc) == cc
           and type(frame) is int and frame >= 0 and re.fullmatch("[a-f0-9]{64}", source_sha),
           "Invalid source identity")
    hashes = dict(jpeg_sha256=_sha(jpg), xml_sha256=_sha(xml))
    _check(all(rec.get(k, h) == h for k, h in hashes.items()), "Changed bytes after verification")
    review = (release.evaluation or asset.get("approved") is not True or rec.get("review_only") is not False
              or any(k not in rec for k in hashes) or source_hit.get("validation_only") or hit.get("validation_only"))
    review |= scope != "full-frame" or label_doc.get("reviewOnly") == "true" or "clarity" not in rec
    return dict(source=source, source_sha=source_sha, source_frame=frame, code=code,
                annotation_scope=scope, clarity=rec.get("clarity"),
                class_id=category["id"], width=size[0], height=size[1], box=list(rec["box"]),
                source_code=source_hit["fine_code"], source_box=list(source_hit["box"]),
                renderer=rec["renderer"], asset_sha256=rec["asset_sha256"],
                geometry_iou=rec["geometry_iou"], mask_iou=rec["mask_iou"],
                jpeg_iou=overlap, fine_score=hit["fine_score"], review_only=bool(review), **hashes)


def build(root, records, release, country):
    """Fail closed on invalid records. Return a local archive reference and per-class counts."""
    root = _local(root)
    _check(country in COUNTRIES and re.fullmatch("[a-f0-9]{64}", release.pin), "Unknown release")
    release.check_scope(country)
    classes = release.classes
    _check(len(classes) == 35 and {c["id"] for c in classes.values()} == set(range(35))
           and classes["Other"]["id"] == 0, "Expected official 35-class taxonomy")
    root.mkdir(parents=True, exist_ok=True)
    images, slots, entries = {}, set(), []
    duplicates = 0
    review = bool(release.evaluation)
    with tempfile.TemporaryDirectory(dir=root) as staging:
        temp = Path(staging) / "batch.zip"
        with ZipFile(temp, "x") as package:
            for i, item in enumerate(records):
                try:
                    entry = _validate(item, release, country)
                except (KeyError, TypeError, ValueError, ET.ParseError, OSError) as exc:
                    raise ValueError(f"Invalid sample {i}: {exc}") from exc
                review |= entry["review_only"]
                identity = entry["jpeg_sha256"]
                slot = entry["source_sha"], entry["source_frame"], tuple(entry["source_box"]), entry["code"]
                if identity in images:
                    _check(images[identity] == entry["xml_sha256"], "Same JPEG with conflicting XML")
                    duplicates += 1
                    continue
                if slot in slots:
                    duplicates += 1
                    continue
                slots.add(slot)
                images[identity] = entry["xml_sha256"]
                stem = f"{country}/{entry['class_id']:02d}/{identity}"
                entry.update(jpg=stem+".jpg", xml=stem+".xml")
                for kind in ("jpg", "xml"):
                    package.writestr(entry[kind], item[kind])
                entries.append(entry)
            _check(entries, "No verified JPEG/XML pairs")
            counts = Counter(e["code"] for e in entries)
            coverage = {k: counts[k] for k in sorted(classes, key=lambda k: classes[k]["id"])}
            missing = [k for k, n in coverage.items() if not n and k != "Other"]
            review |= bool(missing)
            state = "REVIEW_ONLY" if review else "QC_COMPLETE"
            info = dict(version=VERSION, country=country, release=release.pin, state=state,
                        annotation_scopes=sorted({e["annotation_scope"] for e in entries}),
                        review_only=review, count=len(entries), duplicates=duplicates, coverage=coverage,
                        missing=missing, excluded=["Other"], class_count=len(counts))
            package.writestr("manifest.json", json.dumps(dict(info, samples=entries), ensure_ascii=False,
                                                         allow_nan=False, indent=2).encode())
        with ZipFile(temp) as archive:
            _check(archive.testzip() is None, "Archive CRC failed")
        checksum = digest(temp)
        target = root / f"{country}-{state}-{checksum[:20]}.zip"
        try:
            os.link(temp, target)
        except FileExistsError:
            _check(not target.is_symlink() and digest(target) == checksum, "Archive name collision")
    return dict(info, path=str(target), sha256=checksum)
