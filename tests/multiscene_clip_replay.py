"""Read-only Clip regression. Missing human votes never count as negatives."""
import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
import numpy as np
import scene_mining as mining
import scene_language as language
import fusion_clients
from perception_fusion import Fusion,VERSION
from tsr_rc3_local import local_root
from tsr_acceptance import metric


def labelled(root):
    directory=root/"calibration/truck100"
    batch=json.loads((directory/"batch.json").read_bytes())
    def connect(path):
        return closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True,timeout=3))
    with connect(directory/"votes.sqlite3") as db:
        approved={u:d for u,d in db.execute("SELECT uid,decision FROM votes ORDER BY revision")}
    with connect(root/"clips.db") as db:
        db.row_factory=sqlite3.Row
        for ref in batch["rows"]:
            uid=ref["uid"]
            if approved.get(uid) not in ("yes","no"):
                continue
            record=db.execute("""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
                FROM clips c JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
                JOIN detail d ON c.id=d.id WHERE c.active=1 AND c.id=?""",(uid,)).fetchone()
            if not record or ref["source_hash"]!=record["src_hash"] or ref["split"]!="test":
                raise ValueError("changed independent Clip")
            clip=mining._record(record)
            if [f.get("source_sha256") for f in clip["frames"]]!=ref["frames"]:
                raise ValueError("changed validation frames")
            yield clip,approved[uid]=="yes"


def run(root):
    from ultralytics import YOLO
    from perception_visual import VisualEngine
    import cv2
    import torch
    torch.set_num_threads(1)
    cv2.setNumThreads(1)
    samples=list(labelled(root))
    plan=language.plan_scene("前方货车")
    cwd=Path.cwd()
    detector=YOLO("/opt/ad_mining/yolov8s-worldv2.pt")
    try:
        os.chdir("/opt/ad_mining")
        detector.set_classes(["truck"])
    finally:
        os.chdir(cwd)
    verifier=VisualEngine({"truck":"truck"},"cpu")
    def small(image,labels):
        if labels!={"truck":"truck"}:
            raise ValueError("unexpected vocabulary")
        out,=detector.predict(np.asarray(image)[:,:,::-1].copy(),imgsz=640,conf=.25,device="cpu",verbose=False,save=False)
        return [dict(label="truck",box=[round(v) for v in (l,t,r,b)],score=float(s))
                for l,t,r,b,s,k in out.boxes.data.tolist() if min(r-l,b-t)>=7]
    def large(image,labels):
        return verifier.detect(image,.25)
    rows=[]
    for clip,yes in samples:
        model=Fusion(large,small)
        baseline=bool(language.language_events(clip,plan))
        extra=fusion_clients.clip_review(clip,plan,model,Counter())
        rows.append(dict(uid=clip["uid"],truth=yes,baseline=baseline,with_review=bool(baseline or extra),
                         stamp=clip["source_hash"],calls=dict(model.counts)))
        print(clip["uid"][:8],rows[-1]["calls"],flush=True)
    def stats(k):
        return metric(sum(r["truth"] and r[k] for r in rows),sum(not r["truth"] and r[k] for r in rows),
                      sum(r["truth"] and not r[k] for r in rows))
    return dict(version=VERSION,diagnostic_only=True,approved=[],expected=100,judged=len(rows),
                negatives=sum(not x["truth"] for x in rows),baseline=stats("baseline"),
                with_review=stats("with_review"),rows=rows)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    a=parser.parse_args()
    if os.getenv("CUDA_VISIBLE_DEVICES")!="" or not os.statvfs("/mnt/done_data_new").f_flag&os.ST_RDONLY:
        raise ValueError("requires CPU and read-only inputs")
    local_root(Path.cwd())
    data=run(a.root)
    with open("clip-report.json","x") as f:
        json.dump(data,f,allow_nan=False,indent=2)
