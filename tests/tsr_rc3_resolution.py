"""Frozen, offline proposal diagnostic. No training, tuning, publishing or downloads.

python -B tests/tsr_rc3_resolution.py V3_RUN NEW_LOCAL_OUTPUT_DIR
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys

sys.dont_write_bytecode = True
tools = Path(__file__).resolve().parents[1] / "tools"
if tools.is_dir():
    sys.path.insert(0, str(tools))

from tsr_acceptance import pairs, metric
from tsr_mining import candidates, CLASSES, iou
from tsr_rc3_scale import _maximum
from tsr_v3_freeze import COUNTRIES


MODES = ("full960", "full1920", "tile3x2", "union")


def _offline(event, args):
    if event == "socket.__new__" and args[1] in (socket.AF_INET, socket.AF_INET6):
        raise PermissionError("network disabled during diagnostic")
    if event in ("socket.connect", "socket.sendto") and args[0].family != socket.AF_UNIX:
        raise PermissionError("network disabled during diagnostic")
    if event in ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"):
        raise PermissionError("network disabled during diagnostic")


def _local(path):
    # Never test permissions by writing to a mount.
    kind = subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "-T", str(path)],
                                   text=True, timeout=5).strip()
    if kind not in {"ext4", "xfs", "btrfs", "zfs", "tmpfs", "f2fs"}:
        raise ValueError("unconfirmed local filesystem: " + str(path))


def prepare_output(dest):
    parent = dest.parent.resolve(strict=True)
    _local(parent)
    if dest.name in ("", ".", ".."):
        raise ValueError("expected a new output directory")
    out = parent / dest.name
    out.mkdir(exist_ok=False)
    os.chdir(out)
    cache = out / "cache"
    cache.mkdir()
    for key in ("YOLO_CONFIG_DIR", "XDG_CACHE_HOME", "TORCH_HOME", "MPLCONFIGDIR",
                "HF_HOME", "CUDA_CACHE_PATH", "TMPDIR", "TMP", "TEMP"):
        os.environ[key] = str(cache)
    os.environ.update(YOLO_OFFLINE="true", YOLO_AUTOINSTALL="false",
                      HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TRANSFORMERS_OFFLINE="1",
                      NO_ALBUMENTATIONS_UPDATE="1", CUDA_VISIBLE_DEVICES="0")
    sys.addaudithook(_offline)
    return out


def tiles(width, height):
    """Three columns, two rows, one tenth of each cell extra at internal edges."""
    for j in range(2):
        for i in range(3):
            yield (max(0, round(width*(i-.1)/3)), max(0, round(height*(j-.1)/2)),
                   min(width, round(width*(i+1.1)/3)), min(height, round(height*(j+1.1)/2)))


def infer(image, predict):
    """One full image or tile per call. Map tile boxes back before global NMS."""
    full = predict(image, 960)
    fine = predict(image, 1920)
    tiled = []
    for x,y,r,b in tiles(*image.size):
        with image.crop((x,y,r,b)) as part:
            for l,t,u,v,conf,cls in predict(part,960):
                tiled.append([x+l, y+t, x+u, y+v, conf, cls])
    # candidates() applies the same signal/tiny-box policy and class-agnostic
    # duplicate suppression as the ordinary sign detector. The 0.35 subset
    # shares the 0.05 model outputs and cannot be suppressed by weaker hits.
    return dict(zip(MODES, (candidates(raw,.05)
                            for raw in (full, fine, tiled, full+fine+tiled))))


def summarize(rows):
    gt_count = sum(len(gt) for gt,_ in rows)
    results = dict(frames=len(rows), gt=gt_count)
    for mode in MODES:
        result = {}
        for threshold in (.35,.05):
            tp = pred_count = 0
            for gt,all_hits in rows:
                hits = [h for h in all_hits[mode] if h["score"] >= threshold]
                tp += sum(1 for _ in pairs(gt,hits,.50))
                pred_count += len(hits)
            result[f"{threshold:.2f}"] = metric(tp,pred_count-tp,gt_count-tp)
        maximum = sum(len(_maximum([[j for j,g in enumerate(gt) if iou(g["box"],h["box"]) >= .5]
                                     for h in all_hits[mode]])) for gt,all_hits in rows)
        result["fixed_max_05"] = dict(tp=maximum, fn=gt_count-maximum,
                                      r=maximum/gt_count if gt_count else None,
                                      missing_to_90=max(0,(9*gt_count//10+1 if gt_count else 0)-maximum))
        results[mode] = result
    return results


def run(v3, out):
    import cv2
    import numpy as np
    from PIL import Image
    import torch
    from tsr_training_guard import training_lease
    from tsr_v4 import PARENT
    from tsr_v4_train import TEST_PIN

    data = v3 / "holdout-all"
    weight = v3 / "tsr_sign_global_v3.pt"
    manifest = (data / "test.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest()!=TEST_PIN or hashlib.sha256(weight.read_bytes()).hexdigest()!=PARENT:
        raise ValueError("frozen test or V3 weight mismatch")
    test = json.loads(manifest)
    if set(test)!=set(COUNTRIES):
        raise ValueError("incomplete country list")
    selected = {cc: sorted(test[cc],key=lambda t:t["sha"])[:32] for cc in COUNTRIES}
    keys = [r["sha"] for rows in selected.values() for r in rows]
    if not all(selected.values()) or len(keys)!=len(set(keys)):
        raise ValueError("missing or duplicate source")
    with (out/"selection.json").open("x") as f:
        json.dump({cc:[r["sha"] for r in rows] for cc,rows in selected.items()},f,indent=2)
    for filename in ("/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"):
        path=Path(filename)
        if not path.is_file() or path.is_symlink():
            raise ValueError("existing GPU lock required")
        _local(path.resolve(strict=True))
    if not torch.cuda.is_available() or torch.cuda.device_count()!=1:
        raise RuntimeError("requires one visible CUDA GPU")
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    stats = dict(diagnostic_only=True, test=TEST_PIN, weight=PARENT, countries={},
                 iou=.5, thresholds=[.35,.05], per_country_limit=32, selection="ascending SHA-256",
                 notes=["Fixed maxima use only the listed, deduplicated 0.05 detector boxes.",
                        "No classifier or edge refinement. Union applies NMS across all three routes.",
                        "INT8 pools the country subsets and excludes RO. Not release evidence."])
    all_rows=[]
    with training_lease():
        torch.cuda.set_per_process_memory_fraction(.28,0)
        from ultralytics import YOLO
        model=YOLO(str(weight))
        if model.names!=dict(enumerate(CLASSES)):
            raise ValueError("invalid V3 class order")
        minimum=torch.cuda.mem_get_info()[0]//(1<<20)

        def predict(im,size):
            nonlocal minimum
            minimum=min(minimum,torch.cuda.mem_get_info()[0]//(1<<20))
            if minimum<2500:
                raise RuntimeError("insufficient GPU reserve")
            bgr=np.asarray(im.convert("RGB"))[:,:,::-1].copy()
            result,=model.predict([bgr],device=0,imgsz=size,batch=1,conf=.05,verbose=False,save=False)
            if not result.boxes.data.is_cuda:
                raise RuntimeError("unexpected CPU fallback")
            return result.boxes.data.cpu().tolist()

        with (out/"proposals.jsonl").open("x") as log:
            for cc,entries in selected.items():
                rows=[]
                for r in entries:
                    raw=(data/(r["sha"]+".jpg")).read_bytes()
                    if hashlib.sha256(raw).hexdigest()!=r["sha"]:
                        raise ValueError("image hash mismatch")
                    with Image.open(io.BytesIO(raw)) as im:
                        hits=infer(im,predict)
                    print(json.dumps(dict(country=cc,sha=r["sha"],hits=hits),allow_nan=False),file=log,flush=True)
                    rows.append((r["objects"],hits))
                stats["countries"][cc]=summarize(rows)
                if cc!="RO":
                    all_rows.extend(rows)
                print(cc,len(rows),"minimum free MiB",minimum,flush=True)
        stats["gpu"]=dict(minimum_free_mib=minimum, peak_reserved_mib=torch.cuda.max_memory_reserved()/(1<<20),
                           cap=.28,batch=1)
    stats["countries"]["INT8"]=summarize(all_rows)
    with (out/"resolution.json").open("x") as f:
        json.dump(stats,f,allow_nan=False,indent=2)
    return stats


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("v3",type=Path)
    cli.add_argument("output",type=Path)
    args=cli.parse_args()
    run(args.v3.resolve(strict=True),prepare_output(args.output))
