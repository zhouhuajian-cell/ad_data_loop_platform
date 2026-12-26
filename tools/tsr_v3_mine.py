"""Mine proposals only from the local no-sign archive. No inference becomes ground truth."""
from pathlib import Path
import json
import hashlib
import subprocess
import fcntl
import time


def free():
    return int(subprocess.check_output(["nvidia-smi","-i","0","--query-gpu=memory.free",
                                         "--format=csv,noheader,nounits"],timeout=4))


def mine():
    import torch
    from ultralytics import YOLO
    model=Path("../../tsr_sign_global_v2.pt")
    assert hashlib.sha256(model.read_bytes()).hexdigest()=="a9cc596b2898ef8564a1796630b702336254accc714c3573db8568c3630a7c0e"
    if free()<3000:
        raise RuntimeError("No headroom")
    torch.cuda.set_per_process_memory_fraction(1050*1024**2/torch.cuda.get_device_properties(0).total_memory)
    torch.set_num_threads(2)
    det=YOLO(str(model))
    paths=sorted(Path("/opt/datasets/tt100k_nosign").rglob("*.jpg"),key=lambda p:hashlib.sha256(str(p).encode()).digest())
    import cv2
    cv2.setNumThreads(1)
    with open("mined.jsonl","x") as f:
        for i,p in enumerate(paths[:4500]):
            if i%32==0 and free()<1740:
                raise RuntimeError("insufficient margin")
            im=cv2.imread(str(p))
            if im is None:
                continue
            boxes=det.predict(im,imgsz=960,device=0,conf=.17,batch=1,verbose=False)[0].boxes.data.cpu().tolist()
            for box in boxes:
                print(json.dumps([str(p),box]),file=f,flush=True)
            if i%300==0:
                print(i,free(),flush=True)


if __name__=="__main__":
    with open("/data/avsynth/state/clip_flow/.mining.lock","a") as lock, open("/data/render_hybrid/.objtask.lock","a") as render:
        for file in (lock,render):
            fcntl.flock(file,fcntl.LOCK_EX|fcntl.LOCK_NB)
        mine()
