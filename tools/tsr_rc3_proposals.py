"""Generate high-recall, off-line review crops. No candidate inferred here is a label."""
from pathlib import Path
import json
import time
import sys
import hashlib
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np
import torch
from ultralytics import YOLO
from tsr_country import digest
from tsr_v4_mine_real import V2
from tsr_v4_train import read,DINO
from tsr_v4_faces import Encoder,crop
from tsr_training_guard import training_lease
from tsr_v3_mine import free


def decode(row):
    p=Path(row.get("country","BR"))/row["split"]/(row["packet"]+".jpg")
    if digest(p)!=row["sha"]:
        raise ValueError("frame drift")
    return cv2.imread(str(p))


def propose(v):
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    torch.cuda.set_per_process_memory_fraction(.30)
    encoder=Encoder(DINO,"cuda")
    model_path=v/"../../tsr_sign_global_v2.pt"
    if digest(model_path)!=V2:
        raise ValueError("old detector mismatch")
    detector=YOLO(str(model_path))
    root=Path("TH" if "--thai" in sys.argv else "BR")
    from tsr_rc3_local import local_root
    out=local_root(root)/"tiles"
    out.mkdir(exist_ok=True)
    local_root(out)
    total=sum(r["split"] not in ("boundary","unused") for r in read(root/"inventory.json"))
    count=0
    start=time.monotonic()
    with open(root/"proposals.jsonl","x") as log,ThreadPoolExecutor(4) as pool:
        for off in range(0,total,100):
            if free()<2500:
                raise RuntimeError("GPU reserve")
            end=min(off+100,total)
            while True:
                rows=[json.loads(l) for l in open(root/"index.jsonl") if l.endswith("\n")]
                if len(rows)>=end:
                    break
                if time.monotonic()-start>1800:
                    raise RuntimeError("source ingestion stalled")
                time.sleep(4)
            block=[r for r in rows[off:end] if 'error' not in r]
            patches=[];items=[]
            for i in range(0,len(block),6):
                batch=block[i:i+6]
                images=list(pool.map(decode,batch))
                results=detector.predict(images,device=0,imgsz=960,conf=.04,batch=len(images),verbose=False)
                if len(results)!=len(images):
                    raise ValueError("partial detection")
                for im,row,res in zip(images,batch,results):
                    height,width=im.shape[:2]
                    for x,y,r,b,score,k in res.boxes.data.cpu().tolist():
                        x,y,r,b=map(round,(x,y,r,b))
                        if min(r-x,b-y)<14 or max(r-x,b-y)>min(r-x,b-y)*5 or b<40:
                            continue
                        box=[x,y,r,b]
                        pix=im[y:b,x:r]
                        lum=cv2.cvtColor(pix,cv2.COLOR_BGR2GRAY)
                        features=dict(sat=float(np.mean(np.ptp(pix,axis=2)>48)),
                                      dark=float(np.mean(lum<90)),bright=float(np.mean(lum>166)))
                        idx=count+len(items)
                        items.append(dict(id=idx,sha=row["sha"],day=row["day"],origin=root.name,
                                          split=row["split"],box=box,det=score,category=int(k),
                                          light=row["luminance"],**features))
                        patches.append(crop(im,box))
                        if not cv2.imwrite(str(out/(str(idx)+".jpg")),crop(im,box,.29)[:,:,::-1]):
                            raise OSError("tile write")
            features=encoder.encode(patches)
            np.save(root/("vectors-%05d.npy"%off),features)
            for r in items:
                print(json.dumps(r),file=log)
            log.flush()
            count+=len(items)
            print(end,count,free(),flush=True)


if __name__=="__main__":
    from tsr_rc3_local import local_root
    local_root(Path.cwd())
    with training_lease():
        propose(local_root(Path(sys.argv[1])))
