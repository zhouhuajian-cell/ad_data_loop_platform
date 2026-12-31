"""Post-freeze image-crop diagnostic. Visual weak labels cannot grant release approval."""
from pathlib import Path
from collections import Counter
import json
import importlib.util
import sys

import numpy as np
import cv2
import torch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from tsr_v4_train import DINO,read
from tsr_country import Release,digest,checked
from tsr_v4_faces import KINDS,FaceVerifier
from tsr_rc3_classifier import ContextVerifier
from tsr_v4 import grade


def run(old):
    if torch.cuda.is_available():
        raise ValueError("run challenge on isolated CPU")
    cv2.setNumThreads(1)
    torch.set_num_threads(3)
    pin=Path(Path("candidate.txt").read_text())
    model=Release(pin,pin.parent.name,evaluation=True)
    config=model.data["v4"]
    policy=read(checked(model.root,config["policy"]))
    if digest(Path("challenge.json"))!=policy["artifacts"]["challenge.json"]:
        raise ValueError("new data after freeze")
    baseline=read(Path((old/"candidate.txt").read_text()))
    for n in ("tsr_v4.py","tsr_v4_faces.py"):
        if digest(old/n)!=baseline["code"][n]:
            raise ValueError("legacy baseline changed")
    spec=importlib.util.spec_from_file_location("old_decisions",old/"tsr_v4.py")
    prior=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    previous=read(old/"policy.json")
    if any(digest(old/n)!=previous["artifacts"][n] for n in ("faces.npz","rear.npz")):
        raise ValueError("base weights changed")
    models=[("rc21",FaceVerifier(old/"faces.npz",DINO,rear=old/"rear.npz"),prior.grade,previous),
            ("rc3",ContextVerifier(checked(model.root,config["face"]),DINO,
                    rear=checked(model.root,config["rear"])),grade,policy)]
    indexed={}
    for cc in ["BR","TH"]:
        d=Path(cc)
        indexed[cc]=({r["sha"]:r for r in map(json.loads,open(d/"index.jsonl")) if "error" not in r},
                     list(map(json.loads,open(d/"proposals.jsonl"))))
    observed={t["sha"] for t in read("real-training.json")}
    result={}
    records=[]
    for i,item in enumerate(read("challenge.json")):
        cc=item.get("country","BR")
        bysha,crops=indexed[cc]
        region=crops[item["id"]]
        data=bysha[region["sha"]]
        if data["split"]!="holdout" or region["split"]!="holdout" or data["sha"] in observed:
            raise ValueError("not an untouched source")
        observed.add(data["sha"])
        p=Path(cc)/"holdout"/(data["packet"]+".jpg")
        if digest(p)!=data["sha"]:
            raise ValueError("source drift")
        im=cv2.imread(str(p))
        row=dict(sha=data["sha"],country=cc,box=region["box"],weak=item["kind"],day=data["day"])
        for version,verifier,judge,rule in models:
            hit=dict(box=region["box"],score=region["det"],detail=False)
            z,=verifier.predict(im,[hit])
            order=z.argsort()
            hit.update(face_kind=KINDS[int(z.argmax())],face_margin=float(z[0]-max(z[1:])),
                       class_gap=float(z[order[-1]]-z[order[-2]]))
            decision=judge(hit,rule)["decision"]
            row[version]=decision
            result.setdefault(cc+"_"+item["kind"],{}).setdefault(version,Counter())[decision]+=1
        records.append(row)
        if i%50==0:
            print(i,flush=True)
    Path("challenge-result.json").write_text(json.dumps(dict(release=model.pin,counts=result,rows=records),indent=2))
    print(result)


if __name__=="__main__":
    run(Path(sys.argv[1]))
