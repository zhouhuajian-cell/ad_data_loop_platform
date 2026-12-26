"""Per-Country TSR Fine-Grained Classifier Trainer (100% READ-ONLY on SMB share).

Trains one dedicated lightweight (~5 MB) 3-head classifier per 2-letter ISO country code
(e.g. AT, BR, CZ, DE, ID, RU, SK, TH) on top of the shared frozen SigLIP-SO400M + DINOv2-Small backbone.
Strictly holds out unseen real batches per country for honest P/R validation.
"""
if __package__:
    from .tsr_geometry import bounds as sign_bounds
else:
    from tsr_geometry import bounds as sign_bounds
import argparse
import hashlib
import json
import os
import random
import re
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
import io
import torch
import torch.nn as nn
import torch.nn.functional as F
from transformers import AutoImageProcessor, AutoModel, AutoProcessor

ROOT = Path("/mnt/done_data_new/05_tlts/TLTS_overseas/ocr_overseas_label_done")
OUT_ROOT = Path("/data/models/tsr_heads")
BASE_CKPT = Path("/data/models/sk_tsr_v3/sk_tsr_v3.pt")


def _traffic_reduce_subtype(attrib):
    """Read both GT and historical simulation dialects without picking a conflicting label."""
    fields = ("trafficReduceSubType", "TrafficReduceSubType", "trafficReduceSubtype",
              "TrafficReduceSubtype", "TrafficReduceType", "trafficReduceType",
              "LimitTypeOverseasTrafficReduce", "limitTypeOverseasTrafficReduce")
    values = set()
    for field in fields + ("secondAttribute", "subType"):
        raw = (attrib.get(field) or "").strip().upper()
        value = re.sub(r"[-_\s]", "", raw)
        if value in ("", "UNKNOWN", "NONE", "NO"):
            continue
        if "RESIDENTIAL" in value:
            value = "RESIDENTIAL"
        elif "PEDESTRIAN" in value or "CHILD" in value:
            value = "PEDESTRIAN"
        elif "NONMOTOR" in value or "BICYCLE" in value:
            value = "NONMOTOR"
        elif field not in fields and value != "OTHER":
            # Generic attributes may describe a different level of the GT hierarchy.
            continue
        values.add(value)
    if len(values) > 1:
        raise ValueError("Conflicting TrafficReduce subtypes: " + ", ".join(sorted(values)))
    return next(iter(values), "")


def map_xml_object_to_class(attrib):
    """Map company XML TrafficSign/Object attributes to the official 35-class network labels
    (34 target classes + 'Other'), aligned 1:1 with 海外标识牌需求明细.
    """
    fa = (attrib.get("firstAttribute") or "").strip().upper()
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
            subtype = _traffic_reduce_subtype(attrib) or all_vals
            if "RESIDENTIAL" in subtype:
                return "E_SIGN_RESIDENTIAL_ZONE_END" if is_rel else "E_SIGN_RESIDENTIAL_ZONE_START"
            if "PEDESTRIAN" in subtype or "CHILD" in subtype:
                return "E_SIGN_PEDESTRIAN_ZONE_END" if is_rel else "E_SIGN_PEDESTRIAN_ZONE_START"
            if "NONMOTOR" in subtype or "BICYCLE" in subtype:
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

    if fa in ("BAN", "PROHIBITION", "PROHIBIT"):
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


def augment_road_crop(crop, rng):
    """Train-only realistic road degradation (brightness/backlit, slight tilt, blur, JPEG). Never flips horizontally!"""
    im = crop
    if rng.random() < 0.75:
        im = ImageEnhance.Brightness(im).enhance(rng.uniform(0.65, 1.38))
    if rng.random() < 0.65:
        im = ImageEnhance.Contrast(im).enhance(rng.uniform(0.72, 1.32))
    if rng.random() < 0.50:
        im = ImageEnhance.Color(im).enhance(rng.uniform(0.78, 1.25))
    if rng.random() < 0.45:
        im = im.rotate(rng.uniform(-6.0, 6.0), resample=Image.BILINEAR, expand=False)
    if rng.random() < 0.35:
        im = im.filter(ImageFilter.GaussianBlur(radius=rng.uniform(0.3, 1.1)))
    if rng.random() < 0.35:
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=rng.randint(45, 82))
        buf.seek(0)
        im = Image.open(buf).convert("RGB")
    return im


class ResidualMLP(nn.Module):
    def __init__(self, d_in, n_cls):
        super().__init__()
        self.proj = nn.Sequential(nn.Linear(d_in, 512), nn.LayerNorm(512), nn.GELU(), nn.Dropout(0.25))
        self.cls = nn.Linear(512, n_cls)
        self.skip = nn.Linear(d_in, n_cls)
    def forward(self, x):
        return self.cls(self.proj(x)) + self.skip(x)


class CosineHead(nn.Module):
    def __init__(self, d_in, n_cls, scale=18.0):
        super().__init__()
        self.w = nn.Parameter(torch.randn(n_cls, d_in) * 0.02)
        self.b = nn.Parameter(torch.zeros(n_cls))
        self.scale = scale
    def forward(self, x):
        return self.scale * (x @ F.normalize(self.w, dim=-1).T) + self.b


def collect_crops_from_batches(batch_dirs, max_per_cls=300, max_other=900, rng=None):
    by_cls = defaultdict(list)
    for b in batch_dirs:
        xmls = sorted(b.rglob("*.xml"))
        rng.shuffle(xmls)
        for xp in xmls:
            jp = xp.with_suffix(".jpg")
            if not jp.is_file():
                continue
            try:
                root = ET.parse(xp).getroot()
                objs = root.findall(".//TrafficSign/Object")
                if not objs:
                    continue
                for o in objs:
                    if (o.get("labelType", "").strip().upper() != "POS"
                            or o.get("isVirtualScene", "false").strip().lower() != "false"):
                        continue
                    cls = map_xml_object_to_class(o.attrib)
                    cap = max_other if cls == "Other" else max_per_cls
                    if len(by_cls[cls]) >= cap:
                        continue
                    try:
                        x0, y0, x1, y1 = sign_bounds(o.attrib)
                    except (ValueError, KeyError):
                        continue
                    if x1 - x0 < 18 or y1 - y0 < 18:
                        continue
                    by_cls[cls].append((str(jp), [x0, y0, x1, y1]))
            except (ET.ParseError, OSError):
                continue
    return by_cls


def extract_features(items, sig_proc, sig_model, dino_proc, dino_model, device, rng=None):
    """Extract fused SigLIP-SO400M + DINOv2-Small features.
    Each item is (jpg_path, box, y_id, n_aug) where n_aug=0 for raw/val and >0 for train-only tail augmentation.
    """
    feats, ys = [], []
    batch_crops, batch_y = [], []

    def flush():
        if not batch_crops:
            return
        inp1 = sig_proc(images=batch_crops, return_tensors="pt").to(device)
        inp1["pixel_values"] = inp1["pixel_values"].to(torch.float16)
        inp2 = dino_proc(images=batch_crops, return_tensors="pt").to(device)
        inp2["pixel_values"] = inp2["pixel_values"].to(torch.float16)
        with torch.inference_mode():
            v1 = F.normalize(sig_model.get_image_features(**inp1).float(), dim=-1)
            out2 = dino_model(**inp2).last_hidden_state
            v2 = F.normalize(torch.cat([out2[:, 0], out2[:, 1:].mean(dim=1)], dim=1).float(), dim=-1)
            X = F.normalize(torch.cat([v1 * 0.75, v2 * 0.66], dim=1), dim=-1)
            feats.append(X.cpu())
            ys.extend(batch_y)
        batch_crops.clear()
        batch_y.clear()

    for jp, (x0, y0, x1, y1), y, n_aug in items:
        try:
            with Image.open(jp) as im:
                im = im.convert("RGB")
                W, H = im.size
                pad = max(x1 - x0, y1 - y0) * 0.14
                crop = im.crop((max(0, int(x0 - pad)), max(0, int(y0 - pad)), min(W, int(x1 + pad)), min(H, int(y1 + pad))))
                batch_crops.append(crop)
                batch_y.append(y)
                if len(batch_crops) >= 8:
                    flush()
                if n_aug > 0 and rng is not None:
                    for _ in range(n_aug):
                        batch_crops.append(augment_road_crop(crop, rng))
                        batch_y.append(y)
                        if len(batch_crops) >= 8:
                            flush()
        except (OSError,ValueError):
            continue
    flush()
    if not feats:
        return torch.zeros((0, 1)), torch.zeros((0,), dtype=torch.long)
    return torch.cat(feats, dim=0), torch.tensor(ys, dtype=torch.long)


def train_country(cc, train_batches, val_batches, sig_proc, sig_model, dino_proc, dino_model, base_meta, device):
    rng = random.Random(20261226)
    t0 = time.time()
    # Full-scale overnight sampling: up to 600 real crops/class + 2,500 hard OTHER negatives!
    tr_map = collect_crops_from_batches(train_batches, max_per_cls=600, max_other=2500, rng=rng)
    va_map = collect_crops_from_batches(val_batches, max_per_cls=120, max_other=400, rng=rng) if val_batches else {}

    from tsr_training_guard import grouped, provenance, run_dir
    if not va_map:
        train,valid=grouped([(label,pair) for label,items in tr_map.items() for pair in items],lambda x:x[1][0])
        tr_map,va_map=defaultdict(list),defaultdict(list)
        for label,pair in train:
            tr_map[label].append(pair)
        for label,pair in valid:
            va_map[label].append(pair)
    # Keep classes with >= 3 train samples
    valid_labels = sorted(c for c, v in tr_map.items() if c != "Other" and len(v) >= 3)
    if "Other" in tr_map and len(tr_map["Other"]) >= 10:
        valid_labels.append("Other")
    if len(valid_labels) < 3:
        print(f"[{cc}] Skipped: too few classes ({len(valid_labels)})", flush=True)
        return None

    lbl2id = {c: i for i, c in enumerate(valid_labels)}
    tr_items, va_items = [], []
    raw_train_counts = {}
    for c in valid_labels:
        tr_list = list(tr_map[c])
        va_list = list(va_map.get(c, []))
        raw_train_counts[c] = len(tr_list)
        # Train-only realistic road-degradation augmentation for rare tail classes (< 80 samples, capped at 5x)
        n_aug = 0
        if c != "Other" and 0 < len(tr_list) < 80:
            n_aug = min(5, max(1, (80 - len(tr_list)) // max(1, len(tr_list))))
        for jp, box in tr_list:
            tr_items.append((jp, box, lbl2id[c], n_aug))
        for jp, box in va_list:
            va_items.append((jp, box, lbl2id[c], 0))

    cal_items,va_items=grouped(va_items,lambda x:x[0],.5)
    out_dir=run_dir(OUT_ROOT/cc)
    provenance(out_dir,{key:[x[0] for x in values] for key,values in
                        (("train",tr_items),("calibration",cal_items),("validation",va_items))})
    X_cal,y_cal=extract_features(cal_items,sig_proc,sig_model,dino_proc,dino_model,device,rng=None)
    X_tr, y_tr = extract_features(tr_items, sig_proc, sig_model, dino_proc, dino_model, device, rng=rng)
    X_va, y_va = extract_features(va_items, sig_proc, sig_model, dino_proc, dino_model, device, rng=None)
    d_in, n_cls = X_tr.shape[1], len(valid_labels)

    X_tr_g, y_tr_g = X_tr.to(device), y_tr.to(device)
    X_va_g, y_va_g = X_va.to(device), y_va.to(device)

    # Compute L2-normalized class prototypes
    protos = torch.zeros((n_cls, d_in), device=device)
    for i in range(n_cls):
        m = y_tr_g == i
        if m.any():
            protos[i] = F.normalize(X_tr_g[m].mean(dim=0), dim=-1)

    # Inverse-sqrt class weights to protect rare classes
    cnts = torch.bincount(y_tr_g, minlength=n_cls).float().clamp(min=1.0)
    cls_w = (cnts.max() / cnts).sqrt().clamp(max=4.0).to(device)

    m1 = ResidualMLP(d_in, n_cls).to(device)
    m2 = CosineHead(d_in, n_cls).to(device)
    opt = torch.optim.AdamW(list(m1.parameters()) + list(m2.parameters()), lr=2.5e-3, weight_decay=2e-2)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=100)

    for ep in range(100):
        m1.train(); m2.train()
        opt.zero_grad()
        l1 = F.cross_entropy(m1(X_tr_g), y_tr_g, weight=cls_w, label_smoothing=0.04)
        l2 = F.cross_entropy(m2(X_tr_g), y_tr_g, weight=cls_w, label_smoothing=0.04)
        (l1 + l2).backward()
        opt.step()
        sched.step()

    m1.eval(); m2.eval()
    with torch.inference_mode():
        val_logits = 0.48 * m1(X_va_g) + 0.37 * m2(X_va_g) + 0.15 * (X_va_g @ protos.T) * 14.0
        xc=X_cal.to(device)
        cal_logits=.48*m1(xc)+.37*m2(xc)+.15*(xc@protos.T)*14
        # Fit on separate source groups. Never tune the operating point on validation.
        best_t, best_nll = 1.0, 1e9
        for t in np.linspace(0.45, 1.4, 20):
            nll = float(F.cross_entropy(cal_logits / t, y_cal.to(device)))
            if nll < best_nll:
                best_nll, best_t = nll, float(t)
        probs = (val_logits / best_t).softmax(dim=1).cpu().numpy()
        preds = probs.argmax(axis=1)
        confs = probs.max(axis=1)
        y_np = y_va.numpy()
        top1 = float((preds == y_np).mean()) if len(y_np) else 0.0
        hi = confs >= 0.70
        hi_prec = float((preds[hi] == y_np[hi]).mean()) if hi.any() else 0.0

        # Per-class P / R / F1 breakdown on unseen real validation
        per_class = {}
        f1s = []
        for idx, cname in enumerate(valid_labels):
            tp_c = int(((preds == idx) & (y_np == idx)).sum())
            fp_c = int(((preds == idx) & (y_np != idx)).sum())
            fn_c = int(((preds != idx) & (y_np == idx)).sum())
            sup = tp_c + fn_c
            if sup == 0 and fp_c == 0:
                continue
            p_c = tp_c / (tp_c + fp_c) if (tp_c + fp_c) > 0 else 0.0
            r_c = tp_c / sup if sup > 0 else 0.0
            f1_c = 2 * p_c * r_c / (p_c + r_c) if (p_c + r_c) > 0 else 0.0
            per_class[cname] = dict(precision=round(p_c, 4), recall=round(r_c, 4), f1=round(f1_c, 4), support=sup)
            if sup > 0 and cname != "Other":
                f1s.append(f1_c)
        macro_f1 = float(np.mean(f1s)) if f1s else 0.0

    out_p = out_dir / "head_v1.pt"
    metrics_obj = dict(
        val_samples=len(y_np),
        train_raw=int(sum(raw_train_counts.values())),
        train_with_aug=int(len(y_tr)),
        top1=round(top1, 4),
        macro_f1=round(macro_f1, 4),
        hi_conf_precision=round(hi_prec, 4),
        hi_conf_coverage=round(float(hi.mean()), 4),
        per_class=per_class,
    )
    torch.save(dict(
        version=f"{cc.lower()}-tsr-head-{out_dir.name}",
        country=cc,
        labels=valid_labels,
        d_in=d_in,
        temp=float(best_t),
        siglip_path=base_meta["siglip_path"],
        dino_path=base_meta["dino_path"],
        m1=m1.cpu().state_dict(),
        m2=m2.cpu().state_dict(),
        protos=protos.cpu().half(),
        metrics=metrics_obj,
    ), out_p)
    sha256 = hashlib.sha256(out_p.read_bytes()).hexdigest()[:16]
    print(f"[{cc}] DONE in {time.time()-t0:.1f}s | classes={n_cls} train={len(y_tr)} (raw {sum(raw_train_counts.values())}) val={len(y_np)} top1={top1:.2%} macroF1={macro_f1:.2%} hi70_P={hi_prec:.2%} -> {out_p} ({out_p.stat().st_size/1024/1024:.2f} MB, sha={sha256})", flush=True)
    return dict(country=cc, classes=n_cls, train_raw=int(sum(raw_train_counts.values())), train_with_aug=int(len(y_tr)), val=len(y_np), top1=round(top1, 4), macro_f1=round(macro_f1, 4), hi_conf_precision=round(hi_prec, 4), sha256=sha256, path=str(out_p), per_class=per_class)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wait-pid", type=int, default=0)
    ap.add_argument("--countries", default="")
    args = ap.parse_args()

    if args.wait_pid > 0:
        print(f"Waiting for Stage A PID {args.wait_pid} to finish...", flush=True)
        while True:
            try:
                os.kill(args.wait_pid, 0)
                time.sleep(5)
            except OSError:
                break
        time.sleep(3)

    base = torch.load(BASE_CKPT, map_location="cpu", weights_only=False)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    sig_proc = AutoProcessor.from_pretrained(base["siglip_path"], local_files_only=True)
    sig_model = AutoModel.from_pretrained(base["siglip_path"], local_files_only=True, torch_dtype=torch.float16).to(device).eval()
    dino_proc = AutoImageProcessor.from_pretrained(base["dino_path"], local_files_only=True)
    dino_model = AutoModel.from_pretrained(base["dino_path"], local_files_only=True, torch_dtype=torch.float16).to(device).eval()

    batches_by_cc = defaultdict(list)
    for b in sorted(p for p in ROOT.iterdir() if p.is_dir()):
        if "sim" in b.name.lower():
            continue
        m = re.search(r"[_-]([A-Z]{2})(?:[_-]|$)", b.name)
        if m:
            batches_by_cc[m.group(1)].append(b)

    target_ccs = [c.strip().upper() for c in args.countries.split(",") if c.strip()] if args.countries else sorted(batches_by_cc.keys())
    results = []
    for cc in target_ccs:
        blist = batches_by_cc.get(cc) or []
        if not blist:
            continue
        tr_b, va_b = (blist[:-1], [blist[-1]]) if len(blist) >= 2 else (blist, [])
        res = train_country(cc, tr_b, va_b, sig_proc, sig_model, dino_proc, dino_model, base, device)
        if res:
            results.append(res)
        if device == "cuda":
            torch.cuda.empty_cache()

    from tsr_training_guard import run_dir
    rep_p = run_dir(OUT_ROOT) / "per_country_training_report.json"
    rep_p.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"ALL PER-COUNTRY HEADS DONE -> {rep_p}", flush=True)


if __name__ == "__main__":
    from tsr_training_guard import training_lease
    with training_lease():
        main()
