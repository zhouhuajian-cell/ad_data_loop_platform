"""Freeze traffic-sign source samples and run all frozen detectors once on CPU."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_country import COUNTRIES,Release,digest


def freeze(sources,root,limit):
    folders=json.loads(sources.read_bytes())
    if set(folders)!=set(COUNTRIES):
        raise ValueError("nine source lists required")
    root.mkdir(parents=True,exist_ok=False)
    seen=set()
    for cc,paths in folders.items():
        d=root/cc
        d.mkdir()
        paths=[p for folder in paths for p in Path(folder).rglob("*.xml")]
        paths.sort(key=lambda f:hashlib.sha256(str(f).encode()).digest())
        def sample(xml):
            blob=xml.read_bytes()
            record=ET.fromstring(blob)
            if record.find(".//TrafficSign") is None:
                return None
            objects=[o.attrib for o in record.findall(".//TrafficSign/Object")
                     if o.get("labelType","POS")=="POS" and o.get("isVirtualScene","false")!="true"]
            jpg=xml.with_suffix(".jpg")
            raw=jpg.read_bytes()
            key=hashlib.sha256(raw).hexdigest()
            (d/(key+".jpg")).write_bytes(raw)
            (d/(key+".xml")).write_bytes(blob)
            return dict(sha=key,group=str(jpg.parent),path=str(jpg),objects=objects,
                        xml=hashlib.sha256(blob).hexdigest())
        with ThreadPoolExecutor(3) as pool:
            rows=[row for row in pool.map(sample,paths[:limit]) if row]
        for r in rows:
            if r["sha"] in seen:
                raise ValueError("duplicate image across or within sets")
            seen.add(r["sha"])
        (d/"set.json").write_text(json.dumps(rows,ensure_ascii=False),encoding="utf8")


def predict(root,manifest):
    import cv2
    import torch
    import perception_engine
    if torch.cuda.is_available() or perception_engine.core.service_endpoint():
        raise RuntimeError("CPU replay requires CUDA_VISIBLE_DEVICES=-1 and no worker socket")
    release=Release(manifest,manifest.parent.name,evaluation=True)
    models={}
    for key,record in release.data["detectors"].items():
        file=release.root/record["file"]
        if digest(file)!=record["sha256"]:
            raise ValueError("detector has changed")
        models[key]=perception_engine.detector(str(file))
    for cc in COUNTRIES:
        p=root/cc
        data={}
        for row in json.loads((p/"set.json").read_bytes()):
            im=cv2.imread(str(p/(row["sha"]+".jpg")))
            data[row["sha"]]={k:m.predict(im,device="cpu",imgsz=960,conf=.25,verbose=False)[0].boxes.data.cpu().tolist()
                              for k,m in models.items()}
        with (p/"pred.json").open("x") as f:
            json.dump(data,f)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for name in ("sources","root","manifest"):
        cli.add_argument(name,type=Path)
    cli.add_argument("--limit",type=int,default=48)
    args=cli.parse_args()
    freeze(args.sources,args.root,args.limit)
    predict(args.root,args.manifest)
