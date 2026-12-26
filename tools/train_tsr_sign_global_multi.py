"""Stage A: 100% READ-ONLY on /mnt/done_data_new; builds a balanced 8-country real-data
train/val split (split strictly by batch dir), measures baseline tsr_sign.pt P/R/mAP50,
and fine-tunes isolated /data/models/tsr_sign_global/tsr_sign_global.pt.
"""
import json
import os
import random
import re
import shutil
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image

ROOT = Path("/mnt/done_data_new/05_tlts/TLTS_overseas/ocr_overseas_label_done")
WORK = Path("/tmp/tsr_global_det_ds")
OUT_DIR = Path("/data/models/tsr_sign_global")
BASE_WEIGHT = "/opt/ad_mining/tsr_sign.pt"

# Map XML TrafficSign/Object attributes to tsr_sign.pt's 7 coarse classes:
# 0: speed_limit, 1: prohibition, 2: warning, 3: mandatory, 4: guide, 5: signal, 6: crosswalk
def map_coarse(attrib):
    fa = (attrib.get("firstAttribute") or "").upper()
    lt = (attrib.get("LimitType") or "").upper()
    if fa == "LIMIT" or "SPEED" in lt:
        return 0
    if fa in ("BAN", "PROHIBITION"):
        return 1
    if fa == "WARNING":
        return 2
    if fa in ("INDICATE", "MANDATORY"):
        return 3
    if fa in ("GUIDE", "CITY", "HIGHWAY", "MOTORWAY"):
        return 4
    return 4  # OTHER / guide signs -> still detected as traffic sign (class 4)


def scan_batch(batch_dir, max_imgs=900, rng=None):
    xmls = sorted(batch_dir.rglob("*.xml"))
    if len(xmls) > max_imgs:
        xmls = rng.sample(xmls, max_imgs)
    samples = []
    for xp in xmls:
        jp = xp.with_suffix(".jpg")
        if not jp.is_file():
            continue
        try:
            root = ET.parse(xp).getroot()
            objs = root.findall(".//TrafficSign/Object")
            if not objs and root.find(".//TrafficSign") is None:
                continue
            with Image.open(jp) as im:
                W, H = float(im.width), float(im.height)
            lines = []
            for o in objs:
                try:
                    x0 = max(0.0, min(W, float(o.attrib["edgePts00X"])))
                    y0 = max(0.0, min(H, float(o.attrib["edgePts00Y"])))
                    x1 = max(0.0, min(W, float(o.attrib["edgePts01X"])))
                    y1 = max(0.0, min(H, float(o.attrib["edgePts01Y"])))
                    if x1 - x0 < 8 or y1 - y0 < 8:
                        continue
                    cid = map_coarse(o.attrib)
                    lines.append(f"{cid} {((x0+x1)/2)/W:.6f} {((y0+y1)/2)/H:.6f} {(x1-x0)/W:.6f} {(y1-y0)/H:.6f}")
                except Exception:
                    continue
            if lines or not objs:
                samples.append((jp, lines))
        except Exception:
            continue
    return samples


def main():
    global OUT_DIR,WORK
    from tsr_training_guard import run_dir,grouped,provenance
    OUT_DIR=run_dir(OUT_DIR)
    WORK=OUT_DIR/"work"
    t0 = time.time()
    rng = random.Random(20261226)
    batches_by_cc = defaultdict(list)
    for b in sorted(p for p in ROOT.iterdir() if p.is_dir()):
        if "sim" in b.name.lower():
            continue
        m = re.search(r"[_-]([A-Z]{2})(?:[_-]|$)", b.name)
        cc = m.group(1) if m else "UNK"
        if cc != "UNK":
            batches_by_cc[cc].append(b)

    # Strictly hold out 1 whole real batch per country for unseen validation!
    train_batches, val_batches = [], []
    for cc, blist in sorted(batches_by_cc.items()):
        if len(blist) >= 2:
            val_batches.append((cc, blist[-1]))
            for b in blist[:-1]:
                train_batches.append((cc, b))
        else:
            # Single-batch country (e.g., SK): split 85/15 by subfolder/file
            train_batches.append((cc, blist[0]))

    print(f"Real countries: {sorted(batches_by_cc.keys())} | train_batches={len(train_batches)} val_batches={len(val_batches)}", flush=True)

    for sp in ("train", "val"):
        (WORK / "images" / sp).mkdir(parents=True, exist_ok=True)
        (WORK / "labels" / sp).mkdir(parents=True, exist_ok=True)

    train_samples, val_samples = [], []
    cc_train_cnt, cc_val_cnt = Counter(), Counter()

    # Full-scale overnight sampling: up to 2,500 real train + 250 unseen val per country (~16k train, ~2k val!)
    for cc, b in val_batches:
        s = scan_batch(b, max_imgs=260, rng=rng)
        val_samples.extend((cc, x) for x in s)
        cc_val_cnt[cc] += len(s)

    by_cc_train_b = defaultdict(list)
    for cc, b in train_batches:
        by_cc_train_b[cc].append(b)

    for cc, blist in sorted(by_cc_train_b.items()):
        per_b = max(350, 2600 // max(1, len(blist)))
        got = []
        for b in blist:
            got.extend(scan_batch(b, max_imgs=per_b, rng=rng))
        rng.shuffle(got)
        if cc not in cc_val_cnt and len(got) >= 200:
            train_part,val_part=grouped(got,lambda row:row[0])
            train_part,val_part=train_part[:2500],val_part[:250]
            val_samples.extend((cc, x) for x in val_part)
            cc_val_cnt[cc] += len(val_part)
        else:
            train_part = got[:2500]
        train_samples.extend((cc, x) for x in train_part)
        cc_train_cnt[cc] += len(train_part)

    print(f"Prepared in {time.time()-t0:.1f}s | train={len(train_samples)} {dict(cc_train_cnt)} | val={len(val_samples)} {dict(cc_val_cnt)}", flush=True)

    provenance(OUT_DIR,{"train":[x[0] for cc,x in train_samples],
                        "validation":[x[0] for cc,x in val_samples]})
    for sp, items in (("train", train_samples), ("val", val_samples)):
        for idx, (cc, (jp, lines)) in enumerate(items):
            stem = f"{cc}_{sp}_{idx:05d}"
            (WORK / "images" / sp / f"{stem}.jpg").symlink_to(jp)
            (WORK / "labels" / sp / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            if sp == "val":
                (WORK / "images" / f"val_{cc}").mkdir(parents=True, exist_ok=True)
                (WORK / "labels" / f"val_{cc}").mkdir(parents=True, exist_ok=True)
                (WORK / "images" / f"val_{cc}" / f"{stem}.jpg").symlink_to(jp)
                (WORK / "labels" / f"val_{cc}" / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    names_block = (
        "names:\n"
        "  0: speed_limit\n"
        "  1: prohibition\n"
        "  2: warning\n"
        "  3: mandatory\n"
        "  4: guide\n"
        "  5: signal\n"
        "  6: crosswalk\n"
    )
    yaml_p = WORK / "dataset.yaml"
    yaml_p.write_text(f"path: {WORK}\ntrain: images/train\nval: images/val\n{names_block}", encoding="utf-8")

    cc_yamls = {}
    for cc in sorted(cc_val_cnt.keys()):
        yp = WORK / f"val_{cc}.yaml"
        yp.write_text(f"path: {WORK}\ntrain: images/train\nval: images/val_{cc}\n{names_block}", encoding="utf-8")
        cc_yamls[cc] = yp

    from ultralytics import YOLO

    def eval_all(model_obj, tag):
        res = model_obj.val(data=str(yaml_p), imgsz=960, batch=4, device=0, workers=2, verbose=False)
        overall = dict(
            precision=round(float(res.box.mp), 4),
            recall=round(float(res.box.mr), 4),
            map50=round(float(res.box.map50), 4),
            map50_95=round(float(res.box.map), 4),
        )
        per_cc = {}
        for cc, yp in cc_yamls.items():
            r = model_obj.val(data=str(yp), imgsz=960, batch=4, device=0, workers=2, verbose=False)
            per_cc[cc] = dict(
                precision=round(float(r.box.mp), 4),
                recall=round(float(r.box.mr), 4),
                map50=round(float(r.box.map50), 4),
            )
        print(f"{tag} OVERALL: {overall} | PER_CC: {per_cc}", flush=True)
        return overall, per_cc

    # 1. Measure BASELINE tsr_sign.pt on the 8-country unseen val set!
    print("=== EVALUATING BASELINE tsr_sign.pt (8-country unseen val) ===", flush=True)
    base_m = YOLO(BASE_WEIGHT)
    base_metrics, base_per_cc = eval_all(base_m, "BASELINE")

    # 2. Fine-tune isolated tsr_sign_global.pt (NEVER touches /opt/ad_mining/tsr_sign.pt!)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("=== FINE-TUNING tsr_sign_global.pt (25 epochs, ~16k imgs, imgsz=960, batch=4, fliplr=0.0) ===", flush=True)
    m = YOLO(BASE_WEIGHT)
    m.train(
        data=str(yaml_p),
        epochs=25,
        imgsz=960,
        batch=4,
        device=0,
        workers=4,
        lr0=0.0015,
        lrf=0.05,
        cos_lr=True,
        fliplr=0.0,
        mosaic=0.35,
        patience=8,
        project=str(OUT_DIR),
        name="run_global_v1",
        exist_ok=True,
        verbose=False,
    )
    best_p = OUT_DIR / "run_global_v1" / "weights" / "best.pt"
    dst_p = OUT_DIR / "tsr_sign_global.pt"
    shutil.copy2(best_p, dst_p)

    # 3. Evaluate NEW tsr_sign_global.pt on the exact same 8-country unseen val set!
    new_m = YOLO(str(dst_p))
    new_metrics, new_per_cc = eval_all(new_m, "NEW_GLOBAL")

    report = dict(
        train_counts=dict(cc_train_cnt),
        val_counts=dict(cc_val_cnt),
        baseline=base_metrics,
        baseline_per_country=base_per_cc,
        new_global=new_metrics,
        new_global_per_country=new_per_cc,
        weight_path=str(dst_p),
        elapsed_seconds=round(time.time() - t0, 1),
    )
    (OUT_DIR / "eval_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"STAGE_A_DONE: {json.dumps(report)}", flush=True)


if __name__ == "__main__":
    from tsr_training_guard import training_lease
    with training_lease():
        main()
