"""Run a frozen proposal experiment after fitting and after the primary GPU queue."""
import argparse
from collections import defaultdict
import io
import json
import os
from pathlib import Path
import sys

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
import numpy as np
from tsr_acceptance import score
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_chain import wait_for
from tsr_rc4_full import views
from tsr_rc4_tiles import PINS, checked, sha
from tsr_rc4_proposal_features import processor, attach, FACE
from tsr_rc4_proposal_data import fuse, PILOT
from tsr_training_guard import training_lease
from tsr_mining import candidates, CLASSES
from tsr_v4 import PARENT


def build(v,features,out):
    import tsr_rc4_rerank as learning
    info=json.loads((features/"info.json").read_bytes())
    m=info["source"]
    if (m["source"]!=PINS or m["parent"]!=PARENT or m["pilot"]!=PILOT or info["face"]!=FACE
            or not m["training_only"] or m["cutoff"]!=.10 or digest(features/"roi.npy")!=info["matrix"]):
        raise ValueError("unexpected training features")
    examples=[json.loads(line) for line in checked(features,"rows.jsonl",info["rows"]).splitlines()]
    matrix=np.load(features/"roi.npy",allow_pickle=False)
    src=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    if (len(examples)!=m["frames"] or len({r["sha"] for r in examples})!=len(examples)
            or len(matrix)!=m["proposals"]):
        raise ValueError("incomplete proposals")
    for row in examples:
        origin=src[row["sha"]]
        if (origin["split"]!="train" or row["cc"]!=origin["country"]
                or row["group"]!=sha(str(Path(origin["path"]).parent).encode())):
            raise ValueError("invalid training origin")
    params=learning.train(examples,matrix)
    np.savez(out/"rank.npz",**params)
    metadata=dict(version="tsr-rank-rc4-1",training=digest(features/"info.json"),pilot=PILOT,
                  raw_cutoff=.10,head=digest(out/"rank.npz"),face=FACE,test=PINS["holdout-all/test.json"],
                  validation_only=True,script=digest(Path(__file__)),learner=digest(Path(learning.__file__)))
    for key in ("train_metrics","dev_metrics"):
        metadata[key]=json.loads(str(params[key]))
    metadata["threshold"]=float(params["threshold"])
    (out/"frozen.json").write_text(json.dumps(metadata,indent=2,allow_nan=False))
    print("frozen",metadata["threshold"],metadata["dev_metrics"],flush=True)


def replay(v,full,face,out):
    from PIL import Image
    import cv2
    import torch
    import tsr_rc4_rerank as learning
    desc=json.loads((out/"frozen.json").read_bytes())
    if (digest(out/"rank.npz")!=desc["head"] or digest(Path(learning.__file__))!=desc["learner"]
            or desc["script"]!=digest(Path(__file__)) or not torch.cuda.is_available()):
        raise ValueError("experiment identity or GPU mismatch")
    with np.load(out/"rank.npz",allow_pickle=False) as z:
        params={k:z[k] for k in z.files}
    groups=json.loads(checked(v,"holdout-all/test.json",PINS["holdout-all/test.json"]))
    orig=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    images={r["sha"] for lst in groups.values() for r in lst}
    if images.intersection(orig) or len(images)!=sum(map(len,groups.values())):
        raise ValueError("holdout contamination")
    info=json.loads((full/"trained.json").read_bytes())
    weights=[v/"tsr_sign_global_v3.pt",full/"fit/weights/last.pt"]
    if (not info["validation_only"] or info["parent"]!=PARENT or digest(full/"pilot.json")!=info["pin"]
            or [digest(f) for f in weights]!=[PARENT,info["sha"]]):
        raise ValueError("unbound full detector")
    metric_rows=defaultdict(list)
    summary=dict(frozen=digest(out/"frozen.json"),detector=info["sha"],countries={},
                 validation_only=True,approved=[],test=desc["test"])
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    with training_lease(), (out/"predictions.jsonl").open("x") as log:
        torch.cuda.set_per_process_memory_fraction(.41)
        from ultralytics import YOLO
        models=[YOLO(str(f)) for f in weights]
        if any(m.names!=dict(enumerate(CLASSES)) for m in models):
            raise ValueError("class drift")
        enc,prior=processor(face,"cuda")
        minimum=torch.cuda.mem_get_info()[0]>>20
        def infer(m,bgr):
            nonlocal minimum
            minimum=min(minimum,torch.cuda.mem_get_info()[0]>>20)
            if minimum<2500:
                raise RuntimeError("GPU reserve")
            result,=m.predict(bgr,imgsz=960,batch=1,device=0,conf=.10,save=False,verbose=False)
            if not result.boxes.data.is_cuda:
                raise RuntimeError("unexpected CPU fallback")
            return result.boxes.data.cpu().tolist()
        for cc,items in groups.items():
            data=[]
            features=[]
            for sample in items:
                im=Image.open(io.BytesIO(checked(v/"holdout-all",sample["sha"]+".jpg",sample["sha"])))
                bgr=np.asarray(im.convert("RGB"))[:,:,::-1].copy()
                h,w=bgr.shape[:2]
                raw=candidates(infer(models[0],bgr),.10)
                tile=[]
                for x,y,u,t in views(w,h):
                    for l,a,r,b,s,k in infer(models[1],bgr[y:t,x:u].copy()):
                        tile.append([l+x,a+y,r+x,b+y,s,k])
                all_hits=fuse(raw,candidates(tile,.10))
                row=dict(sha=sample["sha"],group=sample["sha"],cc=cc,hits=all_hits,width=w,height=h)
                features.append(attach([(bgr,row)],enc,prior))
                data.append(row)
            automatic,review=learning.split_rows(data,np.concatenate(features),params)
            if len(automatic)!=len(items) or len(review)!=len(items):
                raise ValueError("incomplete prediction result")
            details=defaultdict(list)
            for sample,r,pending,accepted in zip(items,data,review,automatic):
                pred=dict(primary35=[hit for hit in r["hits"] if hit["primary"] and hit["score"]>=.35],
                          combined10=r["hits"],ranked=accepted)
                print(json.dumps(dict(**r,auto=accepted,review=pending),allow_nan=False),file=log)
                for name,hits in pred.items():
                    details[name].append((sample["objects"],hits))
            log.flush()
            if cc!="RO":
                for key,lst in details.items():
                    metric_rows[key].extend(lst)
            summary["countries"][cc]={k:score(a) for k,a in details.items()}
            print(cc,len(items),summary["countries"][cc]["ranked"]["iou50"],flush=True)
        summary["countries"]["INT8"]={k:score(a) for k,a in metric_rows.items()}
        summary.update(min_free_mib=minimum,peak_reserved_mib=torch.cuda.max_memory_reserved()>>20)
    (out/"ranked.json").write_text(json.dumps(summary,indent=2,allow_nan=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("v3","features","face","run","detector","out"):
        parser.add_argument(name,type=Path)
    parser.add_argument("--features-unit")
    parser.add_argument("--joint-unit")
    parser.add_argument("--resume-frozen",action="store_true")
    args=parser.parse_args()
    v=local_root(args.v3)
    if args.out.name in ("",".","..") or args.out.is_symlink():
        raise ValueError("new run or existing verified snapshot required")
    out=local_root(args.out.parent)/args.out.name
    out.mkdir(exist_ok=args.resume_frozen)
    local_root(out)
    os.environ.update(YOLO_CONFIG_DIR=str(out/"cache"),YOLO_OFFLINE="true",YOLO_AUTOINSTALL="false",
                      HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",MPLCONFIGDIR=str(out/"cache"))
    (out/"cache").mkdir(exist_ok=args.resume_frozen)
    if not args.resume_frozen:
        if args.features_unit:
            wait_for(args.features/"info.json",args.features_unit)
        build(v,local_root(args.features),out)
    if args.joint_unit:
        wait_for(args.run/"joint.json",args.joint_unit)
    replay(v,local_root(args.detector),local_root(args.face),out)
