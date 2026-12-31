"""Sealed CPU control replay, shared forward pass for RC5/RC8 GPU evaluation."""
import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import time

import numpy as np
from PIL import Image
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked
from tsr_rc4_full import encode, views
from tsr_rc5_detector import config, check_model, RESERVE
from tsr_country import digest
from tsr_mining import CLASSES
from tsr_rc8_gt import VERSION, new_dir
from tsr_training_guard import training_lease

PANELS = "e196099a0bddf4dc3ea5b1a84c87f5b9fa6c1307de25086040b4317c70261e40"
NEGATIVE = "73ba6af5685bf2c104e192635443af6dc668c8554459cbfc35e78a9e9ef54728"
CONTROL = {
    "production": ("4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd", 960),
    "rc4": ("cefc1f76fdce0ec4e56c9c7716ec1d5bca5ffd7953f91731e76adf0c276b3283",1152),
    "v3": ("255ee489c93c61fdd3f98a3b808873835e41320f2c0360b1fd4076908aeba746",960),
    "early": ("a4d1b9121fc670b668abaacab6df0e3b81fc1a38d405f9fcb08ec29113a5016b",1536),
}
SCRIPT = Path(__file__).resolve()
FLOOR = .025


def backgrounds(base):
    manifest=json.loads(checked(base,"negcal1/ready.json",NEGATIVE))
    rows=list(map(json.loads,checked(base,"negcal1/negative.jsonl",manifest["images"]).splitlines()))
    if (manifest["role"]!="calibration_only" or manifest["panels"]!=PANELS or len(rows)!=85
            or len({r["sha"] for r in rows})!=len(rows) or any(
                r["role"]!="dev" or r["country"]=="RO" or r["labels"]["front"]
                or not r["weak"] or r["reviewer"]!="assistant_visual" for r in rows)):
        raise ValueError("wrong negative panel")
    return rows


def samples(base, which):
    panels = local_root(base/"panels1")
    stamp = json.loads(checked(panels,"panels.json",PANELS))
    for split in which:
        if split=="background":
            for row in backgrounds(base):
                yield split,row["sha"],Path(row["path"])
            continue
        raw = checked(panels,split+".jsonl",stamp["panels"][split])
        for item in map(json.loads,raw.splitlines()):
            # Never supply annotations or statistical labels to a predictor.
            yield split, item["sha"], Path(item["path"])


def image(path, key, roots):
    p = path.resolve(strict=True)
    root = next(root for root in roots if root in p.parents)
    binary = checked(root,p,key)
    with Image.open(io.BytesIO(binary)) as im:
        return np.asarray(im.convert("RGB"))[:,:,::-1].copy()


def infer(model, im, size, device, mode):
    def view(array, side):
        result, = model.predict(array,device=device,batch=1,imgsz=side,iou=.7,
                                conf=.35 if mode=="baseline" else FLOOR,
                                verbose=False,save=False)
        if result.boxes.data.is_cuda != (device==0):
            raise RuntimeError("unexpected compute device")
        return result.boxes.data.cpu().tolist()
    w,h=im.shape[1],im.shape[0]
    hits={"primary":view(im,size)}
    if mode!="baseline":
        hits["control"]=view(im,1152)
    if mode=="tiles":
        details=[]
        for rect in views(w,h):
            x,y,r,b=rect
            proposals=view(im[y:b,x:r].copy(),960)
            details.append(dict(rect=rect,boxes=proposals))
        hits["tiles"]=details
    return dict(size=[w,h],**hits)


def replay(base, v, code, weight, pin, side, out, mode, panels, gpu=False):
    if digest(weight)!=pin or not panels or len(set(panels))!=len(panels):
        raise ValueError("weight or panel drift")
    if not gpu and os.environ.get("CUDA_VISIBLE_DEVICES")!="":
        raise ValueError("CPU controls require hidden CUDA")
    config(out)
    import torch
    import cv2
    from ultralytics import YOLO
    from ultralytics.utils import torch_utils
    cv2.setNumThreads(1)
    torch_utils.NUM_THREADS=2 if gpu else 1
    torch.set_num_threads(torch_utils.NUM_THREADS)
    torch.set_num_interop_threads(1)
    if torch.cuda.is_available()!=gpu:
        raise RuntimeError("worker isolation failed")
    result = dict(code=code,version=VERSION,weight=pin,side=side,mode=mode,panels=PANELS,
                  background=NEGATIVE if "background" in panels else None,
                  sealed=True,validation_only=True,approved=[],source=digest(SCRIPT),
                  device="gpu" if gpu else "cpu",peak_mib=0,min_free_mib=None,outputs={})
    with training_lease() if gpu else contextlib.nullcontext():
        if gpu:
            if (torch.cuda.mem_get_info()[0]>>20)<8800:
                raise RuntimeError("insufficient GPU headroom")
            torch.cuda.set_per_process_memory_fraction(.50)
        model=YOLO(str(weight))
        if code in ("early","rc5","rc8"):
            check_model(model.model)
        if code in ("rc10m","rc10l"):
            from tsr_rc10_detector import Arm
            arm=Arm(code)
            arm.check(model.model)
            result["detector_version"]=arm.version
        elif code=="rc9":
            import tsr_rc9_detector
            tsr_rc9_detector.check(model.model)
            result["detector_version"]=tsr_rc9_detector.VERSION
        elif tuple(model.names.values())!=CLASSES:
            raise ValueError("unexpected class order")
        for panel in panels:
            count=0
            start=time.monotonic()
            f=out/(panel+".jsonl")
            with f.open("xb") as file:
                for _, key, path in samples(base,[panel]):
                    if gpu:
                        free=torch.cuda.mem_get_info()[0]>>20
                        result["min_free_mib"]=min(free,result["min_free_mib"] or free)
                        if free<max(3200,RESERVE):
                            raise RuntimeError("GPU reserve")
                    im=image(path,key,(base,v))
                    hits=infer(model,im,side,0 if gpu else "cpu",mode)
                    if code in ("rc9","rc10m","rc10l"):
                        hits["single_front"]=True
                    file.write(encode(dict(sha=key,**hits)))
                    count+=1
                    if count%100==0:
                        file.flush()
                        print(code,panel,count,round(time.monotonic()-start,1),flush=True)
            if not count:
                raise RuntimeError("empty panel")
            if gpu:
                result["peak_mib"]=torch.cuda.max_memory_reserved()>>20
            result["outputs"][panel]=dict(count=count,seconds=time.monotonic()-start,sha=digest(f))
            print(panel,result["outputs"][panel],flush=True)
    if digest(weight)!=pin or digest(SCRIPT)!=result["source"]:
        raise ValueError("model changed during replay")
    (out/"ready.json").write_bytes(encode(result))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("code",choices=CONTROL)
    for name in ("weight","v","out"):
        p.add_argument(name,type=Path)
    p.add_argument("panels",nargs="+",choices=("native","external","site","calibration"))
    a=p.parse_args()
    if a.code=="early" and a.panels!=["calibration"]:
        raise ValueError("preliminary checkpoint only for calibration")
    replay(local_root(Path.cwd()),local_root(a.v),a.code,a.weight.resolve(),*CONTROL[a.code],
           new_dir(a.out),"tiles" if a.code=="early" else "baseline",a.panels)
