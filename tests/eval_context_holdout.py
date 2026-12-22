"""Read-only CPU replay of the spatial proposal stage, excluding VLM and delivery."""
import hashlib
import io
import json
import os
import sqlite3
import sys
from pathlib import Path

if __name__ == "__main__":
    os.environ.update(CUDA_VISIBLE_DEVICES="-1", YOLO_OFFLINE="1", HF_HUB_OFFLINE="1",
                      OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1")
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from frame_zero_shot import bind_related


def proposals(boxes, parts):
    hits = [dict(box=d[:4], detection=d[4]) for d in boxes
            if d[5] < 2 and d[4] >= .35 and min(d[2]-d[0], d[3]-d[1]) >= 16]
    direct = bind_related(hits, boxes, 1, 1, "holding")
    extra = [[*d[:5], 2] for d in parts if d[5] == 1]
    return direct, direct or bind_related(hits, boxes+extra, 1, 1, "holding")


def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--daylight",action="store_true",help="Replay the additional appearance-shift sample")
    manifest = "context_daylight.jsonl" if parser.parse_args().daylight else "context_holdout.jsonl"
    from clip_static_obstacle_worker import load_static_model
    import torch
    torch.set_num_threads(1)
    db = sqlite3.connect("file:/opt/ad_mining/workspace/mining.db?mode=ro", uri=True)
    main_model, _ = load_static_model(["person","person holding an umbrella","umbrella","road","building"])
    aux_model, _ = load_static_model(["person","umbrella"], weight="/opt/ad_mining/yolov8s-worldv2.pt")
    counts = np.zeros((2,2,3), dtype=int)
    seen = set()
    for line in Path(__file__).with_name(manifest).read_text().splitlines():
        n, idx, digest, yes = json.loads(line)
        project = ("Oversea_东南亚","Oversea_南美")[n]
        src = db.execute("""SELECT image_path FROM assets WHERE project_id=(
            SELECT id FROM projects WHERE name=?) AND vector_id=?""", (project,idx)).fetchone()[0]
        raw = Path(src).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest or digest in seen:
            raise ValueError(f"Source changed or duplicate {project}/{idx}")
        seen.add(digest)
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((1600,1600))
        bgr = np.asarray(im)[:,:,::-1].copy()

        def detect(model, size):
            return model.predict(bgr, device="cpu", imgsz=size, conf=.15,
                                 verbose=False)[0].boxes.data.cpu().tolist()

        for k, hits in enumerate(proposals(detect(main_model,1280), detect(aux_model,960))):
            if hits or yes:
                counts[n,k,0 if hits and yes else 1 if hits else 2] += 1
            if k and bool(hits) != bool(yes):
                print("Mismatch",project,idx)
    print("Regions SEA, SA / main, fused / TP, FP, FN", counts.tolist())


if __name__ == "__main__":
    main()
