"""Run once via python -B - on the training host."""

import hashlib
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys

RUNS = Path("/data/models/tsr_sign_global/runs")
SRC = RUNS / "v3-ro-20261226"
OUT = RUNS / "qc-square-20261229"
BASE = Path("/opt/ad_mining/tsr_sign.pt")
NAMES = "speed_limit prohibition warning mandatory guide signal crosswalk".split()
SEED = 20261229


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def partition(row, sha, excluded):
    if row["split"] != "train" or sha in excluded or "20260916" in row["path"]:
        return None
    country = row["country"]
    if country in ("DE", "CZ", "SK"):
        return "train"
    if country == "AT":
        return "val"


def crop_rect(box, margin, width, height):
    x, y, w, h = box
    side = min(width, height, round(max(w, h) * (1 + 2 * margin)))
    left = max(0, min(width - side, round(x - side / 2)))
    top = max(0, min(height - side, round(y - side / 2)))
    return left, top, side, side


def labels_in(rect, boxes):
    left, top, width, height = rect
    lines = []
    for c, x, y, w, h in boxes:
        x -= left
        y -= top
        if (
            x + w / 2 <= 0
            or y + h / 2 <= 0
            or x - w / 2 >= width
            or y - h / 2 >= height
        ):
            continue
        if min(x - w / 2, y - h / 2, width - x - w / 2, height - y - h / 2) < -0.01:
            return None  # reject partial signs
        lines.append(f"{c} {x/width:.7f} {y/height:.7f} {w/width:.7f} {h/height:.7f}")
    return lines


def prepare():
    import cv2

    cv2.setNumThreads(1)
    cfg = json.loads((SRC / "dataset.yaml").read_text())
    assert cfg["names"] == NAMES and cfg["train"] == "images/train"
    root = Path(cfg["path"])
    excluded = set()
    for panel in ("native", "external"):
        path = RUNS / "tsr-recovery-rc8-20261227/panels1" / (panel + ".jsonl")
        for line in path.open():
            row = json.loads(line)
            excluded.add(row["sha"])
            excluded.add(row.get("source_sha"))
    selected = json.loads((SRC / "sources.json").read_text())["selected"]
    rng = random.Random(SEED)
    records = {}
    for split, n in (("train", 400), ("val", 60)):
        for sub in ("images", "labels"):
            (OUT / sub / split).mkdir(parents=True)
        keys = sorted(
            k for k, v in selected.items() if partition(v, k, excluded) == split
        )
        rng.shuffle(keys)
        counts = dict(close=0, context=0, scene=0, negative=0, replay=0)
        for key in keys:
            label = root / "labels/train" / (key + ".txt")
            raw = [list(map(float, s.split())) for s in label.read_text().splitlines()]
            if not raw:
                continue
            image = root / "images/train" / (key + ".jpg")
            from PIL import Image

            with Image.open(image) as im:
                W, H = im.size
            boxes = [(int(c), x * W, y * H, w * W, h * H) for c, x, y, w, h in raw]
            guides = [
                b
                for b in boxes
                if b[0] == 4 and min(b[3:]) >= 24 and 0.72 <= b[3] / b[4] <= 1.39
            ]
            jobs = []
            if guides and counts["close"] < n:
                b = max(guides, key=lambda b: min(b[3:]))
                for kind, m in (("close", 0.35), ("context", 1.5)):
                    jobs.append((kind, crop_rect(b[1:], m, W, H)))
                # Adjacent background with zero annotated intersections.
                if counts["negative"] < n // 4:
                    for sign in (-1, 1):
                        rect = crop_rect((b[1] + sign * b[3] * 1.7, *b[2:]), 0.5, W, H)
                        if labels_in(rect, boxes) == []:
                            jobs.append(("negative", rect))
                            break
            if counts["scene"] < n:
                jobs.append(("scene", (0, 0, W, H)))
            others = [b for b in boxes if b[0] != 4 and min(b[3:]) >= 18]
            if others and counts["replay"] < n // 2:
                jobs.append(
                    (
                        "replay",
                        crop_rect(
                            rng.choice(others)[1:], rng.choice([0.35, 1.5]), W, H
                        ),
                    )
                )
            pixels = None
            for kind, rect in jobs:
                lines = labels_in(rect, boxes)
                if lines is None or (not lines and kind != "negative"):
                    continue
                if pixels is None:
                    assert digest(image) == key
                    pixels = cv2.imread(str(image))
                    assert pixels.shape[:2] == (H, W)
                x, y, w, h = rect
                patch = pixels[y : y + h, x : x + w]
                if max(w, h) > 960:
                    patch = cv2.resize(
                        patch,
                        (round(w * 960 / max(w, h)), round(h * 960 / max(w, h))),
                        interpolation=cv2.INTER_AREA,
                    )
                stem = key + "-" + kind
                if not cv2.imwrite(
                    str(OUT / "images" / split / (stem + ".jpg")),
                    patch,
                    [cv2.IMWRITE_JPEG_QUALITY, 95],
                ):
                    raise IOError(stem)
                (OUT / "labels" / split / (stem + ".txt")).write_text("\n".join(lines))
                records[key] = dict(split=split, path=selected[key]["path"])
                counts[kind] += 1
            if (
                counts["close"] >= n
                and counts["scene"] >= n
                and counts["replay"] >= n // 2
            ):
                break
        print(split, counts, flush=True)
        assert min(counts.values()) > 0
    (OUT / "sources.json").write_text(json.dumps(records))
    (OUT / "train-sha.txt").write_text(
        "".join(k + "\n" for k in sorted(records) if records[k]["split"] == "train")
    )
    cfg.update(path=str(OUT), val="images/val")
    (OUT / "dataset.yaml").write_text(json.dumps(cfg))


def main():
    OUT.mkdir()
    os.chdir(OUT)
    for (
        key
    ) in "HOME TMPDIR XDG_CACHE_HOME XDG_CONFIG_HOME YOLO_CONFIG_DIR TORCH_HOME CUDA_CACHE_PATH MPLCONFIGDIR".split():
        os.environ[key] = str(OUT)
    os.environ.update(
        YOLO_OFFLINE="true",
        YOLO_AUTOINSTALL="false",
        WANDB_MODE="disabled",
        COMET_MODE="DISABLED",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="2",
    )

    def offline(event, args):
        if event in ("socket.connect", "socket.getaddrinfo") and args[0] is not None:
            raise OSError("offline")

    sys.addaudithook(offline)
    sys.path.insert(0, str(SRC))
    from tsr_training_guard import training_lease
    import torch
    from ultralytics import YOLO, settings

    settings.update({k: False for k in settings if isinstance(settings[k], bool)})
    torch.set_num_threads(2)
    model = YOLO(str(BASE))
    assert list(model.names.values()) == NAMES
    baseline = digest(BASE)
    prepare()
    kw = dict(
        data=str(OUT / "dataset.yaml"),
        project=str(OUT),
        name="fit",
        device=0,
        epochs=6,
        imgsz=512,
        batch=4,
        workers=0,
        amp=False,
        cache=False,
        seed=SEED,
        optimizer="AdamW",
        lr0=0.00025,
        lrf=0.1,
        cos_lr=True,
        fliplr=0.0,
        mosaic=0.2,
        close_mosaic=2,
        plots=False,
        verbose=False,
        save=True,
        scale=0.25,
        translate=0.06,
    )

    def guard(obj):
        if torch.cuda.mem_get_info()[0] < 2500 * 1024**2:
            raise RuntimeError("low GPU headroom")

    model.add_callback("on_train_batch_end", guard)
    model.add_callback("on_val_start", guard)
    gpu = subprocess.check_output(
        [
            "nvidia-smi",
            "--query-gpu=utilization.gpu,memory.free",
            "--format=csv,noheader,nounits",
        ],
        text=True,
    )
    print(gpu, flush=True)
    util, free = map(int, gpu.split(","))
    if util > 5 or free < 9500:
        raise RuntimeError("GPU busy")
    with training_lease():
        torch.cuda.set_per_process_memory_fraction(0.43, 0)
        result = model.train(**kw)
    best = OUT / "best.pt"
    shutil.copyfile(OUT / "fit/weights/best.pt", best)
    assert list(YOLO(str(best)).names.values()) == NAMES
    meta = dict(
        baseline_sha256=baseline,
        sha256=digest(best),
        names=NAMES,
        params=kw,
        validation={k: float(v) for k, v in result.results_dict.items()},
        ap50=result.box.ap50.tolist(),
        peak_mib=torch.cuda.max_memory_reserved() / 2**20,
    )
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2))
    print(meta, flush=True)


if __name__ == "__main__":
    main()
