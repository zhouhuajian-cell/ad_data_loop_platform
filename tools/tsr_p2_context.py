"""RO P2 conservative review. Only strongly supported speed variants enter the pilot batch."""
import argparse
from collections import Counter
import json
from pathlib import Path

if __package__:
    from . import tsr_p2_source as src, tsr_p2_scene as v1, tsr_p2_audit as audit
else:
    import tsr_p2_source as src
    import tsr_p2_scene as v1
    import tsr_p2_audit as audit

VERSION = "ro-context-v2"
BASE = src.P1.parent / "ro-p2-890de4a3-20261229"
OBSERVATIONS = "7c3ee922a32ea5f173dcac35591dfe43d745fe7ca2b9c330e984ad952c33efba"
JUDGE = "7f0b6ecda015a07e5f253bef715d9c73657f3c2fe51baa37d44265a6dd2e3354"
LAYOUT = "2b799963490c4f692eb074aaf53b11f8e5e50e30765fcd978eb94804403ca1b3"
PANELS = "1a54babf894cdbd79da39e59baa2a657e4bab136a84b7d8fedd5ac75f934ddab"
SPECIAL = {"junction", "work"}
TOWN = {"city", "village"}


def road_context(first, layout):
    p = layout["pixels"]
    keys = ("siglip", "clip")
    votes = [k for k, _ in first["votes"]]
    layout_votes = [max(layout[k], key=layout[k].get) for k in keys]
    road = dict(first, label="unclear", basis="insufficient", layout_votes=layout_votes)
    road["work_zone"] = first["work_zone"] or layout_votes == ["work", "work"]
    road["junction"] = first["junction"] or layout_votes == ["junction", "junction"]
    road["left_bands"] = sum(active >= 6 and hits >= max(.3*active, 5) for active, hits in p["bands"])
    if not road["visible"]:
        return road
    foot = p["sidewalk"] + p["pedestrian_area"]
    street = (p["building"] >= .02 and (foot >= .004 or first["signal"] or first["crossing"]))
    residents = (foot >= .006 and (p["building"] >= .006 or first["signal"]))
    towns = sum(k in TOWN for k in layout_votes)
    if ((votes.count("built_up") == 2 and (street or residents))
            or (towns == 2 and (street or residents) and "divided_fast" not in votes)):
        road.update(label="built_up", basis="locality_pixels")
    elif road["work_zone"] or road["junction"] or first["access"]:
        road["basis"] = "special_area"
    elif (votes.count("divided_fast") == 2 and "motorway" in layout_votes
          and not set(layout_votes).intersection(SPECIAL) and road["left_bands"] >= 2
          and p["left_guard"] >= .008 and foot < .004 and p["building"] < .025
          and not first["crossing"] and not first["signal"]):
        road.update(label="divided_fast", basis="left_barrier")
    elif (votes.count("open_road") == 2 and "ordinary" in layout_votes
          and "junction" not in layout_votes and "motorway" not in layout_votes
          and not street and p["vegetation"] >= .09 and foot < .006 and p["building"] < .025
          and not first["crossing"] and not first["signal"]):
        road.update(label="open_road", basis="open_pixels")
    elif votes[0] != votes[1] or layout_votes[0] != layout_votes[1]:
        road["basis"] = "conflicting"
    return road


def panel_profile(row, record, panel):
    obj, = record["objects"]
    a, b = panel["siglip"], panel["clip"]
    colors = panel["colors"]
    paired = a["family"] == b["family"]
    family = a["family"] if paired else "unclear"
    evidence = [row["sign"], row["hints"]["family"]]
    limit = None
    if obj["shape"] == "square":
        if (a["family"] == "route" and (b["family"] == "route" or
                colors["green"] + colors["blue"] >= .25)) or colors["green"] >= .36:
            family = "route"
        elif a["family"] == "crossing" and "crosswalk" in evidence:
            family = "crossing"
    if (obj["shape"] == "circle" and a["family"] == "speed" and
            evidence.count("speed_limit") + int(b["family"] == "speed") >= 2):
        family = "speed"
        if a["number"] == b["number"] and min(a["number_margin"], b["number_margin"]) > 0:
            limit = int(a["number"])
    return dict(family=family, number=limit, readings=[a["number"], b["number"]],
                votes=[a["family"], b["family"]])


def allowed(profile, road):
    """Same source function only. Do not raise a low posted speed on a motorway-like road."""
    label = road["label"]
    if label == "unclear" or road["access"] or road["work_zone"]:
        return []
    if profile["family"] == "crossing" and road["crossing"] and label == "built_up":
        return sorted(v1.CROSSINGS)
    if profile["family"] != "speed":
        return []
    prior = profile["number"]
    if prior not in (30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130):
        return []
    if label == "built_up" and prior > 80 or label == "open_road" and prior > 100:
        return []
    if label == "divided_fast" and prior < 70:
        return []
    options = set(v1.PROPOSALS[label])
    if label == "divided_fast" and prior >= 110:
        options.update((110, 120))
    if label == "open_road" and prior <= 50:
        options = {30, 50, 60}
    if road["junction"] or road["crossing"] or road["signal"]:
        options = {n for n in options if n < prior}
    return ["speed_limit_" + str(n) for n in sorted(options) if 0 < abs(n-prior) <= 20]


def inspect(record, first, layout, panel):
    obj, = record["objects"]
    road = road_context(first["scene"], layout)
    profile = panel_profile(first, record, panel)
    family, symbol = profile["family"], obj["class"]
    status, reason = v1.classify(symbol, road, first["hints"]["family"], first["sign"])
    # All original signals and RC10M detections are retained for independent review.
    flags = []
    if status == "hold":
        flags.append(reason)
    if family == "route":
        flags.append("route_panel")
    if family == "chevron":
        flags.append("lost_chevron")
    if family == "crossing" and obj["shape"] == "square" and symbol not in v1.CROSSINGS:
        flags.append("lost_crossing")
    if family == "mandatory" and symbol != "mandatory_go_straight":
        flags.append("lost_direction")
    if family == "speed" and not v1.SPEED.fullmatch(symbol):
        flags.append("lost_speed")
    if obj["shape"] == "square" and family in ("yield", "warning", "speed", "mandatory", "end_speed"):
        flags.append("source_shape")
    if family in ("dimension", "end_speed", "no_parking", "other_ban") and v1.SPEED.fullmatch(symbol):
        flags.append("different_rule")
    if first["delta"]["core"]:
        flags.append("changed_neighbor")
    if any(v1.overlap(d["box"], obj["bbox"]) > 0 for d in first["hints"]["extra"]):
        flags.append("inside_edit")
    options = allowed(profile, road)
    if (first["delta"]["core"] or "inside_edit" in flags or "source_shape" in flags
            or layout["pixels"]["sign_reverse"] > .40 or
            (family == "crossing" and obj["shape"] != "square")):
        options = []
    if flags:
        status, reason = "hold", flags[0]
    elif symbol in options:
        status, reason = "supported", "paired_context"
    else:
        status = "review"
        if reason in ("speed_context", "visible_crossing", "visible_junction", "visible_work_zone"):
            reason = "verify_origin"
    return dict(first, status=status, scene=road, reason=reason, flags=list(dict.fromkeys(flags)),
                panel=profile, options=options)


def read_inputs(directory, manifest, pin, data):
    doc = json.loads(src.checked(directory / manifest, pin))
    src.require(doc["identity"]["source_manifest"] == src.PIN and doc["identity"]["task_pin"] == src.TASK_PIN
                and doc["rows"].keys() == data.keys(), "supplemental evidence mismatch")
    return doc["rows"]


def run(package, root, original, *, full=True, layout_sha=LAYOUT, panels_sha=PANELS,
        observations_sha=OBSERVATIONS, judge_sha=JUDGE):
    records = src.records(package, full=full)
    evidence = audit.evidence(original, records, observations_sha, judge_sha)
    layout = read_inputs(root, "layout.json", layout_sha, records)
    panels = read_inputs(root, "panels.json", panels_sha, records)
    rows = {}
    for k, rec in sorted(records.items()):
        e = evidence[k]
        src.require(all(layout[k]["pixels"].get(field) == value for field, value in e["mapillary"].items()),
                    "segmentation replay changed")
        first = v1.classify_record(rec, e)
        row = inspect(rec, first, layout[k], panels[k])
        # Detect other plausible speed faces, including ones near the source sign. A single
        # edit must not accidentally create conflicting paired speed instructions.
        obj = rec["objects"][0]
        others = [t for t in rec["frame"]["targets"] if t["target_id"] != obj["target_id"]]
        companions = [d for d in e["independent"] if d["score"] >= .50 and d["family"] == "speed_limit"
                      and v1.iou(d["box"], obj["source_bbox"]) < .15]
        if row["panel"]["family"] == "speed" and companions:
            row["options"] = []
            if row["status"] == "supported":
                row.update(status="review", reason="paired_speed")
        row["companion_speed"] = len(companions)
        row["neighbor_overlap"] = sum(v1.overlap(t["box"], obj["bbox"]) > 0 for t in others)
        rows[k] = row
    summary = audit.summarize(rows)
    summary.update(policy=VERSION, source_roles=Counter(x["panel"]["family"] for x in rows.values()),
                   flags=Counter(reason for x in rows.values() for reason in x["flags"]),
                   retryable=sum(bool(x["options"]) and x["status"] != "supported" for x in rows.values()),
                   observations=observations_sha, judge=judge_sha, layout=layout_sha, panels=panels_sha,
                   code={p.name: src.file_sha(p) for p in (Path(__file__), Path(v1.__file__))})
    return dict(summary=summary, rows=rows)


def holdout(records, previous, sample):
    from pathlib import PurePosixPath
    old = {PurePosixPath(records[r["frame_id"]]["frame"]["path"]).parent for r in previous}
    groups = {}
    for k in sorted(records):
        folder = PurePosixPath(records[k]["frame"]["path"]).parent
        if folder not in old:
            groups.setdefault(folder, k)
    folders = sorted(groups, key=lambda p: src.digest(("ro-v2|" + str(p)).encode()))
    expected = {groups[p] for p in folders[:100]}
    src.require(len(old) == 43 and len(groups) == 235 and len(sample) == len(expected) == 100
                and {r["frame_id"] for r in sample} == expected, "holdout selection changed")
    return expected


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("package", type=Path)
    ap.add_argument("original", type=Path)
    ap.add_argument("directory", type=Path)
    ap.add_argument("--input-pins", nargs=4, metavar=("FIRST", "JUDGE", "LAYOUT", "PANELS"))
    args = ap.parse_args()
    pins = args.input_pins or (OBSERVATIONS, JUDGE, LAYOUT, PANELS)
    result = run(args.package, args.directory, args.original, observations_sha=pins[0],
                 judge_sha=pins[1], layout_sha=pins[2], panels_sha=pins[3])
    out = args.directory / "context.json"
    src.put(out, result)
    print(json.dumps(result["summary"], sort_keys=True))
    print("context", src.file_sha(out))
