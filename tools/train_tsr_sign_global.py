"""Fine-tune a global overseas traffic sign detector (`tsr_sign_global.pt`) from `tsr_sign.pt`.

Strictly writes to `/data/models/tsr_sign_global/` and NEVER modifies `/opt/ad_mining/tsr_sign.pt`.
Specifically boosts recall on rectangular European/overseas city-limit & zone signs.
"""
import argparse
import json
import random
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

BASE_WEIGHT = "/opt/ad_mining/tsr_sign.pt"

# Map fine-grained overseas sign names onto tsr_sign.pt's 7 coarse detector classes:
# 0: speed_limit, 1: prohibition, 2: warning, 3: mandatory, 4: guide, 5: signal, 6: crosswalk
def map_coarse_id(name):
    n = name.lower()
    if "speed" in n or "restrict" in n:
        return 0
    if "ban_" in n or "stop" in n or "no_" in n or "release_ban" in n:
        return 1
    if "warning" in n or "slow_down_rider" in n:
        return 2
    if "mandatory" in n:
        return 3
    if "sidewalk" in n or "crosswalk" in n or "ped" in n:
        return 6
    return 4  # guide / zone / rectangular panels


def prepare_yolo_dataset(xml_root, work_dir):
    xml_root = Path(xml_root)
    work_dir = Path(work_dir)
    if work_dir.exists():
        shutil.rmtree(work_dir)
    for split in ("train", "val"):
        (work_dir / "images" / split).mkdir(parents=True, exist_ok=True)
        (work_dir / "labels" / split).mkdir(parents=True, exist_ok=True)

    pairs = []
    for xml_p in sorted(xml_root.rglob("*.xml")):
        jpg_p = xml_p.with_suffix(".jpg")
        if not jpg_p.is_file():
            continue
        try:
            root = ET.parse(xml_p).getroot()
            sz = root.find("size")
            if sz is not None:
                W = float(sz.findtext("width") or 1920)
                H = float(sz.findtext("height") or 1080)
            else:
                from PIL import Image as _PIL
                with _PIL.open(jpg_p) as _im:
                    W, H = float(_im.width), float(_im.height)
            lines = []
            for obj in root.findall("object"):
                name = (obj.findtext("name") or "").strip()
                bb = obj.find("bndbox")
                if not name or bb is None:
                    continue
                x0 = max(0.0, min(W, float(bb.findtext("xmin") or 0)))
                y0 = max(0.0, min(H, float(bb.findtext("ymin") or 0)))
                x1 = max(0.0, min(W, float(bb.findtext("xmax") or 0)))
                y1 = max(0.0, min(H, float(bb.findtext("ymax") or 0)))
                if x1 - x0 < 6 or y1 - y0 < 6:
                    continue
                cid = map_coarse_id(name)
                lines.append(f"{cid} {((x0+x1)/2)/W:.6f} {((y0+y1)/2)/H:.6f} {(x1-x0)/W:.6f} {(y1-y0)/H:.6f}")
            for obj in root.findall(".//TrafficSign/Object"):
                try:
                    x0 = max(0.0, min(W, float(obj.attrib["edgePts00X"])))
                    y0 = max(0.0, min(H, float(obj.attrib["edgePts00Y"])))
                    x1 = max(0.0, min(W, float(obj.attrib["edgePts01X"])))
                    y1 = max(0.0, min(H, float(obj.attrib["edgePts01Y"])))
                    if x1 - x0 < 6 or y1 - y0 < 6:
                        continue
                    cid = map_coarse_id(obj.attrib.get("firstAttribute", "") + "_" + xml_p.parent.name)
                    lines.append(f"{cid} {((x0+x1)/2)/W:.6f} {((y0+y1)/2)/H:.6f} {(x1-x0)/W:.6f} {(y1-y0)/H:.6f}")
                except Exception:
                    continue
            if lines:
                pairs.append((jpg_p, lines))
        except Exception:
            continue

    rng = random.Random(20261226)
    rng.shuffle(pairs)
    n_val = max(100, int(len(pairs) * 0.12))
    val_set = pairs[:n_val]
    train_set = pairs[n_val:]

    for split, subset in (("train", train_set), ("val", val_set)):
        for idx, (jpg_p, lines) in enumerate(subset):
            stem = f"{split}_{idx:05d}"
            (work_dir / "images" / split / f"{stem}.jpg").symlink_to(jpg_p)
            (work_dir / "labels" / split / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    yaml_path = work_dir / "dataset.yaml"
    yaml_path.write_text(
        f"path: {work_dir}\n"
        f"train: images/train\n"
        f"val: images/val\n"
        f"names:\n"
        f"  0: speed_limit\n"
        f"  1: prohibition\n"
        f"  2: warning\n"
        f"  3: mandatory\n"
        f"  4: guide\n"
        f"  5: signal\n"
        f"  6: crosswalk\n",
        encoding="utf-8",
    )
    print(f"Prepared YOLO dataset: train={len(train_set)} val={len(val_set)} -> {yaml_path}", flush=True)
    return yaml_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml-root", default="/mnt/to_label_new/05_tlts/overseas_tsr/20261110_overseas_tsr_pre-label-2371")
    ap.add_argument("--work-dir", default="/tmp/tsr_sign_global_ds")
    ap.add_argument("--out-dir", default="/data/models/tsr_sign_global")
    ap.add_argument("--epochs", type=int, default=15)
    ap.add_argument("--imgsz", type=int, default=960)
    ap.add_argument("--batch", type=int, default=4)
    args = ap.parse_args()

    yaml_path = prepare_yolo_dataset(args.xml_root, args.work_dir)
    from ultralytics import YOLO

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    model = YOLO(BASE_WEIGHT)
    model.train(
        data=str(yaml_path),
        epochs=args.epochs,
        imgsz=args.imgsz,
        batch=args.batch,
        device=0,
        workers=4,
        lr0=0.002,
        lrf=0.05,
        fliplr=0.0,  # Never horizontal-flip directional traffic signs!
        mosaic=0.4,
        project=str(out_dir),
        name="run_v1",
        exist_ok=True,
        verbose=True,
    )
    best = out_dir / "run_v1" / "weights" / "best.pt"
    if best.is_file():
        dst = out_dir / "tsr_sign_global.pt"
        shutil.copy2(best, dst)
        print(f"TRAIN DONE -> {dst}", flush=True)


if __name__ == "__main__":
    main()
