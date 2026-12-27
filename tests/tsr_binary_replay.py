"""Run a frozen binary decision on fixed detector outputs. No classifier IDs used."""
import argparse
import os
from pathlib import Path
import json
import sys
from collections import defaultdict,Counter
import time
import numpy as np

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
from tsr_binary import load
from perception_engine import binary_signs
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked,PINS
from tsr_country import digest
from tsr_mining import candidates
from tsr_acceptance import score
from tsr_v4_faces import Encoder,crop
from tsr_v4_train import DINO
from tsr_rc4_chain import wait_for


def replay(v,source,fit,pin,dest,unit=None,full=False):
    import cv2
    import torch
    if torch.cuda.is_available() or os.getenv("CUDA_VISIBLE_DEVICES")!="":
        raise ValueError("CPU only")
    if digest(DINO/"model.safetensors")!="ae1e99fcefd534ed978cdeb8326f08030c96e28b7a81ffcbc98a857c84d14be1":
        raise ValueError("DINO drift")
    params=load(fit/"face.npz",pin)
    cv2.setNumThreads(1)
    torch.set_num_threads(1)
    net=Encoder(DINO,"cpu")
    test=json.loads(checked(v,"holdout-all/test.json",PINS["holdout-all/test.json"]))
    expected=[(k,r["sha"]) for k,items in test.items() for r in sorted(items,key=lambda row:row["sha"])[:None if full else 32]]
    results=defaultdict(dict)
    routes=Counter()
    with (source/"evidence.jsonl").open("rb") as stream,(dest/"evidence.jsonl").open("x") as log:
        for i,(cc,key) in enumerate(expected):
            start=stream.tell()
            line=stream.readline()
            while not line.endswith(b"\n"):
                stream.seek(start)
                if not unit or (source/"report.json").is_file():
                    raise ValueError("incomplete detector evidence")
                import subprocess
                if subprocess.check_output(["systemctl","show",unit,"--property=ActiveState","--value"],text=True).strip()!="active":
                    raise ValueError("detector replay failed")
                time.sleep(5)
                line=stream.readline()
            r=json.loads(line)
            if r["sha"]!=key or r["country"]!=cc or r["raw"] is None:
                raise ValueError("mismatched source sequence")
            pixels=checked(v,"holdout-all/"+key+".jpg",key)
            image=cv2.imdecode(np.frombuffer(pixels,np.uint8),cv2.IMREAD_COLOR)
            hits=candidates(r["raw"],.10)
            vectors=net.encode([crop(image,h["box"]) for h in hits]) if hits else np.empty((0,768))
            if hits:
                auto,review=binary_signs(hits,vectors,params)
            else:
                auto,review=[],[]
            for h in auto+review:
                routes[h["face_reason"]]+=1
            candidate=dict(primary=r["hits"],loose=hits,binary=auto)
            results[cc][key]=candidate
            print(json.dumps(dict(sha=key,country=cc,auto=auto,review=review)),file=log,flush=True)
            if i%32==0:
                print(i,len(expected),flush=True)
    if unit:
        wait_for(source/"report.json",unit)
    ref=json.loads((source/"report.json").read_bytes())
    if full and ref["selection"]!=PINS["holdout-all/test.json"]:
        raise ValueError("wrong full benchmark")
    if ref["test"]!=PINS["holdout-all/test.json"] or not ref["sweep"] or ref["size"] not in (1280,1408,1536):
        raise ValueError("wrong operating point")
    report=dict(binary=pin,checkpoint=ref["weight"],source=digest(source/"evidence.jsonl"),countries={},
                routes=routes,approved=[],diagnostic_only=True)
    agg=defaultdict(list)
    for cc,items in test.items():
        local=defaultdict(list)
        for entry in items:
            if entry["sha"] not in results[cc]:
                continue
            for mode,hits in results[cc][entry["sha"]].items():
                local[mode].append((entry["objects"],hits))
        report["countries"][cc]={name:score(rows) for name,rows in local.items()}
        if cc!="RO":
            for name,rows in local.items():
                agg[name].extend(rows)
    report["countries"]["INT8"]={name:score(rows) for name,rows in agg.items()}
    for cc,metrics in report["countries"].items():
        for k,b in (("primary","rc5"),("loose","confidence_0.1")):
            if metrics[k]["iou50"]!=ref["countries"][cc][b]["iou50"]:
                raise ValueError("baseline drift")
    (dest/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("v3","source","fit","out"):
        p.add_argument(k,type=Path)
    p.add_argument("--pin",required=True)
    p.add_argument("--unit")
    a=p.parse_args()
    if a.out.name in ("",".",".."):
        raise ValueError("expected new output")
    root=local_root(a.out.parent)/a.out.name
    root.mkdir()
    replay(local_root(a.v3),local_root(a.source),local_root(a.fit),a.pin,local_root(root),a.unit)
