"""Stage A: 100% READ-ONLY on /mnt/done_data_new; builds an uncapped overseas real-data
train/val split (split strictly by batch dir), measures baseline tsr_sign.pt P/R/mAP50,
and fine-tunes isolated /data/models/tsr_sign_global/tsr_sign_global.pt.
"""
import hashlib
import json
import shutil
import time
from collections import Counter
from pathlib import Path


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


def main():
    global OUT_DIR,WORK
    from tsr_training_guard import run_dir,provenance
    OUT_DIR=run_dir(OUT_DIR)
    WORK=OUT_DIR/"work"
    t0 = time.time()
    from tsr_overseas_dataset import full_split
    train_samples, val_samples = full_split(ROOT, OUT_DIR, map_coarse)
    cc_train_cnt = Counter(cc for cc, _ in train_samples)
    cc_val_cnt = Counter(cc for cc, _ in val_samples)
    for sp in ("train", "val"):
        (WORK / "images" / sp).mkdir(parents=True, exist_ok=True)
        (WORK / "labels" / sp).mkdir(parents=True, exist_ok=True)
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

    # 1. Measure BASELINE tsr_sign.pt on the held-out overseas val set!
    print("=== EVALUATING BASELINE tsr_sign.pt (held-out overseas val) ===", flush=True)
    base_m = YOLO(BASE_WEIGHT)
    base_metrics, base_per_cc = eval_all(base_m, "BASELINE")

    # 2. Fine-tune isolated tsr_sign_global.pt (NEVER touches /opt/ad_mining/tsr_sign.pt!)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"=== FINE-TUNING tsr_sign_global.pt (25 epochs, {len(train_samples)} imgs, imgsz=960, batch=4, fliplr=0.0) ===", flush=True)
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

    # 3. Evaluate NEW tsr_sign_global.pt on the exact same held-out overseas val set!
    new_m = YOLO(str(dst_p))
    new_metrics, new_per_cc = eval_all(new_m, "NEW_GLOBAL")

    from tsr_overseas_dataset import regressions
    blockers = regressions(base_per_cc, new_per_cc, cc_train_cnt)
    print("Per-country P/R blockers:", blockers, flush=True)
    report = dict(
        train_counts=dict(cc_train_cnt),
        review_only=True,
        country_regressions=blockers,
        val_counts=dict(cc_val_cnt),
        baseline=base_metrics,
        baseline_per_country=base_per_cc,
        new_global=new_metrics,
        new_global_per_country=new_per_cc,
        weight_path=str(dst_p),
        sha256=hashlib.sha256(dst_p.read_bytes()).hexdigest(),
        sources_sha256=hashlib.sha256((OUT_DIR/"sources.json").read_bytes()).hexdigest(),
        elapsed_seconds=round(time.time() - t0, 1),
    )
    (OUT_DIR / "eval_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"STAGE_A_DONE: {json.dumps(report)}", flush=True)


if __name__ == "__main__":
    from tsr_training_guard import training_lease
    with training_lease():
        main()
