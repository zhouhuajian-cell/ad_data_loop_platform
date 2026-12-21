"""Matched speed sign detection on annotated images, independent of the cleaning pool."""
import argparse, json, time
from pathlib import Path
import xml.etree.ElementTree as ET
import cv2
from perception_pipeline import SIGN_MODEL, model_identity
from ultralytics import YOLO


def iou(a,b):
    x,y,r,t=a
    u,v,w,h=b
    inter=max(0,min(r,w)-max(x,u))*max(0,min(t,h)-max(y,v))
    return inter/max(.001,(r-x)*(t-y)+(w-u)*(h-v)-inter)


def measure(gt,detections):
    available=list(gt)
    hit=0
    for d in sorted(detections,key=lambda x:-x[4]):
        if not available:break
        best=max(available,key=lambda g:iou(g,d[:4]))
        if iou(best,d[:4])>=.5:
            hit+=1
            available.remove(best)
    return [hit,len(detections)-hit,len(gt)-hit]


def run(root,out):
    from ultralytics.utils import DEFAULT_CFG_DICT
    precision={"quantize":16} if "quantize" in DEFAULT_CFG_DICT else {"half":True}
    model=YOLO(SIGN_MODEL)
    inputs=sorted(root.glob("*.xml"))
    with out.open("w") as f:
        for i in range(0,len(inputs),4):
            group=inputs[i:i+4]
            images=[cv2.imread(str(p.with_suffix(".jpg"))) for p in group]
            rows=[]
            for p in group:
                nodes=ET.parse(p).find("LabelInfo/TrafficSign")
                if nodes is None or int(nodes.get("Amount"))!=len(nodes.findall("Object")):raise ValueError(str(p))
                gt=[[float(n.attrib[k]) for k in ("edgePts00X","edgePts00Y","edgePts01X","edgePts01Y")]
                    for n in nodes.findall("Object") if n.get("type")=="MAXSPEED" and n.get("isVirtualScene")!="true"]
                rows.append(dict(path=str(p),gt=gt,model=model_identity(SIGN_MODEL)))
            for size in (960,1280):
                start=time.time()
                results=model.predict(images,conf=.25,imgsz=size,batch=len(images),device=0,verbose=False,**precision)
                for row,r in zip(rows,results):
                    det=[d[:5] for d in r.boxes.data.cpu().tolist() if d[5]==0 and min(d[2]-d[0],d[3]-d[1])>=8]
                    row[str(size)]=dict(boxes=det,counts=measure(row["gt"],det),batch_seconds=time.time()-start)
            for row in rows:print(json.dumps(row),file=f)
            f.flush()


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("output",type=Path)
    a=parser.parse_args()
    run(a.root,a.output)
