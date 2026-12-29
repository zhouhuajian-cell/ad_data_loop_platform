"""Build local positive sign indices from the frozen gt02 ledger and original XML."""
import hashlib
import io
import json
import math
import os
import re
import xml.etree.ElementTree as ET
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from pathlib import Path

from PIL import Image

SPLITS = ("train", "val")
RUNS = Path("/data/models/tsr_sign_global/runs")
RAW = RUNS / "v3-ro-20261226/raw"
LEDGER = RUNS / "tsr-recovery-rc8-20261227/gt02/ledger.jsonl"
OUTPUT = RUNS / "rc12_small_20261229/sign-data"
MAPPER_HASH = "8389947d7d1fb2790af50ce5a47899b7a5b4bc18c98298461c2899f4034ac852"


# Frozen from train_per_country_heads.py; checked against the release and repository.
def map_xml_object_to_class(attrib):
    """Map company XML TrafficSign/Object attributes to the official 35-class network labels
    (34 target classes + 'Other'), aligned 1:1 with 海外标识牌需求明细.
    """
    fa = (attrib.get("firstAttribute") or "").upper()
    if fa == "OTHER" or not fa:
        return "Other"
    lt = (attrib.get("LimitType") or "").upper()
    tp = (attrib.get("type") or "").upper()
    lto = (attrib.get("LimitTypeOverseas") or "").upper()
    tr = (
        attrib.get("TrafficReduceType")
        or attrib.get("trafficReduceType")
        or attrib.get("LimitTypeOverseasTrafficReduce")
        or attrib.get("limitTypeOverseasTrafficReduce")
        or attrib.get("secondAttribute")
        or attrib.get("subType")
        or ""
    ).upper()
    # Also scan all attribute values for TrafficReduce sub-types (ResidentialArea / PedestrianOrChild / NonMotorizedArea)
    all_vals = " ".join(str(v).upper() for v in attrib.values())

    if fa == "LIFTBAN":
        if "OVERTAK" in all_vals:
            return "Ban_Cancel_Overtaking"
        if "SPEED" in all_vals:
            return "non_speed"
        return "E_SIGN_ALL_RESTRICTIONS_END"

    if fa == "LIMIT":
        is_rel = tp == "RELEASE" or "RELEASE" in lto or "CANCEL" in lto
        if "ALLRESTRICTIONS" in lto or "ALL_RESTRICTIONS" in lto or "ALL" in lto:
            return "E_SIGN_ALL_RESTRICTIONS_END"
        if "TRAFFICREDUCE" in lto or "TRAFFICREDUCE" in all_vals:
            if "RESIDENTIAL" in all_vals:
                return "E_SIGN_RESIDENTIAL_ZONE_END" if is_rel else "E_SIGN_RESIDENTIAL_ZONE_START"
            if "PEDESTRIAN" in all_vals or "CHILD" in all_vals:
                return "E_SIGN_PEDESTRIAN_ZONE_END" if is_rel else "E_SIGN_PEDESTRIAN_ZONE_START"
            if "NONMOTOR" in all_vals or "BICYCLE" in all_vals:
                return "E_SIGN_BICYCLE_STREET_END" if is_rel else "E_SIGN_BICYCLE_STREET_START"
            return "E_SIGN_REGULATED_ZONE_END" if is_rel else "E_SIGN_REGULATED_ZONE_START"
        if "CITY" in lto:
            return "E_SIGN_CITY_LIMIT_CANCEL" if is_rel else "E_SIGN_CITY_LIMIT"
        if "MOTORWAY" in lto or "HIGHWAY" in lto:
            return "E_SIGN_GUIDE_HIGHWAY_END" if is_rel else "E_SIGN_GUIDE_HIGHWAY_START"
        if "EXPRESS" in lto:
            return "E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_END" if is_rel else "E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_START"
        if "ZONE" in lto or "ZONE" in lt:
            return "E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE_CANCEL" if is_rel else "E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE"
        if "SPEED" in lt:
            if tp == "MINSPEED":
                return "Other"
            return "non_speed" if is_rel else "max_speed"
        return "Other"

    if fa in ("BAN", "PROHIBITION"):
        s = f"{lt}_{tp}_{tr}"
        if "CANCEL_OVERTAK" in s or ("OVERTAK" in s and ("RELEASE" in s or "CANCEL" in s)):
            return "Ban_Cancel_Overtaking"
        if "OVERTAK" in s:
            return "Ban_Overtaking"
        if "NOENTRY" in s or "NO_ENTRY" in s:
            return "Ban_NoEntry"
        if "NOPASS" in s or "NO_PASS" in s:
            return "Ban_NoPass"
        if "STOP" in s:
            return "Ban_Stop"
        if "TURNLEFT" in s or "TURN_LEFT" in s:
            return "Ban_TurnLeft"
        if "TURNRIGHT" in s or "TURN_RIGHT" in s:
            return "Ban_TurnRight"
        if "GOSTRAIGHT" in s or "STRAIGHT" in s:
            return "Ban_Straight"
        if "BAN_TURN" in s or "UTURN" in s or lt == "BAN_TURN":
            return "Ban_Turn"
        return "Other"

    if fa == "WARNING":
        s = f"{lt}_{tp}_{tr}"
        if "CHILD" in s:
            return "Warning_Child"
        if "CONSTRUCT" in s or "WORK" in s:
            return "Warning_ConstructionSign"
        if "SIDEWALK" in s or "PED" in s or "CROSS" in s:
            return "Warning_SideWalk"
        if "WIND" in s or "DOUBLE" in s:
            return "WARNING_WINDINGROAD"
        if "TURNLEFT" in s or "LEFT" in s:
            return "WARNING_TURNLEFT"
        if "TURNRIGHT" in s or "RIGHT" in s:
            return "WARNING_TURNRIGHT"
        return "Other"

    return "Other"


def reading(attrs, code):
    if code not in {"max_speed", "non_speed", "E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE",
                    "E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE_CANCEL"}:
        return None
    if (attrs.get("firstAttribute") != "LIMIT" or attrs.get("LimitType") != "SPEED"
            or attrs.get("type") not in {"MAXSPEED", "RELEASE"}
            or attrs.get("definition") != "obvious" or attrs.get("isCovered") != "Level0"):
        return None
    value = attrs.get("fValue", "").strip()
    return int(float(value)) if re.fullmatch(r"[1-9][0-9]{0,2}(?:\.0+)?", value) else None


def sign_bounds(a):
    """Triangles encode three vertices. Other shapes retain the two-corner contract."""
    if a.get("shape", "").upper() != "TRIANGLE":
        return tuple(float(a[f"edgePts0{p}{axis}"]) for p in (0, 1) for axis in "XY")
    pts = [(float(a[f"edgePts0{p}X"]), float(a[f"edgePts0{p}Y"])) for p in range(3)]
    if not all(math.isfinite(v) for pt in pts for v in pt):
        raise ValueError("nonfinite triangle")
    (a0,b0),(a1,b1),(a2,b2) = pts
    if (a1-a0)*(b2-b0)==(a2-a0)*(b1-b0):
        raise ValueError("degenerate triangle")
    xs,ys=zip(*pts)
    return min(xs),min(ys),max(xs),max(ys)


def parse_objects(xml, size, codes):
    width, height = size
    rows, excluded, seen = [], Counter(), set()
    nodes = ET.fromstring(xml).findall(".//TrafficSign/Object")
    for node in nodes:
        a = node.attrib
        if a.get("labelType") != "POS":
            excluded["not_pos"] += 1
            continue
        if a.get("isVirtualScene") != "false":
            excluded["virtual_or_unspecified"] += 1
            continue
        try:
            box = sign_bounds(a)
        except (ValueError, KeyError):
            excluded["invalid_box"] += 1
            continue
        x, y, u, v = box
        if not (all(math.isfinite(t) for t in box) and 0 <= x < u <= width and 0 <= y < v <= height):
            excluded["invalid_box"] += 1
            continue
        code = map_xml_object_to_class(a)
        if code not in codes:
            raise ValueError(f"Unmapped label: {code}")
        number = reading(a, code)
        item = (box, code, number)
        if item in seen:
            excluded["duplicate"] += 1
            continue
        seen.add(item)
        rows.append(item)
    return rows, excluded


def select(lines):
    result, hashes, paths, groups = [], set(), set(), {}
    for line in lines:
        r = json.loads(line)
        split = r["status"]
        if split not in SPLITS:
            continue
        path = Path(r["path"])
        if (path.is_absolute() or ".." in path.parts or path.suffix.lower() != ".jpg"
                or not re.fullmatch("[A-Z]{2}", r["country"])
                or not all(re.fullmatch("[0-9a-f]{64}", r[k]) for k in ("sha", "xml_sha"))):
            raise ValueError("Malformed source record")
        if path in paths or r["sha"] in hashes:
            raise ValueError("Duplicate source image")
        if groups.setdefault(path.parent, split) != split:
            raise ValueError("Parent directory crosses splits")
        hashes.add(r["sha"])
        paths.add(path)
        result.append(r)
    if set(groups.values()) != set(SPLITS):
        raise ValueError("Empty split")
    return result


def checked(path, expected):
    if path.resolve(strict=True) != path or path.stat().st_dev != RAW.stat().st_dev:
        raise ValueError("Unexpected source filesystem or link")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Digest mismatch: {path.name}")
    return data


def inspect_frame(r, codes):
    path = RAW / r["path"]
    image = checked(path, r["sha"])
    with Image.open(io.BytesIO(image)) as im:
        size = im.size
        if im.format != "JPEG" or ("size" in r and list(size) != r["size"]):
            raise ValueError(f"Image metadata mismatch: {path.name}")
    xml = checked(path.with_suffix(".xml"), r["xml_sha"])
    objects, exclusions = parse_objects(xml, size, codes)
    common = dict(path=str(path), sha=r["sha"], country=r["country"],
                  group=str(Path(r["path"]).parent))
    return r["status"], [dict(common, box=b, code=c, number=n) for b, c, n in objects], exclusions


def generate():
    if (Path.cwd() != OUTPUT or OUTPUT.resolve() != OUTPUT
            or not all(os.statvfs(p).f_flag & os.ST_RDONLY for p in (RAW, LEDGER))
            or RAW.stat().st_dev != OUTPUT.stat().st_dev):
        raise ValueError("Run only in the isolated local output directory")
    os.sched_setaffinity(0, sorted(os.sched_getaffinity(0))[:2])
    manifest = json.loads(Path("rc12_36.json").read_bytes())
    codes = {r["code"] for r in manifest["classes"] if r["model_id"] is not None}
    if len(codes) != 35 or "Hard_recog" in codes:
        raise ValueError("Unexpected taxonomy")
    ledger = LEDGER.read_bytes()
    entries = select(ledger.splitlines())
    stats = {s: dict(images=0, usable_images=0, boxes=0, codes=Counter(), numbers=Counter(),
                     countries=Counter(), exclusions=Counter()) for s in SPLITS}
    group_sets = {s: set() for s in SPLITS}
    if any(Path(name).exists() for name in ("train.jsonl", "val.jsonl", "summary.json")):
        raise ValueError("Existing result")
    print("Selected", len(entries), flush=True)
    with open("train.partial", "x") as train, open("val.partial", "x") as val, \
            ThreadPoolExecutor(max_workers=2) as pool:
        streams = {"train": train, "val": val}
        iterator = iter(entries)
        count = 0
        while batch := list(islice(iterator, 256)):
            for split, rows, excluded in pool.map(lambda r: inspect_frame(r, codes), batch):
                counter = stats[split]
                counter["images"] += 1
                counter["exclusions"].update(excluded)
                counter["usable_images"] += bool(rows)
                for row in rows:
                    streams[split].write(json.dumps(row, separators=(",", ":")) + "\n")
                    counter["boxes"] += 1
                    counter["codes"][row["code"]] += 1
                    counter["countries"][row["country"]] += 1
                    group_sets[split].add(row["group"])
                    if row["number"] is not None:
                        counter["numbers"][row["number"]] += 1
            count += len(batch)
            if count % 4096 == 0:
                print("Checked", count, flush=True)
    for split in SPLITS:
        info = stats[split]
        if not info["boxes"]:
            raise ValueError("Empty result")
        info["groups"] = len(group_sets[split])
        info["sha256"] = hashlib.sha256(Path(split + ".partial").read_bytes()).hexdigest()
    for split in SPLITS:
        Path(split + ".partial").rename(split + ".jsonl")
    summary = dict(splits=stats, ledger_sha256=hashlib.sha256(ledger).hexdigest(),
                   mapper_sha256=MAPPER_HASH)
    with open("summary.json", "x") as file:
        json.dump(summary, file, indent=2)
    print("Completed", {s: stats[s]["boxes"] for s in SPLITS})


if __name__ == "__main__":
    generate()
