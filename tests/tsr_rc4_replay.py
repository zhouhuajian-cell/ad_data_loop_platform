"""Blind-to-training paired detector replay. No promotion or threshold tuning."""
from pathlib import Path
import argparse
import io
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_rc3_resolution import tiles, prepare_output
from tsr_rc4_tiles import inventory, checked, PINS
from tsr_country import digest
from tsr_mining import candidates, iou, CLASSES
from tsr_v4 import PARENT
from tsr_acceptance import score
from tsr_v3_freeze import COUNTRIES


def replay(v,pilot,out):
    import cv2
    import numpy as np
    import torch
    from PIL import Image
    from tsr_training_guard import training_lease
    weights=[v/"tsr_sign_global_v3.pt",pilot/"fit/weights/last.pt"]
    meta=json.loads((pilot/"trained.json").read_bytes())
    if (not meta["validation_only"] or meta["parent"]!=PARENT or
            [digest(p) for p in weights]!=[PARENT,meta["sha"]] or digest(pilot/"pilot.json")!=meta["pin"]):
        raise ValueError("model changed")
    inventory(v)
    test=json.loads(checked(v,"holdout-all/test.json",PINS["holdout-all/test.json"]))
    if set(test)!=set(COUNTRIES):
        raise ValueError("test country mismatch")
    full=meta["version"]=="tsr-detail-rc4-full1"
    branches=["primary","parent_tiles","pilot_tiles"]+(["full960","full1152"] if full else [])
    keys=[r["sha"] for rows in test.values() for r in rows]
    if len(keys)!=len(set(keys)):
        raise ValueError("duplicate test frames")
    if not torch.cuda.is_available():
        raise RuntimeError("GPU required")
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    report=dict(validation_only=True,weights=[PARENT,meta["sha"]],test=PINS["holdout-all/test.json"],
                threshold=.35,countries={})
    rows_all=[]
    report.update(branches=branches,version=meta["version"])
    with training_lease(), (out/"paired.jsonl").open("x") as log:
        torch.cuda.set_per_process_memory_fraction(.32)
        from ultralytics import YOLO
        models=[YOLO(str(p)) for p in weights]
        if any(m.names!=dict(enumerate(CLASSES)) for m in models):
            raise ValueError("class mapping mismatch")
        minimum=torch.cuda.mem_get_info()[0]>>20

        def forward(model,bgr,size=960):
            nonlocal minimum
            minimum=min(minimum,torch.cuda.mem_get_info()[0]>>20)
            if minimum<2500:
                raise RuntimeError("GPU reserve low")
            pred,=model.predict(bgr,imgsz=size,conf=.35,batch=1,device=0,save=False,verbose=False)
            if not pred.boxes.data.is_cuda:
                raise RuntimeError("unexpected CPU fallback")
            return pred.boxes.data.cpu().tolist()

        def metrics(rows):
            return {name:score([(g,h[name]) for g,h in rows]) for name in branches}

        for cc,entries in test.items():
            rows=[]
            for r in entries:
                img=checked(v/"holdout-all",r["sha"]+".jpg",r["sha"])
                with Image.open(io.BytesIO(img)) as im:
                    bgr=np.asarray(im.convert("RGB"))[:,:,::-1].copy()
                primary=candidates(forward(models[0],bgr),.35)
                detections=dict(primary=primary)
                if full:
                    for size in (960,1152):
                        detections["full"+str(size)]=candidates(forward(models[1],bgr,size),.35)
                for model,name in zip(models,("parent_tiles","pilot_tiles")):
                    extra=[]
                    for x,y,a,b in tiles(bgr.shape[1],bgr.shape[0]):
                        for l,t,u,z,s,k in forward(model,bgr[y:b,x:a].copy()):
                            extra.append([x+l,y+t,x+u,y+z,s,k])
                    additions=[h for h in candidates(extra,.35)
                               if not any(iou(h["box"],p["box"])>=.5 for p in primary)]
                    detections[name]=primary+additions
                print(json.dumps(dict(sha=r["sha"],cc=cc,hits=detections),allow_nan=False),file=log)
                rows.append((r["objects"],detections))
            log.flush()
            if cc!="RO":
                rows_all.extend(rows)
            report["countries"][cc]=metrics(rows)
            print(cc,len(rows),minimum,flush=True)
        report["countries"]["INT8"]=metrics(rows_all)
        report.update(min_free_mib=minimum,peak_reserved_mib=torch.cuda.max_memory_reserved()>>20)
    (out/"paired.json").write_text(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for k in ("v3","pilot","out"):
        cli.add_argument(k,type=Path)
    args=cli.parse_args()
    replay(args.v3.resolve(strict=True),args.pilot.resolve(strict=True),prepare_output(args.out))
