"""Read a reviewed mining task without writing to it or consulting predicted classes."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3

from road_feedback import LABELS


def snapshot(folder,train_groups):
    cfg=json.loads((folder/"config.json").read_bytes())
    if cfg.get("mode")!="object" or cfg.get("validation_only") or cfg.get("paint_trial") or cfg.get("target"):
        raise ValueError("unsupported review source")
    dbpath=folder.parent/"learning.sqlite3"
    with closing(sqlite3.connect(dbpath.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        decisions={(key,label):answer for key,label,answer in db.execute(
            "SELECT sha,label,answer FROM decisions WHERE job=? ORDER BY revision",(folder.name,))}
    batch=[]
    for row in json.loads((folder/"rows.json").read_bytes()):
        key=row["sha256"]
        truth={label:int(decisions[key,label]=="yes") for label in LABELS
               if decisions.get((key,label)) in ("yes","no")}
        if not truth:
            continue
        path=row["path"]
        source,sep,_=path.partition("/.ad-ref-v1/")
        if not sep or not source.lower().endswith(".vin"):
            raise ValueError("expected versioned VIN source")
        group=Path(source).stem.rsplit("_",1)[0]
        batch.append(dict(sha256=key,path=path,group=group,truth=truth,hits=row["hits"],
                          split="train" if group in train_groups else "holdout"))
    if not train_groups or not train_groups<{r["group"] for r in batch}:
        raise ValueError("supply reviewed training groups and leave groups for the holdout")
    return batch


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--train-group",action="append",required=True)
    args=p.parse_args()
    os.environ.update(CUDA_VISIBLE_DEVICES="-1",HF_HUB_OFFLINE="1",AD_VIN_DISK_CACHE="0")
    if os.getenv("PERCEPTION_SOCKET") or os.getenv("PERCEPTION_REQUIRE_SERVICE")=="1":
        raise RuntimeError("offline CPU extraction required")
    import numpy as np
    import torch
    from perception_objects import ObjectEncoder,read_image
    torch.set_num_threads(2)
    cases=snapshot(args.folder,set(args.train_group))
    args.output.mkdir(parents=True,exist_ok=False)
    model=ObjectEncoder({})
    for i in range(0,len(cases),4):
        batch=cases[i:i+4]
        images=[]
        for r in batch:
            raw,im,_=read_image(r["path"])
            if hashlib.sha256(raw).hexdigest()!=r["sha256"]:
                raise ValueError("source changed")
            images.append(im)
        vectors=model.features(images).detach().cpu().numpy()
        if vectors.shape!=(len(batch),1152) or not np.isfinite(vectors).all():
            raise ValueError("invalid embedding batch")
        for r,x in zip(batch,vectors):
            np.save(args.output/(r["sha256"]+".npy"),x,allow_pickle=False)
    (args.output/"cases.json").write_text(json.dumps(cases),encoding="utf8")


if __name__=="__main__":
    main()
