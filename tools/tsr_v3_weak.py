"""Conservative weak-label supplementation. Screen on CPU without occupying the training GPU."""
from pathlib import Path
import os
import json
import sys
from collections import Counter
from PIL import Image
import xml.etree.ElementTree as ET

from tsr_country import digest
from tsr_mining import SignMiner, candidates, iou, CLASSES
from tsr_geometry import bounds
from train_tsr_sign_global_multi import map_coarse
from tsr_v3_eval_candidate import BASE


def consistent(targets, hits):
    # No extra detections or unmatched targets. Always keep original XML bounds.
    if not targets or len(targets)!=len(hits):
        return False
    remaining=list(hits)
    for target in targets:
        best=max(remaining,key=lambda hit:iou(target["box"],hit["box"]))
        if (iou(best["box"],target["box"])<.65 or best["tsr_class"]!=target["tsr_class"]):
            return False
        remaining.remove(best)
    return True


def screen():
    import torch
    import cv2
    from ultralytics import YOLO
    if torch.cuda.is_available():
        raise RuntimeError("CPU-only screening")
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    refs={}
    for tag in ("v1","v2"):
        name,sha=BASE[tag]
        path=Path("..")/name
        if digest(path)!=sha:
            raise ValueError("reference weight drift")
        refs[tag]=YOLO(str(path))
    banned=set(json.loads(Path("../sources.json").read_bytes())["selected"])
    for rows in json.loads(Path("../holdout-all/test.json").read_bytes()).values():
        banned.update(row["sha"] for row in rows)
    counts=Counter()
    records=[]
    for i,line in enumerate(Path("copies.jsonl").read_text().splitlines()):
        name,xh,sha=json.loads(line)
        if i%100==0:
            print(i,counts,flush=True)
        path=Path("raw")/name
        jpg=path.with_suffix(".jpg")
        if digest(jpg)!=sha or digest(path)!=xh:
            raise ValueError("prelabel source drift")
        if sha in banned:
            counts["duplicate"]+=1
            continue
        banned.add(sha)
        objs=ET.parse(path).findall(".//TrafficSign/Object")
        with Image.open(jpg) as im:
            try:
                targets=[dict(box=bounds(o.attrib,*im.size),tsr_class=CLASSES[map_coarse(o.attrib)])
                         for o in objs if o.get("labelType")=="POS" and o.get("isVirtualScene")!="true"]
            except (KeyError,ValueError):
                counts["geometry"]+=1
                continue
            if not targets or len(targets)!=len(objs) or any(min(r-x,b-y)<12 for x,y,r,b in (t["box"] for t in targets)):
                counts["uncertain_or_tiny"]+=1
                continue
            for model in refs.values():
                raw,=SignMiner.predict(model,[im],960,.25)
                if not consistent(targets,candidates(raw,.35)):
                    counts["disagreement"]+=1
                    break
            else:
                counts["accepted"]+=1
                records.append(dict(path=str(jpg.resolve()),sha=sha,targets=targets))
    assert sum(counts.values())==2770
    result=dict(counts=counts,accepted=records,source=digest(Path("copies.jsonl")),
                references={k:BASE[k][1] for k in refs})
    Path("screen.tmp").write_text(json.dumps(result))
    os.replace("screen.tmp","screen.json")
    print(counts,flush=True)


if __name__=="__main__":
    screen()
