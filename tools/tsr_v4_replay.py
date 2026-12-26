"""Frozen detection replay. No calibration, training, approvals or writes to source tasks."""
import io
import json
import hashlib
from pathlib import Path
import sys
import time
from collections import Counter

import cv2
from PIL import Image
import torch

import perception_engine as engine
from tsr_country import Release,digest
from tsr_training_guard import training_lease
from tsr_v3_mine import free
from tsr_mining import iou
from tsr_v4 import select
from tsr_acceptance import score
from tsr_v4_train import read,TEST_PIN,SOURCE_PIN


def replay(v,manifest):
    torch.set_num_threads(2)
    cv2.setNumThreads(1)
    torch.cuda.set_per_process_memory_fraction(.45)
    release=Release(manifest,manifest.parent.name,evaluation=True)
    runner=engine.offline_v4_signs(release)
    root=Path("review")/release.pin
    root.mkdir(parents=True,exist_ok=True)
    test=v/"holdout-all/test.json"
    if digest(test)!=TEST_PIN or digest(v/"sources.json")!=SOURCE_PIN:
        raise ValueError("changed inputs")
    holdout=read(test)
    isolated={r["sha"] for items in holdout.values() for r in items}
    supervised={r["sha"] for r in read("supervision.json")}
    used=set(read(v/"sources.json")["selected"]) | supervised
    for item in read("real-training.json"):
        if item["country"]=="RO" or item["split"] not in ("train","dev") or item["sha"] not in supervised:
            raise ValueError("invalid RC3 source")
    if supervised & set(read(v/"ro-diagnostic.json")):
        raise ValueError("RO overlap")
    if used & isolated or sum(map(len,holdout.values()))!=len(isolated):
        raise ValueError("leakage")
    for k,sha in runner.policy["artifacts"].items():
        if digest(Path(k))!=sha:
            raise ValueError("changed "+k)
    if set(holdout)!=set(release.data["routes"])|{"RO"}:
        raise ValueError("country set")
    low=free()
    count=0
    start=time.monotonic()
    def predict(src,key):
        nonlocal low,count
        if count%10==0:
            low=min(low,free())
            if low<2200:
                raise RuntimeError("GPU reserve")
        count+=1
        raw=src.read_bytes()
        if hashlib.sha256(raw).hexdigest()!=key:
            raise ValueError("source changed")
        with Image.open(io.BytesIO(raw)) as im:
            proposals=runner.collect(im,.35)
        if runner.model.predictor.device.type!="cuda":
            raise RuntimeError("CUDA required")
        return proposals
    report=dict(release=release.pin,diagnostic_only=True,approved=[],test=TEST_PIN,countries={},automatic={},decisions={})
    for cc,items in holdout.items():
        dest=root/(cc+".json")
        if dest.exists():
            raise FileExistsError("use an empty replay directory")
        else:
            proposals={r["sha"]:predict(v/"holdout-all"/(r["sha"]+".jpg"),r["sha"]) for r in items}
            dest.with_suffix(".tmp").write_text(json.dumps(proposals))
            dest.with_suffix(".tmp").replace(dest)
        if set(proposals)!={r["sha"] for r in items}:
            raise ValueError("incomplete country")
        pairs=[(r["objects"],select(proposals[r["sha"]],runner.policy)) for r in items]
        stats=score(pairs)
        report["countries"][cc]=stats
        report["automatic"][cc]=score([(gt,[h for h in hits if h["decision"]=="front"]) for gt,hits in pairs])
        report["decisions"][cc]=Counter(h["decision"] for raw in proposals.values() for h in raw)
        print(cc,len(items),stats["iou50"],stats["frame"],"free",low,flush=True)
        (root/"scores.json").write_text(json.dumps(report))
    diag=read(v/"ro-diagnostic.json")
    if used & set(diag) or digest(v/"ro-diagnostic.json")!=read(v/"diagnostic.json")["v2_error_sample"]:
        raise ValueError("diagnostic leakage or source change")
    stats=Counter()
    automatic=Counter()
    with (root/"ro.jsonl").open("w") as f:
        for i,(key,r) in enumerate(diag.items()):
            proposals=predict(Path(r["path"]),key)
            hits=select(proposals,runner.policy)
            for ref in r["refs"]:
                tag=ref["subset"]+"_"+ref["kind"]
                stats[tag+"_base"]+=1
                stats[tag+"_retained"]+=int(any(iou(ref["box"],h["box"])>=.5 for h in hits))
                automatic[tag+"_base"]+=1
                automatic[tag+"_retained"]+=int(any(h["decision"]=="front" and iou(ref["box"],h["box"])>=.5 for h in hits))
            print(json.dumps([key,proposals]),file=f)
            if i%100==0:
                print("RO diagnostic",i,"free",low,flush=True)
                f.flush()
    report.update(ro_retention=stats,ro_automatic=automatic,frames=count,seconds=time.monotonic()-start,
                  gpu=dict(minimum_free_mib=low,peak_reserved_mib=torch.cuda.max_memory_reserved()/2**20,oom=0))
    (root/"diagnostic.json").write_text(json.dumps(report,indent=2))
    print(stats,report["gpu"],flush=True)


if __name__=="__main__":
    with training_lease():
        replay(Path(sys.argv[1]),Path(Path("candidate.txt").read_text()))
