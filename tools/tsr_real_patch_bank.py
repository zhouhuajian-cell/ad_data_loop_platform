"""Harvest crisp, high-resolution real-road sign faces (Real Patch Bank) from labeled XML datasets.

Real-road patches preserve authentic retro-reflective film texture and camera optics,
giving higher realism than flat vector PNGs when used in TSR simulation.
"""
import argparse
import json
import re
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

import cv2
import numpy as np


def _folder_class(xml_p):
    m = re.search(r"TLTS_(.+?)_\d+$", xml_p.parent.name)
    return m.group(1) if m else xml_p.parent.name


def _parse_boxes(xml_p):
    root = ET.parse(xml_p).getroot()
    objs = []
    # 1. Standard VOC XML
    for obj in root.findall("object"):
        name = (obj.findtext("name") or "").strip()
        bb = obj.find("bndbox")
        if name and bb is not None:
            objs.append((name, [
                int(float(bb.findtext("xmin") or 0)),
                int(float(bb.findtext("ymin") or 0)),
                int(float(bb.findtext("xmax") or 0)),
                int(float(bb.findtext("ymax") or 0)),
            ]))
    # 2. Company LabelInfo/TrafficSign/Object XML
    folder_cls = _folder_class(xml_p)
    for obj in root.findall(".//TrafficSign/Object"):
        if obj.attrib.get("firstAttribute") == "OTHER":
            continue
        try:
            x0 = int(round(float(obj.attrib["edgePts00X"])))
            y0 = int(round(float(obj.attrib["edgePts00Y"])))
            x1 = int(round(float(obj.attrib["edgePts01X"])))
            y1 = int(round(float(obj.attrib["edgePts01Y"])))
            if x1 > x0 and y1 > y0:
                objs.append((folder_cls, [x0, y0, x1, y1]))
        except Exception:
            continue
    return objs


def harvest(xml_root, out_dir, country="SK", min_px=52, max_per_class=12):
    xml_root = Path(xml_root)
    out_dir = Path(out_dir) / country
    out_dir.mkdir(parents=True, exist_ok=True)

    cands = defaultdict(list)
    for xml_p in sorted(xml_root.rglob("*.xml")):
        jpg_p = xml_p.with_suffix(".jpg")
        if not jpg_p.is_file():
            continue
        try:
            raw_objs = _parse_boxes(xml_p)
        except Exception:
            continue
        objs = [(n, b) for n, b in raw_objs if (b[2] - b[0]) >= min_px and (b[3] - b[1]) >= min_px]
        if not objs:
            continue
        im = cv2.imread(str(jpg_p))
        if im is None:
            continue
        H, W = im.shape[:2]
        for name, (x0, y0, x1, y1) in objs:
            x0, y0 = max(0, x0), max(0, y0)
            x1, y1 = min(W, x1), min(H, y1)
            crop = im[y0:y1, x0:x1]
            if crop.size == 0:
                continue
            sharp = float(cv2.Laplacian(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
            area = (x1 - x0) * (y1 - y0)
            score = sharp * min(2.0, area / 6400.0)
            cands[name].append((score, sharp, x1 - x0, y1 - y0, str(jpg_p), [x0, y0, x1, y1]))

    manifest = {"country": country, "source": str(xml_root), "classes": {}}
    total_saved = 0
    for cls, items in sorted(cands.items()):
        items.sort(key=lambda x: -x[0])
        cls_dir = out_dir / cls
        cls_dir.mkdir(parents=True, exist_ok=True)
        saved = []
        for idx, (score, sharp, bw, bh, jpg_s, (x0, y0, x1, y1)) in enumerate(items[:max_per_class], 1):
            im = cv2.imread(jpg_s)
            if im is None:
                continue
            crop = im[y0:y1, x0:x1]
            dst = cls_dir / f"real_{cls}_{idx:02d}_{bw}x{bh}.png"
            cv2.imwrite(str(dst), crop)
            saved.append(dict(file=str(dst), width=bw, height=bh, sharp=round(sharp, 1), source=jpg_s))
            total_saved += 1
        manifest["classes"][cls] = saved

    (out_dir / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Real Patch Bank [{country}]: harvested {total_saved} crisp patches across {len(manifest['classes'])} classes -> {out_dir}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("xml_root")
    ap.add_argument("--out", default="/data/tsr_real_patches")
    ap.add_argument("--country", default="SK")
    ap.add_argument("--min-px", type=int, default=52)
    args = ap.parse_args()
    harvest(args.xml_root, args.out, args.country, args.min_px)
