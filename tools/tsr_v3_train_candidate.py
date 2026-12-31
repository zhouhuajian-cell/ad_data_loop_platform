"""Isolated, resumable V3 training. Publish only a candidate for offline comparisons."""
from pathlib import Path
import json
import os
import sys
import shutil
import time
import subprocess
from tsr_country import digest
from tsr_training_guard import training_lease
from tsr_v3_mine import free
from tsr_v3 import VERSION

INIT = Path("/opt/datasets/tsr_weights/yolov8s.pt")
INIT_SHA = "268e5bb54c640c96c3510224833bc2eeacab4135c6deb41502156e39986b562d"


def dump(path,data):
    tmp=path.with_suffix(".pending")
    tmp.write_text(json.dumps(data,indent=2))
    os.replace(tmp,path)


def train(root,smoke=False):
    import torch
    from ultralytics import YOLO
    from ultralytics.utils import WEIGHTS_DIR
    if not torch.cuda.is_available() or digest(INIT)!=INIT_SHA:
        raise RuntimeError("GPU or pinned initialization unavailable")
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(.43,0)
    amp_weights=WEIGHTS_DIR/"yolo26n.pt"
    if not amp_weights.is_file():
        if amp_weights.resolve().parent != root/"weights":
            raise ValueError("unexpected AMP test directory")
        amp_weights.parent.mkdir(exist_ok=True)
        shutil.copyfile("/opt/ad_mining/weights/yolo26n.pt",amp_weights)
    name="probe" if smoke else "global"
    data=root/("probe.yaml" if smoke else "dataset.yaml")
    last=root/name/"weights/last.pt"
    prepared={} if smoke else json.loads((root/"prepared.json").read_bytes())
    if not smoke:
        for field,path in [("sources","sources.json"),("test","holdout-all/test.json"),
                           ("raw","copies.jsonl"),("hard_inputs","weak.json")]:
            if digest(root/path)!=prepared[field]:
                raise ValueError("training snapshot drift")
    contract=dict(version=VERSION,init=INIT_SHA,prepared=prepared,data=digest(data),
                  code={p.name:digest(p) for p in sorted(root.glob("*.py"))})
    pin=root/(name+"-pin.json")
    if pin.exists() and json.loads(pin.read_bytes())!=contract:
        raise ValueError("training version changed")
    dump(pin,contract)
    model=YOLO(str(last if last.is_file() else INIT))
    status=dict(version=VERSION,batches=0,min_free_mib=free())
    def monitor(trainer):
        status["batches"]+=1
        if status["batches"]%50==1 or smoke:
            remaining=free()
            status.update(epoch=trainer.epoch+1,steps=len(trainer.train_loader),
                          min_free_mib=min(remaining,status["min_free_mib"]),
                          max_reserved_mib=int(torch.cuda.max_memory_reserved()/1024**2),
                          updated=time.time())
            dump(root/(name+"-progress.json"),status)
            if remaining<1900:
                raise RuntimeError("GPU headroom low; resume from checkpoint")
    def guard_val(validator):
        if free()<2500:
            raise RuntimeError("GPU headroom too low for validation")
    model.add_callback("on_train_batch_end",monitor)
    model.add_callback("on_val_start",guard_val)
    kw=dict(data=str(data),project=str(root),name=name,exist_ok=True,epochs=1 if smoke else 25,
            imgsz=960,batch=3,workers=4,device=0,amp=True,cache=False,optimizer="AdamW",
            lr0=.001,lrf=.05,cos_lr=True,box=9.,dfl=2.,fliplr=0.,mosaic=.35,close_mosaic=0 if smoke else 5,
            patience=8,seed=20261226,save=True,save_period=-1,plots=False,verbose=False)
    if last.is_file():
        model.train(resume=True,device=0)
    else:
        model.train(**kw)
    if smoke:
        print("GPU_PROBE_OK",status,flush=True)
        return
    if not (root/"global/weights/best.pt").is_file():
        raise ValueError("missing best weights")
    candidate=root/"tsr_sign_global_v3.pt"
    shutil.copyfile(root/"global/weights/best.pt",candidate)
    dump(root/"trained.json",dict(version=VERSION,sha=digest(candidate),pin=digest(pin),
                                  validation_only=True,status=status))


if __name__ == "__main__":
    os.environ["YOLO_OFFLINE"]="true"
    with training_lease():
        train(Path.cwd(),"--smoke" in sys.argv)
