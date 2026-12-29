"""Offline, evidence-bound RO prelabel handoff. No network or source edits."""
import argparse
from collections import Counter
import ctypes
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
from xml.etree import ElementTree
from zipfile import ZipFile, ZipInfo

from PIL import Image

FROZEN = {
    "package": "a6707b52b449add4f75fd2517dda60fbc265bc7d4f16a2ac0a5460d5a8d4d5cf",
    "evidence": "942363054b61267d7d34bec5debc7ac3412d4e87669ba572421bc1629125bbe4",
    "frames": "3198933b2f551c705490f49518ed3f7223746a139bf35fd6aacac751915da589",
}
LIMITS = dict(training_eligible=False, labels_complete=False, verified_truth=False,
              semantic_verified=False, road_semantics_verified=False,
              multi_camera_eligible=False, sensor_fusion_eligible=False,
              training_scope="none", label_scope="replacement_only", mode="prelabel")
STATUS = ("qualified", "pending", "rejected")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode("utf8")


def read_json(data):
    def unique(pairs):
        obj = dict(pairs)
        check(len(obj) == len(pairs), "duplicate JSON key")
        return obj

    obj = json.loads(data, object_pairs_hook=unique)
    encode(obj)  # Reject nonfinite numbers before they can affect decisions.
    return obj


def index(rows, label):
    items = {}
    for row in rows:
        key = row["frame_id"]
        check(re.fullmatch("[0-9a-f]{64}", key) and key not in items, label + " frame identity")
        items[key] = row
    return items


def local(path):
    resolved = Path(path).resolve()
    path = Path(os.path.abspath(path))
    check(resolved == path, "indirect path")
    if os.name == "nt":
        check(re.fullmatch(r"[A-Za-z]:", path.drive)
              and ctypes.windll.kernel32.GetDriveTypeW(path.anchor) == 3, "local disk required")
    return path


def jpeg(data, size, key):
    check(sha(data) == key, "JPEG digest")
    with Image.open(BytesIO(data)) as im:
        check(im.format == "JPEG" and im.size == size and im.getexif().get(274, 1) == 1,
              "JPEG format, orientation or dimensions")
        im.load()


def xyxy(box, size):
    w, h = size
    check(isinstance(box, list) and len(box) == 4 and all(type(n) in (int, float) for n in box)
          and 0 <= box[0] < box[2] <= w and 0 <= box[1] < box[3] <= h, "invalid xyxy")
    return box


def overlap(a, b):
    inter = 1
    for i in (0, 1):
        inter *= max(0, min(a[i+2], b[i+2]) - max(a[i], b[i]))
    areas = sum((box[2]-box[0])*(box[3]-box[1]) for box in (a, b))
    return inter / (areas - inter)


def check_xml(data, key, obj, size):
    root = ElementTree.fromstring(data)
    objects = root.findall(".//Object")
    check(root.get("filename") == key + ".jpg" and root.get("trainingEligible") == "false"
          and root.get("labelStatus") == "synthetic_only" and len(objects) == 1
          and (int(root.get("width")), int(root.get("height"))) == size, "XML identity")
    item = objects[0]
    check(item.get("semanticClass") == obj["class"] and item.get("isVirtualScene") == "true"
          and [float(item.get("edgePts" + field)) for field in ("00X", "00Y", "01X", "01Y")]
          == obj["bbox"], "XML target")


def bind(frame, label, evidence, meta):
    key = frame["frame_id"]
    record = label["record"]
    source = record["frame"]
    target, = record["objects"]
    parent = evidence["source_parent"]
    alt = evidence["alternate"]
    context = record["context_check"]
    size = source["width"], source["height"]
    check(key == source["frame_id"] == source["sha256"] == evidence["source_sha256"]
          and all(meta[k] == source[k] == evidence[k]
                  for k in ("camera", "source_job", "timestamp_ms", "width", "height"))
          and meta["path_sha256"] == evidence["path_sha256"] == sha(source["path"].encode())
          and frame["country"] == source["country"] == evidence["country"] == "RO",
          "P2 source identity")
    check(frame["object_count"] == 1 and label["objects"] == [dict(target, synthetic=True)]
          and target == alt["synthetic"]
          and key != frame["image_sha256"] == record["image_sha256"] == alt["render_sha256"]
          and (evidence["render_sha256"] == alt["render_sha256"]) == alt["same_pixels"]
          and context["decision"] == ("retained" if alt["same_pixels"] else "reworked"),
          "wrong render revision")
    check(label["training_eligible"] is evidence["training_eligible"] is False
          and label["labels_complete"] is evidence["labels_complete"] is False
          and label["mode"] == "prelabel" and label["truth"] is None
          and target["semantic_verified"] is context["road_semantics_verified"] is False
          and evidence["scene"]["review_group"] == "selected", "prelabel scope")
    tid = target["target_id"]
    matches = [t for t in source["targets"] if t["target_id"] == tid]
    check(re.fullmatch("[0-9a-f]{64}", tid) and tid == parent["target_id"]
          and len(matches) == 1 and matches[0]["usable"] is parent["usable"] is True
          and matches[0]["box"] == parent["box"] == xyxy(target["source_bbox"], size)
          and overlap(target["source_bbox"], xyxy(target["bbox"], size)) > 0,
          "wrong replacement parent")
    return target, size


def qc(record, target):
    q = record["quality"]
    old = target["rc10m_check"]
    symbol = record["symbol_check"]
    visual = target["visual_check"]
    square = target.get("square_qc", {})
    return (q["status"] == "passed" and q["passed"] is q["rc10m"] is old["matched"] is True
            and old["iou"] >= q["min_iou"] >= .5 and old["confidence"] >= old["cut"] == q["cut"]
            and visual["accepted"] is True and visual["reasons"] == []
            and record["input_screen"]["reasons"] == []
            and target["shape"] == target["scene_shape"]
            and (target["shape"] != "square" or
                 (square.get("decision") == "original_pass" and square.get("defects") == []))
            and symbol["target_id"] == target["target_id"]
            and symbol["expected"] == symbol["prediction"]["label"] == target["class"])


def probability(value):
    return type(value) in (int, float) and 0 <= value <= 1


def replay(detection, target, size):
    check(isinstance(detection["model"], str) and detection["model"].strip(), "model missing")
    result = {}
    for side, key in (("source", "source_bbox"), ("render", "bbox")):
        matched, box, score, iou = (detection[side + "_" + k]
                                    for k in ("matched", "box", "score", "iou"))
        check(type(matched) is bool, "matched must be boolean")
        if box is None:
            check(not matched and iou in (None, 0) and score in (None, 0), "missing box")
            result[side] = None
        else:
            actual = overlap(xyxy(box, size), target[key])
            check(probability(iou) and probability(score) and abs(actual-iou) <= .002,
                  "inconsistent " + side + " IoU")
            result[side] = actual
    return result


def semantic(row, target):
    decision = row["decision"]
    check(decision in ("consistent", "changed_value", "uncertain", "conflict")
          and isinstance(row["reason"], str) and row["reason"].strip(), "decision or reason")
    a, b = row["original"], row["rendered"]
    for item in (a, b):
        check(item["kind"] in ("speed_limit", "crosswalk", "unknown")
              and (item["value"] is None or type(item["value"]) is int)
              and probability(item["confidence"]) and "unit" in item, "semantic format")
    if decision in ("uncertain", "conflict"):
        return decision
    match = re.fullmatch(r"speed_limit_([0-9]+)", target["class"])
    if match:
        if (a["kind"] != "speed_limit" or b["kind"] != "speed_limit"
                or a["value"] is None or b["value"] != int(match[1])
                or a["unit"] != b["unit"]):
            return "conflict"
        if a["value"] != b["value"]:
            return "changed_value"
    elif not (target["class"] in ("ro_road_sign_g01", "ro_road_sign_g02")
              and a["kind"] == b["kind"] == "crosswalk" and a["value"] is b["value"] is None):
        return "conflict"
    return decision


def classify(detection, sem, record, target, size):
    ious = replay(detection, target, size)
    decision = semantic(sem, target)
    ok = qc(record, target)
    reasons = []
    if not ok:
        reasons.append("package_qc_failed")
    for side, value in ious.items():
        if not detection[side + "_matched"] or value is None or value < .5:
            reasons.append(side + "_unmatched")
    if decision == "conflict":
        reasons.append("conflict")
    status = "rejected" if reasons else ("qualified" if decision == "consistent" else "pending")
    if decision in ("changed_value", "uncertain"):
        reasons.append(decision)
    return dict(status=status, reasons=reasons, effective_decision=decision,
                recomputed_iou=ious, qc_passed=ok)


def check_replay(frames, det, sem):
    check(set(det) == set(sem) == set(frames), "missing or unexpected replay frame")


def check_identity(key, render, target, ev, d, s):
    check(d["source_sha256"] == s.get("source_sha256", key) == key
          and d["target_id"] == s.get("target_id", target["target_id"]) == target["target_id"]
          and d["render_sha256"] == s["render_sha256"] == render
          and s.get("p1_sha256", ev["render_sha256"]) == ev["render_sha256"]
          and s.get("page", ev["page"]) == ev["page"]
          and s.get("source_bbox", target["source_bbox"]) == target["source_bbox"],
          "replay identity")
    for row in (d, s):
        for k in ("training_eligible", "verified_truth", "labels_complete", "semantic_verified"):
            check(row.get(k, False) is False, "invalid eligibility claim")


def sources(base, detection, semantics):
    delivery = base / "platform/数据交付"
    folder = delivery / "RO-890de4a3-语义复核"
    p2 = delivery / "RO-890de4a3-P2-原标回流"
    paths = dict(package=folder / "RO-semantic-prelabel.zip",
                 evidence=base / "rc11-private/truth/final/evidence.jsonl",
                 frames=p2 / "frames.json", detection=detection, semantics=semantics)
    data = {k: local(v).read_bytes() for k, v in paths.items()}
    hashes = {k: sha(v) for k, v in data.items()}
    check(all(hashes[k] == v for k, v in FROZEN.items()), "frozen source changed")
    evidence = index(map(read_json, data["evidence"].splitlines()), "evidence")
    metadata = index(read_json(data["frames"]), "P2")
    det = index(read_json(data["detection"])["rows"], "detection")
    sem = index(read_json(data["semantics"])["rows"], "semantics")
    rows = []
    files = {}
    targets, renders = set(), set()
    with ZipFile(BytesIO(data["package"])) as z:
        receipt = read_json(z.read("receipt.json"))
        prefix = receipt["package"] + "/"
        manifest = read_json(z.read(prefix + "manifest.json"))
        frames = index(manifest["frames"], "package")
        check(len(frames) == manifest["frame_count"] == receipt["selected"] == 30
              and manifest["training_eligible"] is receipt["training_eligible"] is False
              and len(z.namelist()) == len(set(z.namelist())) == 92, "package coverage")
        check_replay(frames, det, sem)
        for key, frame in sorted(frames.items()):
            parts = {}
            for ext, tag in (("jpg", "image"), ("json", "json"), ("xml", "xml")):
                name = prefix + key + "." + ext
                parts[ext] = z.read(name)
                check(sha(parts[ext]) == frame[tag + "_sha256"]
                      and local(folder / name).read_bytes() == parts[ext], "archive/file mismatch")
            label = read_json(parts["json"])
            ev = evidence[key]
            target, size = bind(frame, label, ev, metadata[key])
            check_xml(parts["xml"], key, target, size)
            render = frame["image_sha256"]
            tid = target["target_id"]
            check(tid not in targets and render not in renders, "duplicate target or render")
            targets.add(tid)
            renders.add(render)
            original = local(p2 / "images" / (key + ".jpg")).read_bytes()
            jpeg(original, size, key)
            jpeg(parts["jpg"], size, render)
            d, s = det[key], sem[key]
            check_identity(key, render, target, ev, d, s)
            record = label["record"]
            verdict = classify(d, s, record, target, size)
            stem = verdict["status"] + "/" + key
            annotation = dict(frame_id=key, source_sha256=key, target_id=tid,
                              render_sha256=render, width=size[0], height=size[1],
                              bbox_format="xyxy_pixels", objects=[dict(target, synthetic=True)],
                              label_status="synthetic_only", training_blockers=label["training_blockers"],
                              **LIMITS, **verdict)
            files[stem + "/source.jpg"] = original
            files[stem + "/render.jpg"] = parts["jpg"]
            files[stem + "/annotation.json"] = encode(annotation)
            rows.append(dict(frame_id=key, source_sha256=key, render_sha256=render,
                             target_id=tid, source_bbox=target["source_bbox"], bbox=target["bbox"],
                             material=target["material"], material_sha256=target["material_sha256"],
                             revision=record["context_check"]["decision"], p2_page=ev["page"],
                             unmodified_candidates=len(ev["neighbors"]), directory=stem,
                             detection=d, semantics=s, **LIMITS, **verdict))
    return rows, files, hashes


def compile_files(rows, files, hashes):
    counts = Counter(r["status"] for r in rows)
    check(sum(counts[k] for k in STATUS) == len(rows) == len(index(rows, "output")), "partition")
    exclusions = [r for r in rows if r["status"] != "qualified"]
    files["details.jsonl"] = b"".join(map(encode, rows))
    files["exclusions.jsonl"] = b"".join(map(encode, exclusions))
    summary = dict(schema="rc12-ro-prelabel-v1", frame_count=len(rows), training_count=0,
                   status_counts={k: counts[k] for k in STATUS}, inputs=hashes,
                   scope="Single replacement only. No full-frame negatives, road approval or training.",
                   qualified="Consistent prelabel only", pending="Uncertain or changed value, research only",
                   rejected="Conflict, missed target or failed QC, audit only", **LIMITS)
    files["manifest.json"] = encode(dict(summary, files={k: sha(v) for k, v in files.items()}))
    return summary


def archive(files):
    stream = BytesIO()
    with ZipFile(stream, "w") as z:
        for name, data in sorted(files.items()):
            z.writestr(ZipInfo(name), data)
    return stream.getvalue()


def readback(payload, files):
    with ZipFile(BytesIO(payload)) as z:
        check(len(z.namelist()) == len(files) and set(z.namelist()) == set(files), "ZIP members")
        manifest = read_json(z.read("manifest.json"))
        check(set(manifest["files"]) == set(files) - {"manifest.json"}, "manifest members")
        for name, expected in files.items():
            actual = z.read(name)
            check(actual == expected, "ZIP content mismatch")
            if name != "manifest.json":
                check(sha(actual) == manifest["files"][name], "manifest digest")
    return dict(zip_sha256=sha(payload), manifest_sha256=sha(files["manifest.json"]),
                entries=len(files), verified=True)


def deliver(base, detection, semantics, output, verify=False):
    base, output = local(base), local(output)
    root = local(base / "rc11-private/rc12")
    check(os.name == "nt" and base == Path.home() / "ADLoop", "local Windows ADLoop required")
    check(root.is_dir() and root in output.parents and local(output.parent).is_dir(),
          "output must be a child of rc11-private/rc12")
    if not verify:
        check(not output.exists() and not output.is_symlink(), "output already exists")
    rows, files, hashes = sources(base, detection, semantics)
    summary = compile_files(rows, files, hashes)
    sidecars = ["manifest.json", "details.jsonl", "exclusions.jsonl"]
    if not verify:
        payload = archive(files)
        readback(payload, files)
        output.mkdir()
        for name in sidecars:
            with (output / name).open("xb") as stream:
                stream.write(files[name])
        with (output / "delivery.zip").open("xb") as stream:
            stream.write(payload)
    for name in sidecars:
        check(local(output / name).read_bytes() == files[name], "changed " + name)
    proof = readback(local(output / "delivery.zip").read_bytes(), files)
    receipt = encode(dict(**summary, **proof))
    if not verify:
        with (output / "receipt.json").open("xb") as stream:
            stream.write(receipt)
    check(local(output / "receipt.json").read_bytes() == receipt, "receipt mismatch")
    return read_json(receipt)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for field in ("base", "detection", "semantics", "output"):
        cli.add_argument(field, type=Path)
    cli.add_argument("--verify", action="store_true", help="read back against all original inputs")
    print(json.dumps(deliver(**vars(cli.parse_args())), sort_keys=True))
