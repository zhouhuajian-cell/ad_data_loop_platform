"""Export TSR prelabels without inventing source ground truth."""

import argparse
import json
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
import cv2
import numpy as np

from delivery_export import sign_attributes, assert_bbox
from tsr_quota import FAMILY, fit, prepare, save


def bounds(node):
    pts = []
    for i in range(32):
        keys = [f"edgePts{i:02d}{axis}" for axis in "XY"]
        if any(k in node.attrib for k in keys):
            pts.append([float(node.attrib[k]) for k in keys])
    if len(pts) < 2 or not np.isfinite(pts).all():
        raise ValueError("Invalid XML vertices")
    return [*np.min(pts, axis=0), *np.max(pts, axis=0)]


def resolve(box, nodes):
    x, y, r, b = box
    candidates = []
    for node in nodes:
        l, t, u, v = bounds(node)
        area = (u - l) * (v - t)
        target = (r - x) * (b - y)
        inter = max(0, min(r, u) - max(x, l)) * max(0, min(b, v) - max(y, t))
        if not inter:
            continue
        iou = inter / (area + target - inter)
        # One label may describe the symbol on a larger backing panel.
        centered = abs(l + u - x - r) < 0.3 * max(r - x, u - l) and abs(
            t + v - y - b
        ) < 0.3 * max(b - y, v - t)
        if iou > 0.5 or (
            iou >= 0.35 and centered and inter >= 0.92 * min(area, target)
        ):
            candidates.append(node)
        elif iou > 0.15:
            raise ValueError("uncertain XML overlap")
    if len(candidates) > 1:
        raise ValueError("ambiguous XML overlap")
    return candidates[0] if candidates else None


def export_one(path, dest, assets, country=None):
    ann = json.loads(path.read_text())
    return export_annotation(ann,dest,assets,country)


def export_annotation(ann,dest,assets=None,country=None):
    src = Path(ann["source_path"])
    xml = Path(ann.get("source_xml") or src.with_suffix(".xml"))
    import source_frames
    img = source_frames.bgr(str(src)) if assets is not None else None
    if assets is not None and (img is None or img.shape[:2] != (ann["height"], ann["width"])):
        raise ValueError("source dimensions")
    tree = ET.parse(xml) if xml.is_file() else ET.ElementTree(ET.Element("Image"))
    root = tree.getroot()
    li = root.find("LabelInfo")
    if li is None:
        li = ET.SubElement(root, "LabelInfo")
    group = li.find("TrafficSign")
    if group is None:
        group = ET.SubElement(li, "TrafficSign")
    old = group.findall("Object")
    ids = {n.get("ID") for n in old}
    removed = set()
    new = []
    unmatched = 0
    for obj in ann["objects"]:
        box = assert_bbox(obj.get("bbox") or obj.get("bbox2d"), ann["width"], ann["height"]).tolist()
        node = resolve(obj.get("source_bbox") or box, old)
        if node is not None:
            if node in removed:
                raise ValueError("duplicate source assignment")
            group.remove(node)
            removed.add(node)
        else:
            unmatched += 1
        attrs = sign_attributes(obj, country)
        idx = 1
        while str(idx) in ids:
            idx += 1
        ids.add(str(idx))
        attrs.update(
            ID=str(idx), isVirtualScene="true", labelType="POS", definition="unverified"
        )
        pts = obj.get("projected_points")
        family = FAMILY.get(obj.get("shape"))
        if assets is not None and family in ("triangle_up", "rect_or_square") and pts is None:
            plan = fit(
                img,
                obj["source_bbox"],
                family,
                assets[obj["class"]],
                ann.get("refined", False),
            )
            if plan is None or plan[4] != box:
                raise ValueError("projection replay mismatch")
            pts = plan[6]
        if pts is not None and len(pts)==3:
            top, left, right = pts
            pts = [top, right, left]
        if pts is None:
            pts = [box[:2], box[2:]]
        for i, point in enumerate(pts):
            for axis, value in zip("XY", point):
                if (
                    not np.isfinite(value)
                    or not 0 <= value <= ann["width" if axis == "X" else "height"]
                ):
                    raise ValueError("point outside image")
                attrs[f"edgePts{i:02d}{axis}"] = f"{value:.2f}"
        new.append(ET.SubElement(group, "Object", attrs))

    # Ensure every unreplaced real sign in the final simulated scene also has a prelabel box
    real_added = []
    existing_boxes = [bounds(n) for n in group.findall("Object")]
    candidates_real = list(ann.get("existing_objects") or []) + list(ann.get("detections_after") or [])
    for robj in candidates_real:
        rb = robj.get("bbox") or robj.get("bbox2d")
        if not (isinstance(rb, list) and len(rb) == 4):
            continue
        rx1, ry1, rx2, ry2 = map(float, rb)
        if not (0 <= rx1 < rx2 <= ann["width"] and 0 <= ry1 < ry2 <= ann["height"]):
            continue
        # Pad 2% outward so sign border is fully enclosed
        rpad = max(1.0, min(rx2 - rx1, ry2 - ry1) * 0.02)
        rx1 = max(0.0, rx1 - rpad)
        ry1 = max(0.0, ry1 - rpad)
        rx2 = min(float(ann["width"]), rx2 + rpad)
        ry2 = min(float(ann["height"]), ry2 + rpad)
        rarea = max(1.0, (rx2 - rx1) * (ry2 - ry1))
        covered = False
        for ex1, ey1, ex2, ey2 in existing_boxes:
            inter = max(0.0, min(rx2, ex2) - max(rx1, ex1)) * max(0.0, min(ry2, ey2) - max(ry1, ey1))
            if inter > 0:
                earea = max(1.0, (ex2 - ex1) * (ey2 - ey1))
                iou = inter / max(1.0, rarea + earea - inter)
                if iou >= 0.30 or inter >= 0.65 * min(rarea, earea):
                    covered = True
                    break
        if covered:
            continue
        idx = 1
        while str(idx) in ids:
            idx += 1
        ids.add(str(idx))
        raw_shape = str(robj.get("shape") or "").lower()
        xml_shape = {
            "circle": "CIRCLE", "round": "CIRCLE",
            "triangle": "TRIANGLE", "triangle_up": "TRIANGLE",
            "octagon": "OCTAGON", "diamond": "DIAMOND",
        }.get(raw_shape, "RECTANGLE")
        rattrs = {
            "shape": xml_shape,
            "firstAttribute": "OTHER",
            "semanticClass": str(robj.get("class") or robj.get("category") or "real_sign"),
            "ID": str(idx),
            "isVirtualScene": "false",
            "labelType": "POS",
            "definition": "unverified",
            "edgePts00X": f"{rx1:.2f}",
            "edgePts00Y": f"{ry1:.2f}",
            "edgePts01X": f"{rx2:.2f}",
            "edgePts01Y": f"{ry2:.2f}",
        }
        real_added.append(ET.SubElement(group, "Object", rattrs))
        existing_boxes.append([rx1, ry1, rx2, ry2])

    group.set("Amount", str(len(group.findall("Object"))))
    output = dest / src.with_suffix(".xml").name
    if output.exists():
        raise ValueError("duplicate export stem")
    tree.write(output, encoding="utf-8", xml_declaration=True)
    readback = ET.parse(output).findall("LabelInfo/TrafficSign/Object")
    if len(readback) != len(old) - len(removed) + len(new) + len(real_added) or len(
        {n.get("ID") for n in readback}
    ) != len(readback):
        raise ValueError("count or ID mismatch")
    added_nodes = new + real_added
    for n, m in zip(readback[-len(added_nodes) :], added_nodes):
        if n.attrib != m.attrib:
            raise ValueError("readback")
        assert_bbox(bounds(n), ann["width"], ann["height"])
    return dict(
        image=ann["image"],
        xml=output.name,
        source_xml=str(xml) if xml.exists() else None,
        matched=len(removed),
        added=unmatched,
        targets=len(new),
        real_backfilled=len(real_added),
        retained=len(old) - len(removed),
        status=(
            "source_matched"
            if not unmatched
            else ("partial_source" if xml.exists() else "synthetic_only")
        ),
        real_candidates=ann.get("existing_objects",[]),
        training_eligible=False,
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("dest", type=Path)
    args = p.parse_args()
    spec = json.loads((args.root / "dataset.json").read_text())
    assets = prepare(
        spec, Path("/data/tsr_library_v2"), spec["task"]["quota_per_class"]
    )
    args.dest.mkdir(exist_ok=False)
    rows = []
    errors = {}
    for f in sorted((args.root / "annotations").glob("*.json")):
        try:
            rows.append(export_one(f, args.dest, assets, spec["country"]))
        except (ValueError, KeyError, ET.ParseError) as exc:
            errors[f.name] = str(exc)
    summary = dict(
        frames=len(rows),
        targets=sum(r["targets"] for r in rows),
        states=dict(Counter(r["status"] for r in rows)),
        errors=errors,
        training_eligible=False,
    )
    save(args.dest / "index.json", rows)
    save(args.dest / "summary.json", summary)
    print(summary)
    return int(
        bool(errors or not rows or any(r["status"] != "source_matched" for r in rows))
    )


if __name__ == "__main__":
    raise SystemExit(main())
