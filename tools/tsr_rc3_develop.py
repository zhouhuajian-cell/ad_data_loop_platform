"""Use only training-side boxes and reserved development days. Never open a test prediction."""
from pathlib import Path
import sys
import json
import cv2
import numpy as np
import torch
from tsr_training_guard import training_lease
from tsr_country import digest
from tsr_v4_train import DINO,read
from tsr_rc3_classifier import ContextVerifier
from tsr_v3_mine import free


def encode(v,old):
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    torch.cuda.set_per_process_memory_fraction(.42)
    net=ContextVerifier("faces.npz",DINO,"cuda","rear.npz")
    sources=read(v/"sources.json")["selected"]
    rows=read(old/"development.json")
    blocked={r["sha"] for r in read("real-training.json")}
    approved={key for key,r in read(old/"selected.json").items() if r["subset"]=="dev"}
    if {k for k,g,h in rows}!=approved or approved & blocked:
        raise ValueError("development set mismatch")
    for i,(key,gt,hits) in enumerate(rows):
        if i%80==0:
            print(i,free(),flush=True)
            if free()<2600:
                raise RuntimeError("GPU headroom")
        info=sources[key]
        path=v/"raw"/info["path"]
        if info["split"]!="train" or digest(path)!=key:
            raise ValueError("source mismatch")
        if not hits:
            continue
        image=cv2.imread(str(path))
        raw=[dict(box=h["detector_box"]) for h in hits]
        stats=net.predict(image,raw)
        for hit,z,item in zip(hits,stats,raw):
            hit["rear_margin"]=item["rear_margin"]
            hit["real_logits"]=z.tolist()
    Path("local-dev.json").write_text(json.dumps(rows))


if __name__=="__main__":
    from tsr_rc3_local import local_root
    local_root(Path.cwd())
    with training_lease():
        encode(Path(sys.argv[1]),Path(sys.argv[2]))
