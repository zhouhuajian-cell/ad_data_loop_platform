"""Production SK 28-class TSR simulation quota runner (tsr-sim-2.0.0)."""
import hashlib
import json
import os
import random
import shutil
import sys
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

TOOLS_DIR = str(Path(__file__).resolve().parent)
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)

from tsr_engine import FAMILY
from tsr_shape_guard import asset_geometry
import tsr_sim_v2 as simv2

SOURCE_JOB = "89f70c48f0f04fecb97249826d3270a2"
SIM_JOB_ID = sys.argv[1].strip() if len(sys.argv) > 1 and len(sys.argv[1].strip()) == 32 else "c0c0db38c3164140b9a37293a7b72529"
POOL_PATH = Path(f"/data/avsynth/state/clean_pools/SK_OTHER_SIM_{SOURCE_JOB[:8]}_clean.json")
LIB = Path("/data/tsr_library_v2")
OUT_ROOT = Path("/data/render/sk_tsr_sim_28x100")
SIM_DIR = OUT_ROOT / "sim"
DELIV_DIR = OUT_ROOT / "delivery_28x100"
SIM_JOB_DIR = Path(f"/data/avsynth/state/frame_screen/{SIM_JOB_ID}")

TEMPLATES = {
    "All_Restrictions_End":         ["PL/pl_road_sign_b_42.png"],
    "Ban_NoEntry":                  ["SK/prohibition_no_entry.png", "SK/prohibition_no_entry_v2.png"],
    "Ban_NoPass":                   ["SK/prohibition_no_motor_vehicles.png"],
    "Ban_Overtaking":               ["SK/prohibition_no_overtaking.png", "SK/prohibition_no_overtaking_v2.png"],
    "Ban_Stop":                     ["SK/prohibition_no_parking.png"],
    "Ban_Turn":                     ["SK/prohibition_no_u_turn.png", "SK/prohibition_no_u_turn_v3.png"],
    "Ban_TurnLeft":                 ["SK/prohibition_no_left.png", "SK/prohibition_no_left_v3.png"],
    "Ban_TurnRight":                ["SK/prohibition_no_right.png"],
    "City_Speed_Limit":             ["SK/SK_301_50_obec.png", "SK/SK_dopravn_zna_ka_is36a.png", "SK/SK_za_iatok_obce.png"],
    "Release_City_Speed_Limit":     ["SK/SK_302_50_koniec_obce.png", "SK/SK_dopravn_zna_ka_is36b.png", "SK/SK_koniec_obce.png"],
    "Expressway_Speed_Limit":       ["SK/SK_311_cesta_pre_motorov_vozidl.png", "SK/SK_332_cesta_pre_motorov_vozidl.png"],
    "Motorway_Speed_Limit":         ["SK/SK_309_dia_nica.png", "SK/SK_330_dia_nica.png"],
    "Release_Motorway_Speed_Limit": ["SK/SK_310_koniec_dia_nice.png", "SK/SK_331_koniec_dia_nice.png"],
    "Release_Ban_Overtaking":       ["PL/pl_road_sign_b_27.png"],
    "Release_Speed_Limit":          ["PL/pl_road_sign_b_34_40.png", "PL/pl_road_sign_b_34_50.png"],
    "Speed_Limit_Zone":             ["PL/pl_road_sign_b_43_30.png", "PL/pl_road_sign_b_43_40.png"],
    "Release_Speed_Limit_Zone":     ["PL/pl_road_sign_b_44_30.png", "PL/pl_road_sign_b_44_40.png"],
    "Slow_Down_Ped":                ["SK/SK_317_pe_ia_z_na.png"],
    "Release_Slow_Down_Ped":        ["SK/SK_318_koniec_pe_ej_z_ny.png", "SK/SK_316_koniec_obytnej_z_ny.png"],
    "Slow_Down_Rider":              ["AT/AT_gefahrenzeichen_11a.png"],
    "Slow_Down_Zone":               ["SK/SK_315_obytn_z_na.png"],
    "Warning_Child":                ["SK/warning_children.png", "SK/warning_children_v2.png", "SK/warning_children_v3.png"],
    "Warning_ConstructionSign":     ["SK/warning_roadwork.png", "SK/warning_roadwork_v2.png", "SK/warning_roadwork_v3.png"],
    "Warning_Sidewalk":             ["AT/AT_gefahrenzeichen_11.png"],
    "Warning_TurnLeft":             ["AT/AT_gefahrenzeichen_2b.png"],
    "Warning_TurnRight":            ["AT/AT_gefahrenzeichen_2a.png"],
    "Warning_WindingRoad":          ["AT/AT_gefahrenzeichen_2c.png", "AT/AT_gefahrenzeichen_2d.png"],
}


def atomic_json(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def write_voc_xml(xml_path, img_name, w, h, boxes):
    root = ET.Element("annotation")
    ET.SubElement(root, "filename").text = img_name
    sz = ET.SubElement(root, "size")
    ET.SubElement(sz, "width").text = str(int(w))
    ET.SubElement(sz, "height").text = str(int(h))
    ET.SubElement(sz, "depth").text = "3"
    for lbl, box in boxes:
        obj = ET.SubElement(root, "object")
        ET.SubElement(obj, "name").text = str(lbl)
        ET.SubElement(obj, "difficult").text = "0"
        bb = ET.SubElement(obj, "bndbox")
        ET.SubElement(bb, "xmin").text = str(int(round(box[0])))
        ET.SubElement(bb, "ymin").text = str(int(round(box[1])))
        ET.SubElement(bb, "xmax").text = str(int(round(box[2])))
        ET.SubElement(bb, "ymax").text = str(int(round(box[3])))
    ET.ElementTree(root).write(str(xml_path), encoding="utf-8", xml_declaration=True)


def main():
    if os.path.isdir("/opt/ue5_synth/.venvs/sd_pkgs"):
        simv2.SD_PKGS_DIR = "/opt/ue5_synth/.venvs/sd_pkgs"

    if SIM_DIR.exists():
        shutil.rmtree(SIM_DIR)
    if DELIV_DIR.exists():
        shutil.rmtree(DELIV_DIR)
    SIM_DIR.mkdir(parents=True, exist_ok=True)
    DELIV_DIR.mkdir(parents=True, exist_ok=True)

    src_dir = Path(f"/data/avsynth/state/frame_screen/{SOURCE_JOB}")
    src_status = json.loads((src_dir / "status.json").read_text(encoding="utf-8"))
    src_rows = json.loads((src_dir / "rows.json").read_text(encoding="utf-8"))
    target_classes = [c for c in src_status["config"]["labels"] if c != "OTHER"]

    real_by_cls = defaultdict(list)
    for r in src_rows:
        seen_c = set()
        for h in r.get("hits") or []:
            lbl = h.get("label")
            if lbl in target_classes and lbl not in seen_c:
                seen_c.add(lbl)
                real_by_cls[lbl].append((float(h.get("score", 0)), r))
    for lbl in real_by_cls:
        real_by_cls[lbl].sort(key=lambda x: -x[0])

    shortfall = {c: max(0, 100 - min(100, len(real_by_cls.get(c, [])))) for c in target_classes}
    need_classes = [c for c, g in shortfall.items() if g > 0]

    assets_by_cls = {}
    for cls in need_classes:
        items = []
        for rel in TEMPLATES[cls]:
            p = LIB / rel
            if not p.is_file():
                continue
            sh, _ = asset_geometry(str(p))
            if not sh or sh not in FAMILY:
                continue
            im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
            if im is None or im.ndim != 3 or im.shape[2] != 4:
                continue
            items.append((rel, sh, FAMILY[sh], im))
        assert items, f"Missing templates for {cls}"
        assets_by_cls[cls] = items

    pool = json.loads(POOL_PATH.read_text(encoding="utf-8"))["items"]
    random.Random(20261226).shuffle(pool)
    buckets = defaultdict(list)
    for s in pool:
        fam = FAMILY.get(
            s["shape"],
            "circle" if s["shape"] == "circle" else ("triangle_up" if s["shape"] == "triangle" else "rect_or_square"),
        )
        buckets[fam].append(s)

    print(f"Starting {simv2.VERSION} (Clean2D + selective SD1.5) for {len(need_classes)} shortfall classes", flush=True)
    refiner = simv2.SDRefiner()
    print("SD1.5 Inpaint refiner ready on CUDA.", flush=True)

    sim_cfg = dict(
        group=src_status["config"]["group"],
        group_name=src_status["config"]["group_name"],
        mode="object",
        project="",
        directory=str(SIM_DIR),
        directories=[str(SIM_DIR)],
        source_root=str(SIM_DIR),
        source_roots=[str(SIM_DIR)],
        policy=simv2.VERSION,
        labels=need_classes,
        goals={c: shortfall[c] for c in need_classes},
        target="",
        condition="",
        exclude="",
        task_name=f"SK 28类缺口自动仿真补齐（{simv2.VERSION} · Clean2D+SD1.5）",
        limit=0,
        stride=1,
        per_second=False,
        confidence=0.35,
        similarity=0.72,
        reuse_tags=False,
        expand=False,
        incremental=False,
        source_format="image",
        selected_2m=True,
        source_files=sum(shortfall.values()),
    )
    SIM_JOB_DIR.mkdir(parents=True, exist_ok=True)
    atomic_json(SIM_JOB_DIR / "config.json", sim_cfg)
    atomic_json(SIM_JOB_DIR / "approved.json", [])
    atomic_json(SIM_JOB_DIR / "excluded.json", [])
    atomic_json(SIM_JOB_DIR / "rows.json", [])

    t_start = time.time()
    sim_rows = []
    sim_counts = Counter()
    attempts = 0
    rejects = Counter()
    used_sha = set()
    sd_refined_n = 0

    def flush_status(state="running", finish_reason=None):
        elapsed = time.time() - t_start
        rows_sorted = sorted(sim_rows, key=lambda r: -r["score"])
        atomic_json(SIM_JOB_DIR / "rows.json", rows_sorted)
        st = dict(
            id=SIM_JOB_ID,
            created=t_start,
            state=state,
            pid=os.getpid(),
            scanned=attempts,
            matched=len(sim_rows),
            published=len(sim_rows),
            unreadable=0,
            duplicates=0,
            confirmed=0,
            excluded=0,
            candidate_counts={c: sim_counts[c] for c in need_classes},
            label_counts={c: sim_counts[c] for c in need_classes if sim_counts[c] > 0},
            fps=round(attempts / max(elapsed, 0.1), 2),
            scan_seconds=round(elapsed, 2),
            elapsed_seconds=round(elapsed, 2),
            config=sim_cfg,
        )
        if finish_reason:
            st["finish_reason"] = finish_reason
        atomic_json(SIM_JOB_DIR / "status.json", st)

    flush_status("running")

    for cls in sorted(need_classes, key=lambda c: -shortfall[c]):
        need = shortfall[cls]
        tpl_list = assets_by_cls[cls]
        fam = tpl_list[0][2]
        use_sd = cls not in simv2.TEXT_SIGN_CLASSES
        cls_dir = SIM_DIR / cls
        cls_dir.mkdir(parents=True, exist_ok=True)

        cand_slots = [s for s in buckets[fam] if s["sha256"] not in used_sha]
        if fam == "rect_or_square":
            ah, aw = tpl_list[0][3].shape[:2]
            target_ar = aw / float(ah)
            cand_slots.sort(
                key=lambda s: abs(np.log(((s["box"][2] - s["box"][0]) / max(1.0, s["box"][3] - s["box"][1])) / target_ar))
            )

        got = 0
        for slot in cand_slots:
            if got >= need:
                break
            attempts += 1
            rel, sh, tfam, raw_bgra = tpl_list[got % len(tpl_list)]
            img = cv2.imread(slot["path"])
            if img is None:
                continue
            res, reason = simv2.clean_2d_render(img, slot["box"], tfam, raw_bgra)
            if res is None:
                rejects[reason] += 1
                continue
            out_bgr, new_box, mask_full, geom_iou, mask_iou = res
            if use_sd:
                out_bgr = refiner.refine(out_bgr, mask_full, new_box, strength=0.19, seed=20261226 + got)
                sd_refined_n += 1
            from tsr35_surface import finish_direct
            out_bgr,surface_version=finish_direct(img,out_bgr,slot["box"],new_box,raw_bgra,sh)
            used_sha.add(slot["sha256"])
            got += 1
            sim_counts[cls] += 1
            stem = f"tsr2_{cls}_{got:03d}_{slot['sha256'][:8]}"
            jpg_path = cls_dir / f"{stem}.jpg"
            xml_path = cls_dir / f"{stem}.xml"
            cv2.imwrite(str(jpg_path), out_bgr, [cv2.IMWRITE_JPEG_QUALITY, 95])
            H, W = out_bgr.shape[:2]
            write_voc_xml(xml_path, jpg_path.name, W, H, [(cls, new_box)])
            sha = hashlib.sha256(jpg_path.read_bytes()).hexdigest()
            score = round(min(0.99, max(0.75, 0.5 * mask_iou + 0.5 * geom_iou)), 5)
            sim_rows.append(dict(
                path=str(jpg_path),
                asset_id=None,
                sha256=sha,
                ext="jpg",
                width=W,
                height=H,
                hits=[dict(
                    label=cls,
                    score=score,
                    detection=round(geom_iou, 4),
                    box=new_box,
                    renderer=surface_version or simv2.VERSION,
                    source=f"{simv2.VERSION}+sd15" if use_sd else f"{simv2.VERSION}+clean2d",
                    tsr_class=cls,
                    priority=True,
                    expanded=False,
                    sim_template=rel,
                    mask_iou=round(mask_iou, 4),
                )],
                score=score,
            ))
        flush_status("running")
        mode_tag = "Clean2D+SD1.5" if use_sd else "Clean2D"
        print(f"  [{cls:28s}] ({fam:14s}, {mode_tag:13s}) sim={got:3d}/{need:3d} (total={len(sim_rows)}/{sum(shortfall.values())})", flush=True)

    flush_status("review", finish_reason="goal" if len(sim_rows) >= sum(shortfall.values()) else "exhausted")

    delivery_summary = {}
    total_real, total_sim = 0, 0
    for cls in target_classes:
        out_cls_dir = DELIV_DIR / f"20261226_LYNK01_SK_2M_TLTS_{cls}_100"
        out_cls_dir.mkdir(parents=True, exist_ok=True)
        n_real = 0
        for _, r in real_by_cls.get(cls, []):
            if n_real >= 100:
                break
            src_p = Path(r["path"])
            if not src_p.is_file():
                continue
            dst_stem = f"real_{n_real+1:03d}_{src_p.stem}"
            dst_jpg, dst_xml = out_cls_dir / f"{dst_stem}.jpg", out_cls_dir / f"{dst_stem}.xml"
            shutil.copy2(src_p, dst_jpg)
            boxes = [(h["label"], h["box"]) for h in r["hits"] if h["label"] in target_classes]
            write_voc_xml(dst_xml, dst_jpg.name, r.get("width", 1920), r.get("height", 1080), boxes)
            n_real += 1
        n_sim = 0
        sim_cls_dir = SIM_DIR / cls
        if sim_cls_dir.is_dir():
            for jpg in sorted(sim_cls_dir.glob("*.jpg")):
                if n_real + n_sim >= 100:
                    break
                shutil.copy2(jpg, out_cls_dir / jpg.name)
                xml = jpg.with_suffix(".xml")
                if xml.is_file():
                    shutil.copy2(xml, out_cls_dir / xml.name)
                n_sim += 1
        delivery_summary[cls] = dict(real=n_real, sim=n_sim, total=n_real + n_sim)
        total_real += n_real
        total_sim += n_sim

    report = dict(
        version=simv2.VERSION,
        base_engine=simv2.BASE_ENGINE,
        sd_refined=sd_refined_n,
        sim_job_id=SIM_JOB_ID,
        source_job_id=SOURCE_JOB,
        delivery_dir=str(DELIV_DIR),
        full_100_classes=sum(1 for v in delivery_summary.values() if v["total"] >= 100),
        total_real=total_real,
        total_sim=total_sim,
        total_delivered=total_real + total_sim,
        attempts=attempts,
        rejects=dict(rejects),
        elapsed_seconds=round(time.time() - t_start, 1),
        per_class=delivery_summary,
    )
    atomic_json(OUT_ROOT / "delivery_report.json", report)
    print(f"TSR-SIM-2.0.0 DONE! full_100={report['full_100_classes']}/28 total={report['total_delivered']} (real={total_real}, sim={total_sim}, sd_refined={sd_refined_n}) elapsed={report['elapsed_seconds']}s", flush=True)


if __name__ == "__main__":
    main()
