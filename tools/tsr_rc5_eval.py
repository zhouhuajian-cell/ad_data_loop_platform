"""Paired RC5 detector replay at frozen thresholds. No activation capability."""
from pathlib import Path
from collections import defaultdict
import argparse
import csv
import io
import json
import os
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked, PINS, COUNTRIES, CLASSES
from tsr_rc4_full import views
from tsr_rc4_summary import compare, METRICS
from tsr_rc5_detector import VERSION, DATA, RESERVE, check_model, config, write
from tsr_acceptance import score
from tsr_mining import candidates, iou
from tsr_training_guard import training_lease


def read(p):
    return json.loads(p.read_bytes())


def baseline(rc4):
    candidate=Path((rc4/"candidate.txt").read_text().strip())
    if digest(candidate)!=candidate.parent.name:
        raise ValueError("reference model changed")
    old=read(rc4/"review"/candidate.parent.name/"report.json")
    newfile=rc4/"run-44/external/paired.json"
    new=read(newfile)
    state=read(rc4/"run-44/status.json")
    if (state["hashes"]["external/paired.json"]!=digest(newfile) or old["release"]!=candidate.parent.name
            or old["test"]!=PINS["holdout-all/test.json"] or new["test"]!=old["test"]):
        raise ValueError("reference replay changed")
    return old,new


def join(primary,tiles):
    # Never replace an overlapping full view with a fragment at a tile seam.
    return primary+[t for t in tiles if not any(iou(h["box"],t["box"])>=.5 for h in primary)]


def summary(old,new,branches,out):
    output=[]
    blocks={}
    for cc in (*COUNTRIES,"RO","INT8"):
        refs={name:old["countries"][cc][name] for name in
              ("production","v1","v2","v3","v3_rc2","v4_rc1","v4_rc2","v4_rc21","auto_front")}
        refs["rc4_full"]=new["countries"][cc]["full1152"]
        for name,run in {**{k:refs[k] for k in ("production","auto_front","rc4_full")},**branches[cc]}.items():
            rates,fail=compare(run,refs)
            if name in branches[cc]:
                if cc!="INT8" and run["frame"]["tp"]+run["frame"]["fn"]>=old["countries"][cc]["frames"]:
                    fail.append("missing_negative_frames")
                blocks.setdefault(cc,{})[name]=fail
            output.append([cc,name,*rates,*[run["iou50"][f] for f in ("tp","fp","fn")],",".join(fail)])
    with (out/"detector.csv").open("x",encoding="utf-8-sig",newline="") as stream:
        writer=csv.writer(stream)
        writer.writerow(["country","route",*[level+"."+axis for level,axis in METRICS],"TP","FP","FN","blockers"])
        writer.writerows(output)
    return blocks


def evaluate(v,rc4,fit,out):
    import torch
    import numpy as np
    from PIL import Image
    from ultralytics import YOLO
    import cv2
    meta=read(fit/"trained.json")
    pin=read(fit/"pin.json")
    weight=fit/"fit/weights/best.pt"
    if (meta["mode"]!="fit" or meta["version"]!=VERSION or meta["best"]!=digest(weight)
            or pin["dataset"]!=DATA or meta["pin"]!=digest(fit/"pin.json")):
        raise ValueError("unbound model")
    size=pin["params"]["imgsz"]
    old,new=baseline(rc4)
    rows=json.loads(checked(v,"holdout-all/test.json",PINS["holdout-all/test.json"]))
    keys=[r["sha"] for items in rows.values() for r in items]
    train=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    if (set(rows)!=set(COUNTRIES)|{"RO"} or not all(rows.values()) or set(keys).intersection(train)
            or len(set(keys))!=len(keys) or len(keys)!=1468):
        raise ValueError("held-out sources changed")
    if not torch.cuda.is_available():
        raise RuntimeError("one GPU required")
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    pooled=defaultdict(list)
    metrics={}
    with training_lease(),(out/"predictions.jsonl").open("x") as log:
        torch.cuda.set_per_process_memory_fraction(.45)
        model=YOLO(str(weight))
        check_model(model.model)
        if list(model.names.values())!=list(CLASSES):
            raise ValueError("class order changed")
        low=torch.cuda.mem_get_info()[0]>>20
        def forward(bgr,side):
            nonlocal low
            low=min(low,torch.cuda.mem_get_info()[0]>>20)
            if low<RESERVE:
                raise RuntimeError("evaluation reserve")
            result,=model.predict(bgr,device=0,batch=1,imgsz=side,conf=.35,save=False,verbose=False)
            if not result.boxes.data.is_cuda:
                raise RuntimeError("unexpected CPU fallback")
            return result.boxes.data.cpu().tolist()
        for cc,items in rows.items():
            values=defaultdict(list)
            for item in items:
                raw=checked(v/"holdout-all",item["sha"]+".jpg",item["sha"])
                with Image.open(io.BytesIO(raw)) as im:
                    bgr=np.asarray(im.convert("RGB"))[:,:,::-1].copy()
                primary=candidates(forward(bgr,size),.35)
                control=candidates(forward(bgr,1152),.35)
                extra=[]
                for x,y,r,b in views(bgr.shape[1],bgr.shape[0]):
                    for l,t,u,d,s,k in forward(bgr[y:b,x:r].copy(),960):
                        extra.append([x+l,y+t,x+u,y+d,s,k])
                by=dict(equal1152=control,high=primary,tiled=join(primary,candidates(extra,.35)))
                print(json.dumps(dict(country=cc,sha=item["sha"],hits=by),allow_nan=False),file=log)
                for name,hits in by.items():
                    values[name].append((item["objects"],hits))
            log.flush()
            metrics[cc]={k:score(data) for k,data in values.items()}
            if cc!="RO":
                for k,data in values.items():
                    pooled[k].extend(data)
            print(cc,len(items),metrics[cc]["high"]["iou50"],flush=True)
        metrics["INT8"]={k:score(data) for k,data in pooled.items()}
        peak=torch.cuda.max_memory_reserved()>>20
    blockers=summary(old,new,metrics,out)
    write(out/"report.json",dict(version=VERSION,weight=meta["best"],size=size,threshold=.35,
        test=PINS["holdout-all/test.json"],predictions=digest(out/"predictions.jsonl"),
        countries=metrics,blockers=blockers,min_free_mib=low,peak_reserved_mib=peak,
        validation_only=True,approved=[],requires=["independent road negatives","business replay",
        "signed country release","post-release verification"]))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for k in ("v3","rc4","fit","out"):
        parser.add_argument(k,type=Path)
    args=parser.parse_args()
    roots=[local_root(d) for d in (args.v3,args.rc4,args.fit)]
    if args.out.name in ("",".",".."):
        raise ValueError("fresh output required")
    path=local_root(args.out.parent)/args.out.name
    path.mkdir()
    config(path)
    evaluate(*roots,path)
