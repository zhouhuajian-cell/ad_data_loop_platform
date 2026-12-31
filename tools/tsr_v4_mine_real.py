"""Mine actual overseas crops, restricted to the parent detector's training partition."""
from pathlib import Path
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor
import sys
import json
import hashlib
import xml.etree.ElementTree as ET

import cv2
import numpy as np
from tsr_geometry import bounds
from tsr_country import digest
from tsr_v4_train import read,SOURCE_PIN,TEST_PIN
from tsr_v3_mine import free
from tsr_training_guard import training_lease

V2="a9cc596b2898ef8564a1796630b702336254accc714c3573db8568c3630a7c0e"


def overlaps(box,other):
    x,y,r,b=box
    l,t,u,d=other
    return min(r,u)>max(x,l) and min(b,d)>max(y,t)


def candidates(v,old):
    if digest(v/'sources.json')!=SOURCE_PIN or digest(v/'holdout-all/test.json')!=TEST_PIN:
        raise ValueError("source pin mismatch")
    forbidden={row["sha"] for group in read(v/"holdout-all/test.json").values() for row in group}
    forbidden.update(read(old/"selected.json"))
    forbidden.update(read(v/"ro-diagnostic.json"))
    groups=defaultdict(list)
    for key,meta in read(v/"sources.json")["selected"].items():
        if meta['split']!='train' or meta['country'] not in "AT BR CZ DE ID RU SK TH".split() or key in forbidden:
            continue
        group=(meta["country"],'night' in meta["path"].lower())
        groups[group].append((key,meta))
    selected=[]
    for (cc,night),items in sorted(groups.items()):
        items.sort(key=lambda x:hashlib.sha256(("hard3"+x[0]).encode()).digest())
        selected+=items[:(260 if night else 430)]
    selected.sort(key=lambda x:hashlib.sha256(("order"+x[0]).encode()).digest())
    return selected


def mine(v,old):
    import torch
    from ultralytics import YOLO
    path=v/"../../tsr_sign_global_v2.pt"
    if digest(path)!=V2:
        raise ValueError("unexpected detector")
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    torch.cuda.set_per_process_memory_fraction(.25)
    model=YOLO(str(path))
    tasks=candidates(v,old)
    print(len(tasks),Counter(m["country"] for k,m in tasks),flush=True)
    def decode(item):
        key,meta=item
        file=v/"raw"/meta["path"]
        if digest(file)!=key:
            raise ValueError(key)
        im=cv2.imread(str(file))
        boxes=[]
        for obj in ET.parse(file.with_suffix(".xml")).findall(".//TrafficSign/Object"):
            if obj.get("labelType")!="POS" or obj.get('isVirtualScene')=='true':
                return None,[]
            boxes.append([round(n) for n in bounds(obj.attrib,im.shape[1],im.shape[0])])
        return im,boxes
    output=Path("regions")
    output.mkdir(exist_ok=True)
    excluded=[]
    with open('real-candidates.jsonl','x') as f,ThreadPoolExecutor(3) as pool:
        num=0
        for off in range(0,len(tasks),12):
            if free()<2400:
                raise RuntimeError("GPU reserve")
            block=tasks[off:off+12]
            for (key,meta),(im,truth) in zip(block,pool.map(decode,block)):
                if im is None:
                    excluded.append(key)
                    continue
                h,w=im.shape[:2]
                night='night' in meta['path'].lower()
                pred=model.predict(im,conf=.055,imgsz=960,batch=1,device=0,verbose=False)[0]
                if not pred.boxes.data.is_cuda:
                    raise RuntimeError("unexpected CPU")
                props=[(box,"xml",1.) for box in truth]
                for x,y,r,b,conf,_ in pred.boxes.data.cpu().tolist():
                    box=list(map(round,[x,y,r,b]))
                    if not any(overlaps(box,orig) for orig in truth):
                        props.append((box,"unmatched",conf))
                for box,origin,score in props:
                    x,y,r,b=box
                    if min(r-x,b-y)<14 or max(r-x,b-y)>5*min(r-x,b-y):
                        continue
                    patch=im[y:b,x:r]
                    sat=float(np.mean(np.ptp(patch,axis=2)>48))
                    gray=cv2.cvtColor(patch,cv2.COLOR_BGR2GRAY)
                    bright=float(np.mean(gray>160))
                    dark=float(np.mean(gray<90))
                    if origin=="xml" and sat>.23 and not night and (dark<.50 or bright<.015):
                        continue
                    dx,dy=(r-x)*.22,(b-y)*.22
                    area=im[max(0,round(y-dy)):min(h,round(b+dy)),max(0,round(x-dx)):min(w,round(r+dx))]
                    scale=100/max(area.shape[:2])
                    stamp=cv2.resize(area,None,fx=scale,fy=scale)
                    if not cv2.imwrite(str(output/(str(num)+".jpg")),stamp):
                        raise OSError("crop output failed")
                    print(json.dumps(dict(id=num,sha=key,country=meta["country"],night=night,box=box,
                        origin=origin,score=score,sat=sat,dark=dark,bright=bright)),file=f)
                    num+=1
            f.flush()
            if off%300==0:
                print(off,num,free(),flush=True)
    Path('excluded.json').write_text(json.dumps(excluded))
    print('done',len(tasks),num,'excluded',len(excluded))


if __name__=="__main__":
    from tsr_rc3_local import local_root
    local_root(Path.cwd())
    with training_lease():
        mine(Path(sys.argv[1]),Path(sys.argv[2]))
