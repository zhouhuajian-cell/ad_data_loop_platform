"""Measure training-set difficulty once using the frozen RC10M single-view detector."""
from pathlib import Path
import json
import time

from rc11_common import (R, BASE, WEIGHTS_SHA, DATA_SHA, isolate, guard, lease, key, check,
                         read_train, read_real, save, verified, digest)


def iou(a, b):
    overlap = max(0, min(a[2],b[2])-max(a[0],b[0])) * max(0, min(a[3],b[3])-max(a[1],b[1]))
    areas = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1])
    return overlap / max(1e-9, areas - overlap)


def mine_row(name, country, wh, gt, det):
    if not gt:
        return dict(name=name, country=country, negative=True, conf=max([d[4] for d in det] or [0]))
    best = []
    w,h = wh
    for n,(cx,cy,bw,bh) in enumerate(gt):
        box = [(cx-bw/2)*w,(cy-bh/2)*h,(cx+bw/2)*w,(cy+bh/2)*h]
        edge = min(bw*w,bh*h)
        # Do not mine ambiguous/truncated tiny labels for repeated exposure.
        if edge < 10 or min(box[0],box[1],w-box[2],h-box[3]) < 2:
            continue
        overlaps = [(iou(d,box),d[4]) for d in det]
        score = max([s for ov,s in overlaps if ov>=.5] or [0])
        loc = max([ov for ov,s in overlaps] or [0])
        best.append((score,loc,n,edge))
    if not best:
        return dict(name=name,country=country,negative=False,excluded=True)
    conf,loc,index,edge = min(best)
    return dict(name=name,country=country,negative=False,conf=conf,iou=loc,index=index,edge=edge)


def run():
    isolate()
    import numpy as np
    import torch
    from torch.utils.data import DataLoader
    from ultralytics import YOLO
    from tsr_rc10_detector import Arm
    import cv2
    real, _ = read_train()
    rows = [r for r in real.values() if r['kind'] in ('full','negative')]
    check(len(rows)==32125, 'missing mining rows')
    verified(BASE, WEIGHTS_SHA)
    audit = json.loads((R/'audit.json').read_bytes())
    check(audit['dataset']==DATA_SHA and audit['train']==len(real), 'missing audit')
    root = R/'mine'
    root.mkdir(exist_ok=True)
    pin = key([WEIGHTS_SHA, DATA_SHA, digest(Path(__file__)), [r['name'] for r in rows]])
    if (root/'pin.json').exists():
        check(json.loads((root/'pin.json').read_bytes())==pin, 'mining drift')
    else:
        save(root/'pin.json',pin)

    class Dataset:
        def __init__(self, part):
            self.part = part

        def __len__(self):
            return len(self.part)

        def __getitem__(self, i):
            row = self.part[i]
            data, labels = read_real(row)
            im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            return im, labels

    def identity(obj):
        return obj

    results = []
    start = time.monotonic()
    with lease(), torch.inference_mode():
        model = YOLO(str(BASE))
        Arm('rc10m').check(model.model)
        for start_at in range(0,len(rows),2048):
            part = rows[start_at:start_at+2048]
            path = root/('%06d.json'%start_at)
            if path.is_file():
                chunk = json.loads(path.read_bytes())
            else:
                loader = DataLoader(Dataset(part),batch_size=None,num_workers=3,collate_fn=identity,prefetch_factor=3)
                chunk = []
                for row,(im,labels) in zip(part,loader):
                    pred, = model.predict(im,device=0,imgsz=1536,batch=1,conf=.025,iou=.7,verbose=False,save=False)
                    check(pred.boxes.data.is_cuda, 'CPU fallback')
                    item = mine_row(row['name'],row['country'],im.shape[1::-1],labels,pred.boxes.data.cpu().tolist())
                    chunk.append(item)
                    if len(chunk)%256==0:
                        print(start_at+len(chunk), len(rows), round(time.monotonic()-start,1),guard(),flush=True)
                save(path,chunk)
            check([x['name'] for x in chunk]==[x['name'] for x in part], 'mining coverage')
            results.extend(chunk)
    stats = dict(count=len(results), sha=key(results), pin=pin,
                 misses=sum(not x['negative'] and x.get('conf')==0 for x in results),
                 negative_hits=sum(x['negative'] and x['conf']>0 for x in results))
    save(root/'all.json', results)
    save(root/'done.json', stats)
    print(stats)


if __name__=='__main__':
    run()
