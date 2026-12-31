"""CPU-only mining of training proposals. Blind and development folders are excluded."""
from pathlib import Path
import argparse
import os
import json
import time
from itertools import zip_longest

from tsr_rc3_local import local_root
from tsr_rc4_tiles import COUNTRIES, checked
from tsr_rc4_full import encode
from tsr_country import digest
from tsr_mining import CLASSES, candidates, iou
from tsr_rc8_gt import new_dir
from tsr_rc5_detector import config

PINS = {
    "rc4": "cefc1f76fdce0ec4e56c9c7716ec1d5bca5ffd7953f91731e76adf0c276b3283",
    "early": "a4d1b9121fc670b668abaacab6df0e3b81fc1a38d405f9fcb08ec29113a5016b",
}
SCRIPT = Path(__file__).resolve()


def sources(root, countries):
    if not countries or set(countries)-set(COUNTRIES) or len(countries) != len(set(countries)):
        raise ValueError("training countries only")
    seen = set()
    for cc in countries:
        d = local_root(root/"train"/cc)
        d.relative_to(root)
        for idx, r in enumerate(map(json.loads, (d/"sources.jsonl").read_bytes().splitlines())):
            if (r["index"] != idx or r["country"] != cc or r["split"] != "train"
                    or r["sha"] in seen or r["margin_s"] < 120):
                raise ValueError("invalid training source")
            seen.add(r["sha"])
            yield r, d/(str(idx)+".jpg")


def union(regions, hits, tag):
    for hit in hits:
        dst = max(regions, key=lambda a: iou(a["box"], hit["box"]), default=None)
        if dst is None or iou(dst["box"], hit["box"]) < .55:
            regions.append({"box": hit["box"], "scores": {tag:hit["score"]}})
        else:
            dst["scores"][tag] = max(hit["score"], dst["scores"].get(tag, 0))


def finish(root, countries, out, script=SCRIPT, repair=False):
    """Never certify partial output or proposals not bound to a frozen source."""
    count = 0
    with (out/"mined.jsonl").open("rb") as records:
        for job, raw in zip_longest(sources(root, countries), records):
            if job is None or not raw or not raw.endswith(b"\n"):
                raise ValueError("incomplete proposal stream")
            row, path = job
            emitted = json.loads(raw)
            candidates = emitted.pop("proposals")
            if emitted != dict(row, path=str(path)) or digest(path)!=row["sha"]:
                raise ValueError("proposal source drift")
            for hit in candidates:
                x, y, u, v = hit["box"]
                scores = hit["scores"]
                if (not 0<=x<u<=1920 or not 0<=y<v<=1080 or not scores
                        or set(scores)-set(PINS) or any(not .04<=s<=1 for s in scores.values())):
                    raise ValueError("proposal output corrupted")
            count += len(candidates)
    info = dict(models=PINS, source=str(root), countries=countries, proposals=count,
                data=digest(out/"mined.jsonl"), code=digest(script), training_only=True,
                recovered_manifest=repair, verifier=digest(SCRIPT))
    with (out/"complete.json").open("xb") as file:
        file.write(encode(info))
    print(info)


def mine(root, countries, models, out):
    config(out)
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "":
        raise RuntimeError("CPU-only job")
    import numpy as np
    import torch
    import cv2
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    from ultralytics import YOLO
    # select_device("cpu") otherwise overrides torch's process-local thread cap.
    from ultralytics.utils import torch_utils
    torch_utils.NUM_THREADS = 1
    nets = {}
    for k, p in models.items():
        if digest(p) != PINS[k]:
            raise ValueError("unrecognized detector")
        nets[k] = YOLO(str(p))
        if tuple(nets[k].names.values()) != CLASSES:
            raise ValueError("class drift")
    start = time.monotonic()
    count = 0
    with (out/"mined.jsonl").open("xb") as log:
        for n, (row, path) in enumerate(sources(root, countries), 1):
            im = cv2.imdecode(np.frombuffer(checked(root, path, row["sha"]), np.uint8), cv2.IMREAD_COLOR)
            if im.shape != (1080, 1920, 3):
                raise ValueError("not front 2M")
            boxes = []
            for tag, model in nets.items():
                result, = model.predict(im, device="cpu", imgsz=1280, conf=.04, batch=1, save=False, verbose=False)
                union(boxes, candidates(result.boxes.data.tolist(), .04), tag)
            log.write(encode(dict(row, path=str(path), proposals=boxes)))
            count += len(boxes)
            if n % 10 == 0:
                log.flush()
                if n % 50 == 0:
                    print(n, count, round(time.monotonic()-start), flush=True)
    finish(root, countries, out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for n in ("source", "out", "rc4", "early"):
        p.add_argument(n, type=Path)
    p.add_argument("countries", nargs="+", choices=COUNTRIES)
    a = p.parse_args()
    mine(local_root(a.source), a.countries, {"rc4":a.rc4.resolve(), "early":a.early.resolve()}, new_dir(a.out))
