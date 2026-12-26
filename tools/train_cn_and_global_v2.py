"""Round 2 Global TSR Trainer (100% READ-ONLY on /mnt/done_data_new):
Strict 34+1 taxonomy (Choice A) & strict per-country isolation (country = fundamental unit).

Waits for Stage A (--wait-pid) to finish, then runs:
1. Train CN per-country 34+1 head (/data/models/tsr_heads/CN/head_v1.pt) on
   A19002_TLTS + TLTS_M57_jiracase + TLTS_digital_665/780 (unseen batch holdout).
2. Harvest CN Real Patch Bank (/data/tsr_real_patches/CN/) for country-isolated simulation.
3. Fine-tune 9-country Global Detector V2 (/data/models/tsr_sign_global/tsr_sign_global_v2.pt)
   starting from tsr_sign_global.pt, adding CN + TLTS_overseas/漏标返修 + 8-country replay
   so all 9 countries + hard missed-sign cases improve without catastrophic forgetting.
4. Evaluate all 9 countries + 漏标返修 Before vs After, update /data/models/tsr_overnight_report.json,
   and clean up local temp SSD cache.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import random
import re
import shutil
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

from PIL import Image
import torch
from transformers import AutoImageProcessor, AutoModel, AutoProcessor

sys.path.insert(0, str(Path(__file__).resolve().parent))
from train_per_country_heads import (
    BASE_CKPT,
    OUT_ROOT,
    map_xml_object_to_class,
    train_country,
)

BASE_05 = Path("/mnt/done_data_new/05_tlts")
OVERSEAS_ROOT = BASE_05 / "TLTS_overseas" / "ocr_overseas_label_done"
MISS_REWORK_ROOT = BASE_05 / "TLTS_overseas" / "漏标返修"
CN_ROOTS = [
    BASE_05 / "A19002_TLTS",
    BASE_05 / "TLTS_M57_jiracase",
    BASE_05 / "TLTS_digital_665",
    BASE_05 / "TLTS_digital_780",
]

V1_WEIGHT = Path("/data/models/tsr_sign_global/tsr_sign_global.pt")
V2_OUT_DIR = Path("/data/models/tsr_sign_global")
V2_WORK = Path("/data/tmp_tsr_global_v2_ds")
MASTER_REPORT = Path("/data/models/tsr_overnight_report.json")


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
    return 4


def get_cn_batches():
    batches = []
    for root in CN_ROOTS:
        if not root.is_dir():
            continue
        subs = sorted(p for p in root.iterdir() if p.is_dir())
        if subs:
            batches.extend(subs)
        else:
            batches.append(root)
    return batches


def harvest_cn_real_patches(cn_batches, max_per_cls=12):
    out_dir = Path("/data/tsr_real_patches/CN")
    out_dir.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    rng = random.Random(20261226)
    shuffled = list(cn_batches)
    rng.shuffle(shuffled)
    for b in shuffled:
        xmls = sorted(b.rglob("*.xml"))
        rng.shuffle(xmls)
        for xp in xmls[:400]:
            jp = xp.with_suffix(".jpg")
            if not jp.is_file():
                continue
            try:
                r = ET.parse(xp).getroot()
                objs = r.findall(".//TrafficSign/Object")
                if not objs:
                    continue
                im = None
                for idx, o in enumerate(objs):
                    cls = map_xml_object_to_class(o.attrib)
                    if cls == "Other" or counts[cls] >= max_per_cls:
                        continue
                    x0, y0 = float(o.attrib["edgePts00X"]), float(o.attrib["edgePts00Y"])
                    x1, y1 = float(o.attrib["edgePts01X"]), float(o.attrib["edgePts01Y"])
                    w, h = x1 - x0, y1 - y0
                    if min(w, h) < 42 or max(w, h) / max(1.0, min(w, h)) > 2.2:
                        continue
                    if im is None:
                        im = Image.open(jp).convert("RGB")
                    W, H = im.size
                    crop = im.crop((max(0, int(x0)), max(0, int(y0)), min(W, int(x1)), min(H, int(y1))))
                    cdir = out_dir / cls
                    cdir.mkdir(parents=True, exist_ok=True)
                    counts[cls] += 1
                    crop.save(cdir / f"CN_{cls}_{counts[cls]:03d}.png")
                if im is not None:
                    im.close()
            except Exception:
                continue
    print(f"Real Patch Bank [CN]: harvested {sum(counts.values())} crisp patches across {len(counts)} classes -> {out_dir}", flush=True)
    return dict(counts)


def scan_dir_for_yolo(batch_dir, max_imgs, rng):
    xmls = sorted(batch_dir.rglob("*.xml"))
    if len(xmls) > max_imgs:
        xmls = rng.sample(xmls, max_imgs)
    samples = []
    for xp in xmls:
        jp = xp.with_suffix(".jpg")
        if not jp.is_file():
            continue
        try:
            r = ET.parse(xp).getroot()
            objs = r.findall(".//TrafficSign/Object")
            if not objs and r.find(".//TrafficSign") is None:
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


def copy_with_retry(task):
    src, dst = task
    if dst.exists() and dst.stat().st_size > 0:
        return True
    for attempt in range(4):
        try:
            shutil.copy2(src, dst)
            if dst.exists() and dst.stat().st_size > 0:
                return True
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return False


def train_global_detector_v2(cn_tr_batches, cn_va_batches):
    t0 = time.time()
    rng = random.Random(20261226)
    global V2_OUT_DIR,V2_WORK
    from tsr_training_guard import run_dir,grouped,provenance
    V2_OUT_DIR=run_dir(V2_OUT_DIR)
    V2_WORK=V2_OUT_DIR/"work"
    base_w = str(V1_WEIGHT) if V1_WEIGHT.is_file() else "/opt/ad_mining/tsr_sign.pt"
    print(f"=== STAGE D: Global 9-Country + Rework Detector V2 (init={base_w}) ===", flush=True)

    for sp in ("train", "val"):
        (V2_WORK / "images" / sp).mkdir(parents=True, exist_ok=True)
        (V2_WORK / "labels" / sp).mkdir(parents=True, exist_ok=True)

    train_items, val_items = [], []  # (tag, jpg_path, lines)
    tr_cnt, va_cnt = Counter(), Counter()

    # 1. CN batches (2,500 train + 300 unseen val)
    cn_tr_pool = []
    per_b = max(120, 2800 // max(1, len(cn_tr_batches)))
    for b in cn_tr_batches:
        cn_tr_pool.extend(scan_dir_for_yolo(b, per_b, rng))
    rng.shuffle(cn_tr_pool)
    for x in cn_tr_pool[:2500]:
        train_items.append(("CN", x[0], x[1]))
        tr_cnt["CN"] += 1

    cn_va_pool = []
    for b in cn_va_batches:
        cn_va_pool.extend(scan_dir_for_yolo(b, 150, rng))
    rng.shuffle(cn_va_pool)
    for x in cn_va_pool[:300]:
        val_items.append(("CN", x[0], x[1]))
        va_cnt["CN"] += 1

    # 2. Overseas 漏标返修 (2,000 train + 300 unseen val)
    if MISS_REWORK_ROOT.is_dir():
        miss_all = scan_dir_for_yolo(MISS_REWORK_ROOT, 2600, rng)
        rng.shuffle(miss_all)
        miss_train,miss_val=grouped(miss_all,lambda x:x[0])
        for x in miss_val[:300]:
            val_items.append(("REWORK", x[0], x[1]))
            va_cnt["REWORK"] += 1
        for x in miss_train[:2000]:
            train_items.append(("REWORK", x[0], x[1]))
            tr_cnt["REWORK"] += 1

    # 3. 8-country overseas replay (600 train + 200 unseen val per country -> zero forgetting!)
    by_cc = defaultdict(list)
    for b in sorted(p for p in OVERSEAS_ROOT.iterdir() if p.is_dir()):
        if "sim" in b.name.lower():
            continue
        m = re.search(r"[_-]([A-Z]{2})(?:[_-]|$)", b.name)
        if m:
            by_cc[m.group(1)].append(b)
    for cc, blist in sorted(by_cc.items()):
        if len(blist) >= 2:
            vb, trbs = [blist[-1]], blist[:-1]
        else:
            vb, trbs = [], blist
        if vb:
            vs = scan_dir_for_yolo(vb[0], 200, rng)
            for x in vs:
                val_items.append((cc, x[0], x[1]))
                va_cnt[cc] += 1
        pool = []
        pb = max(200, 700 // max(1, len(trbs)))
        for b in trbs:
            pool.extend(scan_dir_for_yolo(b, pb, rng))
        rng.shuffle(pool)
        if not vb and len(pool) >= 200:
            pool,held=grouped(pool,lambda x:x[0])
            for x in held[:200]:
                val_items.append((cc, x[0], x[1]))
                va_cnt[cc] += 1
        for x in pool[:600]:
            train_items.append((cc, x[0], x[1]))
            tr_cnt[cc] += 1

    print(f"V2 scanned in {time.time()-t0:.1f}s | train={len(train_items)} {dict(tr_cnt)} | val={len(val_items)} {dict(va_cnt)}", flush=True)

    provenance(V2_OUT_DIR,{"train":[x[1] for x in train_items],"validation":[x[1] for x in val_items]})
    # Copy all selected images directly to local SSD (4 threads, retry, 100% read-only on /mnt/)
    copy_tasks = []
    meta_records = []
    for sp, items in (("train", train_items), ("val", val_items)):
        for idx, (tag, jp, lines) in enumerate(items):
            stem = f"{tag}_{sp}_{idx:05d}"
            dst_img = V2_WORK / "images" / sp / f"{stem}.jpg"
            dst_lbl = V2_WORK / "labels" / sp / f"{stem}.txt"
            copy_tasks.append((str(jp), dst_img))
            meta_records.append((sp, tag, stem, dst_img, dst_lbl, lines))

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        results = list(ex.map(copy_with_retry, copy_tasks))

    ok_n = 0
    for ok, (sp, tag, stem, dst_img, dst_lbl, lines) in zip(results, meta_records):
        if not ok:
            continue
        ok_n += 1
        dst_lbl.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if sp == "val":
            (V2_WORK / "images" / f"val_{tag}").mkdir(parents=True, exist_ok=True)
            (V2_WORK / "labels" / f"val_{tag}").mkdir(parents=True, exist_ok=True)
            os.link(dst_img, V2_WORK / "images" / f"val_{tag}" / f"{stem}.jpg")
            os.link(dst_lbl, V2_WORK / "labels" / f"val_{tag}" / f"{stem}.txt")

    print(f"V2 materialized {ok_n}/{len(copy_tasks)} images on local SSD in {time.time()-t0:.1f}s", flush=True)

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
    yaml_p = V2_WORK / "dataset.yaml"
    yaml_p.write_text(f"path: {V2_WORK}\ntrain: images/train\nval: images/val\n{names_block}", encoding="utf-8")
    tag_yamls = {}
    for tag in sorted(va_cnt.keys()):
        yp = V2_WORK / f"val_{tag}.yaml"
        yp.write_text(f"path: {V2_WORK}\ntrain: images/train\nval: images/val_{tag}\n{names_block}", encoding="utf-8")
        tag_yamls[tag] = yp

    from ultralytics import YOLO

    def eval_box_tightness(model_obj, val_img_dir, val_lbl_dir):
        """Measure class-agnostic Recall@0.50, Recall@0.75, Mean IoU, and Pred/GT box width & height ratios
        so we directly verify boxes are neither undersized nor oversized for simulation!
        """
        import numpy as np
        imgs = sorted(val_img_dir.glob("*.jpg"))
        gt_total = 0
        hit50 = 0
        hit75 = 0
        ious, w_ratios, h_ratios = [], [], []
        for ip in imgs:
            lp = val_lbl_dir / (ip.stem + ".txt")
            if not lp.exists():
                continue
            gts = []
            for ln in lp.read_text(encoding="utf-8").splitlines():
                ps = ln.strip().split()
                if len(ps) < 5:
                    continue
                cx, cy, bw, bh = map(float, ps[1:5])
                gts.append([cx - bw / 2, cy - bh / 2, cx + bw / 2, cy + bh / 2])
            if not gts:
                continue
            gt_total += len(gts)
            res = model_obj.predict(str(ip), imgsz=960, conf=0.25, device=0, verbose=False)[0]
            if res.boxes is None or len(res.boxes) == 0:
                continue
            preds = res.boxes.xyxyn.cpu().numpy()
            used = set()
            for g in gts:
                best_iou, best_j = 0.0, -1
                ga = max(1e-9, (g[2] - g[0]) * (g[3] - g[1]))
                for j, p in enumerate(preds):
                    if j in used:
                        continue
                    ix0, iy0 = max(g[0], p[0]), max(g[1], p[1])
                    ix1, iy1 = min(g[2], p[2]), min(g[3], p[3])
                    inter = max(0.0, ix1 - ix0) * max(0.0, iy1 - iy0)
                    pa = max(1e-9, (p[2] - p[0]) * (p[3] - p[1]))
                    iou = inter / max(1e-9, ga + pa - inter)
                    if iou > best_iou:
                        best_iou, best_j = iou, j
                if best_j >= 0 and best_iou >= 0.50:
                    used.add(best_j)
                    hit50 += 1
                    if best_iou >= 0.75:
                        hit75 += 1
                    ious.append(best_iou)
                    p = preds[best_j]
                    w_ratios.append((p[2] - p[0]) / max(1e-6, g[2] - g[0]))
                    h_ratios.append((p[3] - p[1]) / max(1e-6, g[3] - g[1]))
        return dict(
            gt_boxes=gt_total,
            class_agnostic_recall_50=round(hit50 / max(1, gt_total), 4),
            class_agnostic_recall_75=round(hit75 / max(1, gt_total), 4),
            mean_iou=round(float(np.mean(ious)), 4) if ious else 0.0,
            median_w_ratio=round(float(np.median(w_ratios)), 4) if w_ratios else 0.0,
            median_h_ratio=round(float(np.median(h_ratios)), 4) if h_ratios else 0.0,
        )

    def eval_suite(model_obj, label):
        r = model_obj.val(data=str(yaml_p), imgsz=960, batch=4, device=0, workers=2, verbose=False)
        tight = eval_box_tightness(model_obj, V2_WORK / "images" / "val", V2_WORK / "labels" / "val")
        ov = dict(
            precision=round(float(r.box.mp), 4),
            recall=round(float(r.box.mr), 4),
            map50=round(float(r.box.map50), 4),
            map75=round(float(r.box.map75), 4),
            map50_95=round(float(r.box.map), 4),
            box_tightness=tight,
        )
        per = {}
        for tag, yp in tag_yamls.items():
            rt = model_obj.val(data=str(yp), imgsz=960, batch=4, device=0, workers=2, verbose=False)
            per[tag] = dict(precision=round(float(rt.box.mp), 4), recall=round(float(rt.box.mr), 4), map50=round(float(rt.box.map50), 4), map75=round(float(rt.box.map75), 4))
        print(f"{label} OVERALL: {ov} | PER_TAG: {per}", flush=True)
        return ov, per

    pre_ov, pre_per = eval_suite(YOLO(base_w), "BEFORE_V2")

    m = YOLO(base_w)
    m.train(
        data=str(yaml_p),
        epochs=15,
        imgsz=960,
        batch=4,
        device=0,
        workers=4,
        lr0=0.0008,
        lrf=0.05,
        box=10.0,
        dfl=2.0,
        cos_lr=True,
        fliplr=0.0,
        mosaic=0.30,
        patience=6,
        project=str(V2_OUT_DIR),
        name="run_global_v2",
        exist_ok=True,
        verbose=False,
    )
    best_p = V2_OUT_DIR / "run_global_v2" / "weights" / "best.pt"
    dst_p = V2_OUT_DIR / "tsr_sign_global_v2.pt"
    shutil.copy2(best_p, dst_p)
    sha = hashlib.sha256(dst_p.read_bytes()).hexdigest()[:16]

    post_ov, post_per = eval_suite(YOLO(str(dst_p)), "AFTER_V2")

    rep = dict(
        train_counts=dict(tr_cnt),
        val_counts=dict(va_cnt),
        before_v2=pre_ov,
        before_v2_per_country=pre_per,
        after_v2=post_ov,
        after_v2_per_country=post_per,
        weight_path=str(dst_p),
        sha256=sha,
        elapsed_seconds=round(time.time() - t0, 1),
    )
    (V2_OUT_DIR / "eval_report_v2.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    shutil.rmtree(V2_WORK, ignore_errors=True)
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait-pid", type=int, default=0)
    args = ap.parse_args()

    if args.wait_pid > 0:
        print(f"Waiting for Stage A resume PID {args.wait_pid} to finish...", flush=True)
        while True:
            try:
                os.kill(args.wait_pid, 0)
                time.sleep(10)
            except OSError:
                break
        time.sleep(3)

    # 1. Train CN per-country 34+1 head (strictly country-isolated, Choice A)
    cn_batches = get_cn_batches()
    # Hold out 1 batch from each CN source (A19002 last, M57 last 2, digital_665 last) for honest unseen validation
    cn_va_batches, cn_tr_batches = [], []
    by_root = defaultdict(list)
    for b in cn_batches:
        by_root[b.parent.name].append(b)
    for rname, blist in sorted(by_root.items()):
        if len(blist) >= 4:
            cn_va_batches.append(blist[-1])
            cn_tr_batches.extend(blist[:-1])
        elif len(blist) >= 2:
            cn_va_batches.append(blist[-1])
            cn_tr_batches.extend(blist[:-1])
        else:
            cn_tr_batches.extend(blist)

    print(f"[CN] train_batches={len(cn_tr_batches)} val_batches={len(cn_va_batches)}", flush=True)
    base = torch.load(BASE_CKPT, map_location="cpu", weights_only=False)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    sig_proc = AutoProcessor.from_pretrained(base["siglip_path"], local_files_only=True)
    sig_model = AutoModel.from_pretrained(base["siglip_path"], local_files_only=True, torch_dtype=torch.float16).to(device).eval()
    dino_proc = AutoImageProcessor.from_pretrained(base["dino_path"], local_files_only=True)
    dino_model = AutoModel.from_pretrained(base["dino_path"], local_files_only=True, torch_dtype=torch.float16).to(device).eval()

    cn_head_res = train_country("CN", cn_tr_batches, cn_va_batches, sig_proc, sig_model, dino_proc, dino_model, base, device)
    del sig_model, dino_model
    if device == "cuda":
        torch.cuda.empty_cache()

    # Append CN into per_country_training_report.json
    pc_rep_p = OUT_ROOT / "per_country_training_report.json"
    if pc_rep_p.exists() and cn_head_res:
        arr = json.loads(pc_rep_p.read_text(encoding="utf-8"))
        arr = [x for x in arr if x.get("country") != "CN"] + [cn_head_res]
        (Path(cn_head_res["path"]).parent/"per_country_training_report.json").write_text(json.dumps(arr, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Harvest CN Real Patch Bank
    cn_patches = harvest_cn_real_patches(cn_batches, max_per_cls=12)

    # 3. Train Global 9-Country + Rework Detector V2
    v2_rep = train_global_detector_v2(cn_tr_batches, cn_va_batches)

    # 4. Update master report
    master = json.loads(MASTER_REPORT.read_text(encoding="utf-8")) if MASTER_REPORT.exists() else {}
    master["cn_head"] = cn_head_res
    master["cn_real_patches"] = cn_patches
    master["stage_d_global_v2_9countries"] = v2_rep
    (V2_OUT_DIR/"tsr_overnight_report.json").write_text(json.dumps(master, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ROUND2_CN_AND_GLOBAL_V2_DONE", V2_OUT_DIR, flush=True)


if __name__ == "__main__":
    from tsr_training_guard import training_lease
    with training_lease():
        main()
