"""Offline diagnostic replay. Source frames never leave memory. No production socket."""
import os
import subprocess
import time


def gpu_idle(active=False):
    def query(flag):
        return subprocess.check_output(
            ["nvidia-smi", "-i", "0", "--query-" + flag, "--format=csv,noheader,nounits"],
            timeout=4, text=True).strip().splitlines()
    pids = {int(v) for v in query("compute-apps=pid")}
    if pids - ({os.getpid()} if active else set()):
        raise RuntimeError("GPU occupied, stopping replay")
    if not active:
        util, used = map(int, query("gpu=utilization.gpu,memory.used")[0].split(","))
        if util > 3 or used > 512:
            raise RuntimeError("GPU not idle")


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--gpu", action="store_true")
    gpu = parser.parse_args().gpu
    os.environ.update(CUDA_VISIBLE_DEVICES="0" if gpu else "-1", YOLO_OFFLINE="1",
                      YOLO_AUTOINSTALL="false", HF_HUB_OFFLINE="1", PERCEPTION_SOCKET="")
    if gpu:
        for _ in range(3):
            gpu_idle()
            time.sleep(2)
    import sys
    import json
    import hashlib
    import sqlite3
    import io
    from pathlib import Path
    from PIL import Image
    import numpy as np
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    import perception_prompt as pp
    from perception_server import Engine
    from clip_static_obstacle_worker import load_static_model
    from eval_context_holdout import proposals
    device = "cuda" if gpu else "cpu"
    engine = Engine()
    db = sqlite3.connect("file:/opt/ad_mining/workspace/mining.db?mode=ro", uri=True)
    seen = set()

    def frame(area, idx, sha=None):
        name = ("Oversea_东南亚", "Oversea_南美")[area]
        src = db.execute("""SELECT image_path FROM assets WHERE project_id=(
            SELECT id FROM projects WHERE name=?) AND vector_id=?""", (name,idx)).fetchone()[0]
        raw = Path(src).read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if digest in seen or (sha and digest != sha):
            raise ValueError("source changed or repeated")
        seen.add(digest)
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        scale = min(1,1600/max(im.size))
        im.thumbnail((1600,1600))
        return im, scale

    ref, scale = frame(0,606810,"a82905d9165525e1a84850e93241c99e471009a07775c09b10c8ed8b4d65520c")
    buf = io.BytesIO()
    ref.save(buf,format="JPEG",quality=95)
    ref = np.asarray(Image.open(io.BytesIO(buf.getvalue())))[:,:,::-1].copy()
    box = [round(v*scale) for v in (746,317,1118,475)]
    primary,_ = load_static_model(["person","person holding an umbrella","umbrella","road","building"])
    aux,_ = load_static_model(["person","umbrella"],weight="/opt/ad_mining/yolov8s-worldv2.pt")
    counts = np.zeros((2,5,3),int)
    start = time.perf_counter()
    for filename in ("context_holdout.jsonl","context_daylight.jsonl"):
        for line in Path(__file__).with_name(filename).read_text().splitlines():
            if gpu:
                gpu_idle(active=True)
            a,i,sha,y = json.loads(line)
            im,_ = frame(a,i,sha)
            bgr = np.asarray(im)[:,:,::-1].copy()

            def detect(model,size):
                return model.predict(bgr,device=device,imgsz=size,conf=.15,
                                     verbose=False)[0].boxes.data.cpu().tolist()

            p,b = detect(primary,1280), detect(aux,960)
            base,fused = proposals(p,b)
            _,results = pp.infer(engine,"visual_prompt",dict(box=box),[ref,bgr],device)
            d = [r[:5]+[1] for r in results[0].tolist()
                 if r[4]>=.35 and min(r[2]-r[0],r[3]-r[1])>=16]
            def supported(pair):
                for field in ("subject_box","related_box"):
                    if gpu:
                        gpu_idle(active=True)
                    meta,_ = pp.infer(engine,"segment_prompt",dict(box=pair[field]),[bgr],device)
                    if not meta["geometry"]:
                        return False
                return True

            masks = any(supported(pair) for pair in fused)
            for k,hit in enumerate((base,fused,d,proposals(p,b+d)[1],masks)):
                if hit or y:
                    counts[a,k,0 if hit and y else 1 if hit else 2] += 1
    print("SEA/SA main, fused, visual-only proxy, fused+visual, both masks TP FP FN",counts.tolist())
    print("Diagnostic wall seconds including reads", time.perf_counter()-start)


if __name__ == "__main__":
    main()
