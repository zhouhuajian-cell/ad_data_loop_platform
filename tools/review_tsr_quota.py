"""Independent read-only review of the TSR quota runner's staged pairs."""

import argparse
import base64
import html
import hashlib
import json
import random
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

from tsr_quota import FAMILY
from auto_qc import qc_check
from validate_tsr_dataset import validate


def overlap(a, b):
    x, y, r, t = a
    l, u, v, w = b
    intersection = max(0, min(r, v) - max(x, l)) * max(0, min(t, w) - max(y, u))
    return intersection / max(1, (r - x) * (t - y) + (v - l) * (w - u) - intersection)


def review(root, lib, dest):
    dest.mkdir(exist_ok=False)
    manifest = root / "dataset.json"
    spec = json.loads(manifest.read_text())
    classes = {c["class"]: c["shape_family"] for c in spec["classes"]}
    report = validate(root, manifest, lib)
    faults = Counter()
    qc = Counter()
    source_xml = 0
    seen = set()
    pairs = {}
    cards = []
    misses = []
    hit = 0
    files = sorted((root / "annotations").glob("*.json"))
    random.Random(42).shuffle(files)
    for f in files:
        ann = json.loads(f.read_text())
        source_xml += int(Path(ann["source_path"]).with_suffix(".xml").is_file())
        import source_frames
        data = source_frames.read_bytes(ann["source_path"])
        key = hashlib.sha256(data).hexdigest()
        if key != f.stem or key in seen:
            faults["source_duplicate_or_changed"] += 1
        seen.add(key)
        out = cv2.imread(str(root / ann["image"]))
        src = cv2.imdecode(np.frombuffer(data, np.uint8), 1)
        if out is None or src is None or out.shape != src.shape:
            faults["decode_or_size"] += 1
            continue
        dets = list(ann["detections_after"])
        for obj in ann["objects"]:
            name = obj["class"]
            if (
                not FAMILY.get(obj["source_shape"])
                == FAMILY.get(obj["shape"])
                == classes[name]
            ):
                faults["shape_conflict"] += 1
            box = obj["bbox"]
            passed, detail = qc_check(src, out, box, obj["shape"])
            reason = "OK" if passed else detail["reason"].split("_")[0]
            qc[reason] += 1
            if overlap(box, obj["source_bbox"]) < 0.65:
                faults["large_box_shift"] += 1
            x, y, r, b = map(round, box)
            delta = cv2.absdiff(src[y:b, x:r], out[y:b, x:r])
            if delta.mean() < 3:
                faults["weak_change"] += 1
            scores = [overlap(box, d["bbox"]) for d in dets]
            if max(scores, default=0) >= 0.5:
                hit += 1
                dets.pop(int(np.argmax(scores)))
            else:
                misses.append([f.name, name])
            side = int(max(r - x, b - y) * 1.65)
            col, row = (x + r - side) // 2, (y + b - side) // 2

            def crop(im):
                roi = im[max(0, row) : row + side, max(0, col) : col + side]
                return cv2.resize(roi, (134, 134))

            tile = np.zeros((158, 272, 3), np.uint8)
            tile[:134, :134] = crop(src)
            tile[:134, 138:] = crop(out)
            cv2.putText(
                tile,
                name,
                (4, 151),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.49,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )
            pairs.setdefault(name, tile)
            ok, encoded = cv2.imencode(
                ".jpg", tile[:134], [cv2.IMWRITE_JPEG_QUALITY, 93]
            )
            if not ok:
                raise IOError(name)
            link = base64.b64encode(encoded).decode()
            score = max(scores, default=0)
            label = "命中" if score >= 0.5 else "待查"
            cards.append(
                f'<article data-fail="{int(not passed)}" data-kind="{html.escape(name)}" data-miss="{int(score<.5)}" data-multi="{int(len(ann["objects"])>1)}"><img loading="lazy" src="data:image/jpeg;base64,{link}"><b>{html.escape(name)}</b><div>{reason} · {label} · IoU {score:.2f} · {r-x}×{b-y}px</div><small>{html.escape(ann["source_image"])} · {x},{y}</small></article>'
            )
    options = "".join(f"<option>{html.escape(name)}</option>" for name in classes)
    page = (
        """<!doctype html><meta charset=utf-8><title>TSR 标牌复核</title>
<style>body{margin:0;background:#111824;color:#eaf1ff;font:15px system-ui}header{position:sticky;top:0;padding:16px;background:#152639}main{display:grid;grid-template-columns:repeat(auto-fill,minmax(285px,1fr));gap:12px;padding:16px}article{background:#203044;padding:10px;border-radius:6px}img{width:100%}small{color:#a6c2db}select{padding:6px}article[data-miss="1"] div{color:#ffbd6d}</style>
<header>TSR 标牌复核　左原图 · 右合成　<select id="kind"><option value="">所有类别</option>"""
        + options
        + """</select> <label><input id="fail" type="checkbox">仅看质检失败</label> <label><input id="miss" type="checkbox">仅看未命中</label>　<label><input id="multi" type="checkbox">仅看多牌</label>　<span id="count"></span>　检测框命中不代表视觉验收通过</header><main>"""
        + "".join(cards)
        + """</main>
<script>const get=id=>document.getElementById(id);function filter(){let n=0;for(const e of document.querySelectorAll('article')){const d=e.dataset;e.hidden=!!((get('kind').value&&d.kind!==get('kind').value)||(get('fail').checked&&d.fail==='0')||(get('miss').checked&&d.miss==='0')||(get('multi').checked&&d.multi==='0'));if(!e.hidden)n++}get('count').textContent=n+' 个目标'}document.onchange=filter;filter()</script>"""
    )
    (dest / "review.html").write_text(page, encoding="utf8")
    tiles = [pairs.get(k, np.zeros((158, 272, 3), np.uint8)) for k in classes]
    tiles.extend(np.zeros_like(tiles[0]) for _ in range(-len(tiles)%4))
    grid = np.vstack([np.hstack(tiles[i : i + 4]) for i in range(0, len(tiles), 4)])
    if not cv2.imwrite(str(dest / "pairs.jpg"), grid):
        raise IOError(dest)
    report.update(
        faults=dict(faults),
        source_xml_present=source_xml,
        auto_qc=dict(qc),
        auto_qc_rate=qc["OK"] / max(1, report["targets"]),
        matched_at_iou50=hit,
        detector_recall=hit / max(1, report["targets"]),
        miss_count=len(misses),
        misses_by_class=dict(Counter(k for _, k in misses)),
        release_ready=False,
    )
    (dest / "misses.json").write_text(json.dumps(misses, indent=2))
    (dest / "audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(report["targets"], hit, faults, report["quota_mismatches"])
    return int(
        bool(faults or not report["structural_pass"] or report["auto_qc_rate"] < 0.90)
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("dest", type=Path)
    parser.add_argument("--lib", type=Path, default=Path("/data/tsr_library_v2"))
    args = parser.parse_args()
    raise SystemExit(review(args.root, args.lib, args.dest))

if __name__=="__main__": main()
