"""Read only completed epoch files. The external diagnostic cannot select a checkpoint."""
import argparse
from pathlib import Path
import sys
import json
import os
import hashlib
import time
from collections import defaultdict
import numpy as np
from PIL import Image
import io

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
from tsr_rc4_tiles import checked, PINS, CLASSES
from tsr_rc3_local import local_root
from tsr_rc5_detector import check_model, VERSION, DATA
from tsr_country import digest
from tsr_mining import candidates
from tsr_acceptance import score

SELECTION="579cd433c9fdaa7a21412762720e3789f8e7649c560b66f034e7490c0c531052"


def run(v,rc4,rc5,epoch,out,diagnose=False):
    import torch
    import cv2
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    if os.environ.get("CUDA_VISIBLE_DEVICES")!="" or torch.cuda.is_available():
        raise RuntimeError("CPU replay only")
    os.environ["YOLO_CONFIG_DIR"]=str(out)
    from ultralytics.nn.tasks import load_checkpoint
    from ultralytics.data.augment import LetterBox
    from ultralytics.utils import ops,nms
    fit=rc5/"train"
    pin=json.loads((fit/"pin.json").read_bytes())
    if pin["version"]!=VERSION or pin["dataset"]!=DATA or pin["mode"]!="fit":
        raise ValueError("training profile mismatch")
    size=pin["params"]["imgsz"]
    weight=fit/"fit"/"weights"/("best.pt" if epoch is None else "epoch%d.pt"%(epoch-1))
    if epoch is None:
        from tsr_rc67_chain import ready
        if ready(rc5)!=digest(weight):
            raise ValueError("unbound completed checkpoint")
    key=digest(weight)
    model,checkpoint=load_checkpoint(str(weight),device="cpu",fuse=False)
    if digest(weight)!=key or (epoch is not None and checkpoint["epoch"]!=epoch-1):
        raise ValueError("not a stable epoch checkpoint")
    check_model(model)
    if list(model.names.values())!=list(CLASSES):
        raise ValueError("taxonomy mismatch")
    del checkpoint
    model=model.fuse(verbose=False).float().eval()
    selected=json.loads(checked(rc4,"resolution-test/selection.json",SELECTION))
    held=json.loads(checked(v,"holdout-all/test.json",PINS["holdout-all/test.json"]))
    selection=SELECTION
    if epoch is None:
        selected={cc:[r["sha"] for r in sorted(group,key=lambda t:t["sha"])] for cc,group in held.items()}
        selection=PINS["holdout-all/test.json"]
        keys=[k for items in selected.values() for k in items]
        training=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
        if len(keys)!=1468 or len(keys)!=len(set(keys)) or set(keys).intersection(training):
            raise ValueError("holdout contamination")
    prior=json.loads((rc4/"run-44/external/paired.json").read_bytes())
    if prior["test"]!=PINS["holdout-all/test.json"] or set(selected)!=set(held):
        raise ValueError("external benchmark mismatch")
    prev={r["sha"]:r for r in map(json.loads,(rc4/"run-44/external/paired.jsonl").read_bytes().splitlines())}
    report=dict(epoch=epoch,weight=key,selection=selection,test=prior["test"],size=size,
                diagnostic_only=True,approved=[],device="cpu",countries={})
    pool=defaultdict(list)
    if diagnose:
        from tsr_mining import iou
        report["sweep"]=True
    start=time.monotonic()
    with (out/"evidence.jsonl").open("x") as log,torch.inference_mode():
        for cc,ids in selected.items():
            truth={r["sha"]:r["objects"] for r in held[cc]}
            data=defaultdict(list)
            for k in ids:
                raw=checked(v/"holdout-all",k+".jpg",k)
                with Image.open(io.BytesIO(raw)) as f:
                    frame=np.asarray(f.convert("RGB"))[:,:,::-1].copy()
                view=LetterBox((size,size),auto=True,stride=32)(image=frame)
                x=torch.from_numpy(view[:,:,::-1].transpose(2,0,1).copy()).float()[None]/255
                scores=model(x)[0]
                if not torch.isfinite(scores).all():
                    raise ValueError("non-finite prediction")
                pred=nms.non_max_suppression(scores,conf_thres=.05 if diagnose else .35,iou_thres=.70,nc=len(CLASSES))[0]
                pred[:,:4]=ops.scale_boxes(x.shape[-2:],pred[:,:4],frame.shape)
                raw_boxes=pred.tolist()
                hits=candidates(raw_boxes,.35)
                if diagnose:
                    for threshold in (.05,.10,.25,.35):
                        cut=candidates(raw_boxes,threshold)
                        data["confidence_"+str(threshold)].append((truth[k],cut))
                        # Controlled diagnostic: remove only the native 8-pixel cutoff.
                        no_minimum=[]
                        for x,y,r,b,s,c in sorted(raw_boxes,key=lambda t:-t[4]):
                            if s<threshold or CLASSES[int(c)]=="signal":
                                continue
                            box=list(map(round,(x,y,r,b)))
                            if box[0]>=box[2] or box[1]>=box[3] or any(iou(box,h["box"])>=.5 for h in no_minimum):
                                continue
                            no_minimum.append(dict(box=box,score=s))
                        data["no_minimum_"+str(threshold)].append((truth[k],no_minimum))
                # The same native dimension cutoff is applied before integer rounding by candidates().
                if prev[k]["cc"]!=cc:
                    raise ValueError("country mismatch")
                for name,value in (("v3",prev[k]["hits"]["primary"]),("rc4",prev[k]["hits"]["full1152"]),("rc5",hits)):
                    data[name].append((truth[k],value))
                print(json.dumps(dict(sha=k,country=cc,hits=hits,raw=raw_boxes if diagnose else None),allow_nan=False),file=log,flush=True)
            report["countries"][cc]={k:score(values) for k,values in data.items()}
            if cc!="RO":
                for name,values in data.items():
                    pool[name].extend(values)
            print(cc,len(ids),round(time.monotonic()-start),flush=True)
        report["countries"]["INT8"]={k:score(values) for k,values in pool.items()}
    (out/"report.json").write_text(json.dumps(report,allow_nan=False,indent=2))


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for k in ("v3","rc4","rc5","out"):
        cli.add_argument(k,type=Path)
    cli.add_argument("--epoch",type=int,required=True)
    cli.add_argument("--diagnose",action="store_true")
    p=cli.parse_args()
    if p.epoch<=0 or p.out.name in ("",".",".."):
        raise ValueError("epoch and output required")
    dest=local_root(p.out.parent)/p.out.name
    dest.mkdir()
    run(local_root(p.v3),local_root(p.rc4),local_root(p.rc5),p.epoch,local_root(dest),p.diagnose)
