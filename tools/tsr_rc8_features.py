"""Local training-only DINOv2 features, including POS too close to uncertain panels for detection."""
import argparse
from collections import Counter, defaultdict
from pathlib import Path
import json
import os
import numpy as np

from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked
from tsr_rc4_full import encode, parse
from tsr_rc8_gt import VERSION, new_dir, pad, intersects
from tsr_rc8_stage import GT
from tsr_rc8_review import road, REAL
from tsr_v4_faces import Encoder, crop
from tsr_v4_train import DINO

BACKBONE = {"model.safetensors":"ae1e99fcefd534ed978cdeb8326f08030c96e28b7a81ffcbc98a857c84d14be1",
            "config.json":"1809f83e3bdb1609a501a610ad4a742f4fd8ae44d72ca4aa0df52d1f2ac8628d"}
SCRIPT = Path(__file__).resolve()


def encoder(device):
    for name,pin in BACKBONE.items():
        if digest(DINO/name)!=pin:
            raise ValueError("DINO version mismatch")
    return Encoder(DINO,device)


def archive(base,v,w):
    meta=json.loads(checked(base,"gt02/complete.json",GT))
    ledger=checked(base,"gt02/ledger.jsonl",meta["ledger"])
    supplements=checked(base,"gt02/positive.jsonl",meta["manifest"])
    needed=defaultdict(set)
    for r in map(json.loads,supplements.splitlines()):
        if r["kind"] in ("boundary","mixed","tiny"):
            needed[r["sha"]].update(r["ids"])
        else:
            needed[r["sha"]].add(r["ids"][0])
    skip={r["sha"] for r in json.loads(checked(w,"real-training.json",REAL)) if r["split"]!="train"}
    skip.update(r["sha"] for r in road(base,"test"))
    for r in map(json.loads,ledger.splitlines()):
        k=r["sha"]
        only=set(r.get("face_only",[]))
        if k not in needed and not only:
            continue
        if k in skip or r["status"] not in ("train","no_safe_context") or r["country"]=="RO":
            raise ValueError("non-training crop")
        p=Path(r["path"])
        xml=checked(v/"raw",p.with_suffix(".xml"),r["xml_sha"])
        pos,unknown=parse(xml,r["size"])
        for i in sorted(needed[k]|only):
            box=list(map(round,pos[i][1:]))
            if min(box[2]-box[0],box[3]-box[1])<5:
                continue
            if any(intersects(box,u) for u in unknown):
                raise ValueError("uncertain foreground")
            # Never include a neighbouring uncertain label, even as context.
            margin=0 if i in only or unknown else .16
            yield dict(sha=k,country=r["country"],path=str(v/"raw"/p),box=box,pad=margin,
                       split="train",origin="face_only" if i in only else "extra_xml",
                       group=str(p.parent),label="front")


def chips(base,folder):
    import re
    for name in folder:
        if not re.fullmatch("chips[0-9]+",name):
            raise ValueError("bad training board")
        lock=json.loads((base/name/"frozen.json").read_bytes())
        if not lock["training_only"] or lock["mode"]!="chip":
            raise ValueError("wrong board")
        rows=json.loads(checked(base,name+"/mapping.json",lock["records"]))
        training={r["sha"]:r for r in road(base,"train")}
        for i,r in enumerate(rows):
            row=training[r["sha"]]
            if (r["split"]!="train" or r["index"]!=i
                    or any(row[k]!=r[k] for k in ("source","path","country"))):
                raise ValueError("review frame mismatch")
            day=re.search(r"/(2026[0-9]{4})",r["source"])[1]
            yield dict(sha=r["sha"],country=r["country"],path=r["path"],box=r["box"],pad=.16,
                       origin=name,index=i,group=r["country"]+"/"+day,split="train",label=None)


def extract(base,v,w,out,boards):
    if os.environ.get("CUDA_VISIBLE_DEVICES")!="":
        raise RuntimeError("CPU-only")
    import cv2
    import torch
    cv2.setNumThreads(1)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    model=encoder("cpu")
    rows=list(chips(base,boards) if boards else archive(base,v,w))
    if not rows:
        raise ValueError("empty encoded corpus")
    features=[]
    batch=[]
    previous=None
    for n,r in enumerate(rows,1):
        if previous!=r["sha"]:
            p=Path(r["path"])
            root=v/"raw" if not boards else base
            raw=checked(root,p,r["sha"])
            bgr=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
            previous=r["sha"]
        batch.append(crop(bgr,r["box"],r["pad"]))
        if len(batch)==16 or n==len(rows):
            features.append(model.encode(batch))
            batch.clear()
        if n%250==0:
            print(n,len(rows),flush=True)
    matrix=np.concatenate(features)
    if matrix.shape!=(len(rows),768) or not np.isfinite(matrix).all():
        raise ValueError("invalid descriptors")
    np.save(out/"features.npy",matrix)
    (out/"regions.jsonl").write_bytes(b"".join(encode(r) for r in rows))
    info=dict(gt=GT,version=VERSION,backbone=BACKBONE,source=digest(SCRIPT),
              samples=Counter(r["origin"] for r in rows),features=digest(out/"features.npy"),
              ledger=digest(out/"regions.jsonl"),boards=boards,training_only=True)
    (out/"complete.json").write_bytes(encode(info))
    print(info["samples"],digest(out/"complete.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("v","w","out"):
        p.add_argument(k,type=Path)
    p.add_argument("boards",nargs="*")
    a=p.parse_args()
    extract(local_root(Path.cwd()),local_root(a.v),local_root(a.w),new_dir(a.out),a.boards)
