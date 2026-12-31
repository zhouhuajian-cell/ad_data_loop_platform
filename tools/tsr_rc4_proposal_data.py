"""Mine model errors only inside the verified detector-training partition, off GPU."""
from collections import defaultdict
from pathlib import Path
import argparse
import hashlib
import io
import json
import os
import time
import sys
import xml.etree.ElementTree as ET

from tsr_rc4_tiles import checked, PINS, sha
from tsr_rc3_local import local_root
from tsr_rc4_full import views
from tsr_country import digest
from tsr_geometry import bounds
from tsr_mining import candidates, iou, CLASSES
from tsr_v4 import PARENT

PILOT="6d226fc33e08b9dff5237c8c107d44dd6f9aaf9ad213e812cf77e724416d966f"


def choose(v,data,limit):
    meta=json.loads((data/"prepare.json").read_bytes())
    if meta["pins"]!=PINS or meta["pilot_per_country"] or not 1<=limit<=1024:
        raise ValueError("invalid training inputs")
    source=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    hold={r["sha"] for group in json.loads(checked(v,"holdout-all/test.json",PINS["holdout-all/test.json"])).values()
          for r in group}
    pool=defaultdict(lambda:defaultdict(list))
    for line in checked(data,"manifest.jsonl",meta["manifest_sha"]).splitlines():
        row=json.loads(line)
        if row["split"]!="train" or row["kind"]!="full":
            continue
        key=row["sha"]
        if (key in hold or source[key]["split"]!="train" or row["path"]!=source[key]["path"]
                or row["country"]!=source[key]["country"] or key!=row["image_sha"]):
            raise ValueError("unverified source")
        group=sha(str(Path(row["path"]).parent).encode())
        pool[row["country"]][group].append(dict(row,group=group))
    selected=[]
    for cc,groups in sorted(pool.items()):
        for items in groups.values():
            items.sort(key=lambda r:sha(("proposal-"+r["sha"]).encode()))
        # Spread captures before selecting repeated frames of the same road.
        members=[r for _,r in sorted(((i,r) for g in groups.values() for i,r in enumerate(g)),
                                     key=lambda ir:(ir[0],ir[1]["sha"]))]
        selected.extend(members[:limit])
    return sorted(selected,key=lambda r:sha(("order-"+r["sha"]).encode()))


def fuse(primary,detail):
    output=[]
    for rows,others,main in [(primary,detail,True),(detail,primary,False)]:
        for hit in rows:
            overlap,score=max(((iou(hit["box"],o["box"]),o["score"]) for o in others),default=(0.,0.))
            if not main and overlap>=.50:
                continue
            output.append(dict(hit,primary=main,detail=not main,other_score=score if overlap>0 else 0.,
                               other_iou=overlap))
    return output


def mine(v,data,pilot,out,limit):
    from PIL import Image
    import numpy as np
    import cv2
    import torch
    from ultralytics import YOLO
    torch.set_num_threads(6)
    torch.set_num_interop_threads(1)
    cv2.setNumThreads(1)
    files=[v/"tsr_sign_global_v3.pt",pilot/"fit/weights/last.pt"]
    if [digest(f) for f in files]!=[PARENT,PILOT]:
        raise ValueError("training proposal models changed")
    models=[YOLO(str(x)) for x in files]
    if any(m.names!=dict(enumerate(CLASSES)) for m in models):
        raise ValueError("unexpected class order")
    samples=choose(v,data,limit)
    selected=out/"training.json"
    selected.write_text(json.dumps([r["sha"] for r in samples]))
    cutoff=.10
    def infer(model,image):
        result,=model.predict(image,imgsz=960,batch=1,device="cpu",conf=cutoff,save=False,verbose=False)
        return result.boxes.data.cpu().tolist()
    count=0
    start=time.monotonic()
    with (out/"training.jsonl").open("x") as log:
        for i,r in enumerate(samples):
            data_bytes=checked(data,"images/train/"+r["name"]+".jpg",r["sha"])
            im=cv2.imdecode(np.frombuffer(data_bytes,np.uint8),cv2.IMREAD_COLOR)
            h,w=im.shape[:2]
            if [w,h]!=r["size"]:
                raise ValueError("original image dimensions changed")
            xml=ET.fromstring(checked(v/"raw",Path(r["path"]).with_suffix(".xml"),r["xml_sha"]))
            gt=[dict(box=bounds(obj.attrib)) for obj in xml.findall(".//TrafficSign/Object")]
            if not gt or len(gt)!=r["boxes"]:
                raise ValueError("incorrect truth")
            primary=candidates(infer(models[0],im),cutoff)
            tiles=[]
            for x,y,u,d in views(w,h):
                for l,t,a,b,s,c in infer(models[1],im[y:d,x:u].copy()):
                    tiles.append([l+x,t+y,a+x,b+y,s,c])
            hits=fuse(primary,candidates(tiles,cutoff))
            count+=len(hits)
            print(json.dumps(dict(sha=r["sha"],group=r["group"],cc=r["country"],gt=gt,hits=hits,
                                  width=w,height=h),allow_nan=False),file=log,flush=True)
            if i%25==0:
                print(i+1,len(samples),count,round(time.monotonic()-start,1),flush=True)
    (out/"prepared.json").write_text(json.dumps(dict(version="tsr-proposals-rc4-1",parent=PARENT,
        pilot=PILOT,source=PINS,selection=digest(selected),frames=len(samples),proposals=count,
        cutoff=cutoff,sha256=digest(out/"training.jsonl"),training_only=True,
        script=digest(Path(__file__))),indent=2))


if __name__=="__main__":
    args=argparse.ArgumentParser()
    for k in ("v","data","pilot","out"):
        args.add_argument(k,type=Path)
    args.add_argument("--limit",type=int,default=128)
    a=args.parse_args()
    if a.out.name in ("",".",".."):
        raise ValueError("new output required")
    out=local_root(a.out.parent)/a.out.name
    out.mkdir()
    os.environ.update(YOLO_CONFIG_DIR=str(out/"cache"),CUDA_VISIBLE_DEVICES="",YOLO_OFFLINE="true",
                      YOLO_AUTOINSTALL="false",MPLCONFIGDIR=str(out/"cache"),HF_HUB_OFFLINE="1")
    mine(local_root(a.v),local_root(a.data),local_root(a.pilot),local_root(out),a.limit)
