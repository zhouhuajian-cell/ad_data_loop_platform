"""Shared overseas detector inputs. Only labeled pairs, no per-country caps."""
from collections import Counter, defaultdict
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
import re
import xml.etree.ElementTree as ET

if __package__:
    from .tsr_geometry import bounds
    from .tsr_training_guard import grouped
else:
    from tsr_geometry import bounds
    from tsr_training_guard import grouped


def convert(path, width, height, classify):
    node = ET.parse(path).find(".//TrafficSign")
    if node is None:
        return [], "missing_node"
    objects = node.findall("Object")
    if not objects:
        return [], "unverified_empty"
    lines = []
    for obj in objects:
        a = obj.attrib
        if a.get("labelType", "POS").upper() != "POS":
            return [], "ambiguous_object"
        x, y, r, b = bounds(a, width, height)
        if min(r-x, b-y) < 8:
            continue
        lines.append(f"{classify(a)} {(x+r)/(2*width):.6f} {(y+b)/(2*height):.6f} "
                     f"{(r-x)/width:.6f} {(b-y)/height:.6f}")
    return lines, "usable" if lines else "small_only"


def pair(xml, classify):
    from PIL import Image
    jpg = xml.with_suffix(".jpg")
    if xml.name.lower() == "context.xml":
        return jpg, [], "metadata"
    if not jpg.is_file():
        return jpg, [], "missing_jpg"
    try:
        with Image.open(jpg) as im:
            lines, reason = convert(xml, im.width, im.height, classify)
    except (KeyError, ValueError, ET.ParseError):
        return jpg, [], "invalid"
    return jpg, lines, reason


def full_split(root, output, classify):
    groups = defaultdict(list)
    report = {}
    train, val = [], []
    quarantine = {}
    for batch in sorted(p for p in root.iterdir() if p.is_dir()):
        match = re.search(r"[_-]([A-Z]{2})(?:[_-]|$)", batch.name)
        if not match or "sim" in batch.name.lower() or "pre-label" in batch.name.lower():
            report[batch.name] = {"quarantined": True}
            continue
        country = match[1]
        stats = report[batch.name] = Counter()
        pairs = []
        with ThreadPoolExecutor(6) as pool:
            for jpg, lines, reason in pool.map(lambda xml: pair(xml, classify), sorted(batch.rglob("*.xml"))):
                stats[reason] += 1
                if not lines and reason != "metadata":
                    quarantine[str(jpg.relative_to(root))] = reason
                if lines:
                    pairs.append((country, (jpg, lines)))
        if pairs:
            groups[country].append(pairs)
    (output / "overseas_inputs.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    (output / "overseas_quarantine.json").write_text(json.dumps(quarantine, indent=2), encoding="utf8")
    if not groups or any(v.get("missing_jpg") or not (v.get("quarantined") or v.get("usable")) for v in report.values()):
        raise ValueError("Incomplete overseas inputs, inspect overseas_inputs.json")
    splits = {}
    for country, batches in sorted(groups.items()):
        if len(batches) == 1:
            if len({item[1][0].parent for item in batches[0]}) == 1:
                # One flat capture cannot serve as independent validation.
                selected, held = batches[0], []
            else:
                selected, held = grouped(batches[0], lambda item: item[1][0])
        else:
            selected = [item for batch in batches[:-1] for item in batch]
            held = batches[-1]
        splits[country] = dict(train=len(selected), validation=len(held), external_validation_required=not held)
        train.extend(selected)
        val.extend(held)
    (output / "overseas_splits.json").write_text(json.dumps(splits, indent=2), encoding="utf8")
    if not val:
        raise ValueError("No independent validation groups")
    return train, val

def verify_parent(weight, current=None):
    report = weight.parent / "eval_report.json"
    manifest = weight.parent / "sources.json"
    if not all(p.is_file() for p in (weight, report, manifest)):
        raise ValueError("Pass --stage-a from a completed overseas run with sources.json")
    meta = json.loads(report.read_text(encoding="utf8"))
    sha = hashlib.sha256(weight.read_bytes()).hexdigest()
    raw = manifest.read_bytes()
    if sha != meta["sha256"] or hashlib.sha256(raw).hexdigest() != meta.get("sources_sha256"):
        raise ValueError("Stage A weight or source manifest mismatch")
    if current:
        seen = {v for row in json.loads(raw) if row["split"] == "train"
                for v in (row["sha"], row["group"])}
        for row in json.loads(current.read_bytes()):
            if row["split"] == "validation" and seen.intersection((row["sha"], row["group"])):
                raise ValueError("Stage A training source found in Stage D validation")
    return sha

def regressions(before, after, required):
    """Diagnostic only. Passing this check never authorizes deployment."""
    issues = {}
    for cc in sorted(set(required) | set(before) | set(after)):
        missing = []
        for metric in ("precision", "recall"):
            old = before.get(cc, {}).get(metric)
            new = after.get(cc, {}).get(metric)
            if not all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in (old, new)):
                missing.append("missing_" + metric)
            elif new < old:
                missing.append(metric)
        if missing:
            issues[cc] = missing
    return issues
