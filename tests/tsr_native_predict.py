"""Replay the two frozen raw front detectors on the same native images. CPU only."""
import argparse
from pathlib import Path
import io
import json
import os
import sys
import time

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
from tsr_native_sample import COUNTRIES
from tsr_rc3_local import local_root
from tsr_country import digest
from tsr_rc4_tiles import checked
from tsr_mining import CLASSES

MODELS={"rc4":"cefc1f76fdce0ec4e56c9c7716ec1d5bca5ffd7953f91731e76adf0c276b3283",
        "rc5":"a4d1b9121fc670b668abaacab6df0e3b81fc1a38d405f9fcb08ec29113a5016b"}


def predict(pool,weights,code,out):
    if os.environ.get("CUDA_VISIBLE_DEVICES")!="":
        raise RuntimeError("CPU isolation required")
    import cv2
    import numpy as np
    import torch
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    if torch.cuda.is_available() or digest(weights)!=MODELS[code]:
        raise RuntimeError("unexpected device or weights")
    os.environ["YOLO_CONFIG_DIR"]=str(out)
    from ultralytics.nn.tasks import load_checkpoint
    from ultralytics.data.augment import LetterBox
    from ultralytics.utils import ops,nms
    model,checkpoint=load_checkpoint(str(weights),device="cpu",fuse=False)
    if (code=="rc5" and checkpoint["epoch"]!=3) or list(model.names.values())!=list(CLASSES):
        raise ValueError("checkpoint or class drift")
    del checkpoint
    model=model.fuse(verbose=False).eval().float()
    start=time.monotonic()
    seen=set()
    with torch.inference_mode():
        while True:
            progress=False
            for cc in COUNTRIES:
                path=pool/cc/"sources.jsonl"
                if not path.exists():
                    continue
                for line in path.read_bytes().splitlines(keepends=True):
                    if not line.endswith(b"\n"):
                        continue
                    row=json.loads(line)
                    key=row["sha"]
                    if key in seen:
                        continue
                    seen.add(key)
                    f=out/(key+".json")
                    if f.exists():
                        if json.loads(f.read_bytes())["weight"]!=MODELS[code]:
                            raise ValueError("changed model")
                        continue
                    raw=checked(pool,cc+"/"+str(row["index"])+".jpg",key)
                    bgr=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
                    if bgr.shape!=(1080,1920,3):
                        raise ValueError("bad image dimensions")
                    view=LetterBox((1152,1152),auto=True,stride=32)(image=bgr)
                    x=torch.from_numpy(view[:,:,::-1].transpose(2,0,1).copy()).float()[None]/255
                    raw=model(x)[0]
                    if not torch.isfinite(raw).all():
                        raise ValueError("nonfinite output")
                    pred=nms.non_max_suppression(raw,conf_thres=.05,iou_thres=.7,nc=len(CLASSES))[0]
                    pred[:,:4]=ops.scale_boxes(x.shape[-2:],pred[:,:4],bgr.shape)
                    tmp=f.with_suffix(".tmp")
                    tmp.write_text(json.dumps(dict(sha=key,weight=MODELS[code],size=1152,boxes=pred.tolist()),allow_nan=False))
                    tmp.replace(f)
                    progress=True
                    if len(seen)%25==0:
                        print(cc,len(seen),round(time.monotonic()-start),flush=True)
            if (pool/"collection.json").exists():
                expected=sum(r["frames"] for r in json.loads((pool/"collection.json").read_bytes())["summary"].values())
                if len(seen)==expected:
                    break
                if not progress:
                    raise ValueError("coverage mismatch")
            if not progress:
                if time.monotonic()-start>7200:
                    raise TimeoutError("collection incomplete")
                time.sleep(10)
    print("complete",len(seen))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("pool",type=Path)
    p.add_argument("weights",type=Path)
    p.add_argument("model",choices=MODELS)
    a=p.parse_args()
    root=local_root(a.pool)
    out=local_root(root.parent)/(root.name+"-"+a.model)
    if out.is_symlink():
        raise ValueError("unverified output")
    out.mkdir(exist_ok=True)
    predict(root,a.weights,a.model,local_root(out))
