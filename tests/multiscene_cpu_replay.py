"""Local-only CPU diagnostics. Input snapshots are opened read-only, no Hub calls."""
from pathlib import Path
import os
import sys
import json
import hashlib
import argparse
import time
import io

TOOLS=Path(__file__).resolve().parents[1]/"tools"
if TOOLS.is_dir():
    sys.path.insert(0,str(TOOLS))
VOCAB={"traffic cone":"traffic cone","bollard":"traffic bollard",
       "water filled road barrier":"plastic water filled traffic barrier",
       "construction barricade":"construction barricade"}


def load(name):
    return json.loads(Path(name).read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    import numpy as np
    import torch
    import subprocess
    from PIL import Image
    from tsr_rc3_local import local_root
    parser=argparse.ArgumentParser()
    parser.add_argument("op",choices=["primary","fast","ground","visual"])
    parser.add_argument("--limit",type=int,default=232)
    parser.add_argument("--dev",action="store_true")
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    local_root(Path.cwd())
    if Path(args.output).name!=args.output or os.environ.get("CUDA_VISIBLE_DEVICES")!="":
        raise ValueError("CPU replay requires private local storage")
    torch.set_num_threads(3 if args.op=="visual" else 1)
    torch.set_num_interop_threads(1)
    import cv2
    cv2.setNumThreads(1)
    meta=load("/opt/ad_mining/index_store/mapillary/metadata.json")
    if len(meta)!=105830:
        raise ValueError("expected frozen index")
    old=load("frame_recall_truth.json")
    test=load("frame_retrieval_review.json")["splits"]
    def opened(idx):
        row=meta[idx]
        p=Path(row["path"])
        if row["id"]!=idx or not os.statvfs(p.parent).f_flag & os.ST_RDONLY:
            raise ValueError("unverified input or mount")
        raw=p.read_bytes()
        return sha(raw),Image.open(io.BytesIO(raw)).convert("RGB")
    ref=[old["splits"]["list"]["ids"][old["refs"][i][0]] for i in (0,1,3,4)]
    held={idx for part in old["splits"].values() for idx in part["ids"]}
    cases=[(part,k,idx) for part in ("query","boundary") for k,idx in enumerate(test[part]["ids"])]
    if args.dev:
        if args.op=="visual":
            raise ValueError("reference selection is independent of calibration")
        held={idx for part in ("list","fresh") for idx in old["splits"][part]["ids"]}
        cases=[("hold",i,k) for i,k in enumerate(old["splits"]["hold"]["ids"])]
    if args.op in ("primary","fast"):
        from ultralytics import YOLO
        net=YOLO("/opt/ad_mining/yolov8s-worldv2.pt" if args.op=="fast" else "/opt/ad_mining/yolov8l-worldv2.pt")
        cwd=Path.cwd()
        try:
            os.chdir("/opt/ad_mining")
            net.set_classes(list(VOCAB.values()))
        finally:
            os.chdir(cwd)
        def predict(im,idx):
            r,=net.predict(np.asarray(im)[:,:,::-1].copy(),imgsz=640 if args.op=="fast" else 1280,conf=.25,device="cpu",verbose=False,save=False)
            return [dict(label=list(VOCAB)[int(k)],score=s,box=[round(v) for v in (x,y,r,b)])
                    for x,y,r,b,s,k in r.boxes.data.tolist()]
    elif args.op=="ground":
        from perception_visual import VisualEngine
        net=VisualEngine(VOCAB,"cpu")
        def predict(im,idx):
            return net.detect(im,.25)
    else:
        from transformers import AutoProcessor,AutoModel
        encoder="google/siglip-so400m-patch14-384"
        model=AutoModel.from_pretrained(encoder,local_files_only=True,low_cpu_mem_usage=True).eval()
        proc=AutoProcessor.from_pretrained(encoder,local_files_only=True)
        def vectors(images):
            with torch.inference_mode():
                tokens=model.get_image_features(**proc(images=images,return_tensors="pt"))
                return torch.nn.functional.normalize(tokens.float(),dim=1)
        queries=[]
        for idx,j in zip(ref,(0,1,3,4)):
            im=opened(idx)[1]
            queries.append(im.crop([round(a*b) for a,b in zip(im.size*2,old["refs"][j][1:])]))
        bank=vectors(queries)
        def upstream(k,idx):
            while True:
                with open(k+".jsonl") as stream:
                    for line in stream:
                        if line.endswith("\n"):
                            row=json.loads(line)
                            if row["id"]==idx:
                                return row
                if subprocess.check_output(["systemctl","show","mf-"+k,"-p","ActiveState","--value"],text=True).strip()!="active":
                    raise ValueError("missing upstream prediction")
                time.sleep(5)
        def predict(im,idx):
            providers=[upstream(k,idx) for k in ("primary","fast","ground")]
            if len({p["sha"] for p in providers})!=1:
                raise ValueError("mismatched cached images")
            # Skip only proposals below the lowest possible acceptance floor.
            boxes={tuple(h["box"]) for p,t in zip(providers,(.35,.80,.40)) for h in p["hits"]
                   if h["score"]>=t}
            if not boxes:
                return []
            boxes=sorted(boxes)
            result=[]
            for j in range(0,len(boxes),6):
                crop=boxes[j:j+6]
                features=vectors([im.crop(b) for b in crop])
                result.extend(dict(box=b,scores=s) for b,s in zip(crop,(features@bank.T).tolist()))
            return result
    seen={opened(i)[0] for i in ref}
    done={}
    if args.op=="visual" and Path(args.output).exists():
        with open(args.output) as saved:
            for line in saved:
                if not line.endswith("\n"):
                    raise ValueError("incomplete output row")
                entry=json.loads(line)
                done[entry["id"]]=entry["sha"]
    with open(args.output,"a" if done else "x") as f:
        for part,k,idx in cases[:args.limit]:
            code,im=opened(idx)
            if idx in held or code in seen:
                print("excluded",idx,flush=True)
                continue
            seen.add(code)
            if idx in done:
                if done[idx]!=code:
                    raise ValueError("source drift")
                continue
            hits=predict(im,idx)
            row=dict(id=idx,part=part,offset=k,sha=code,size=im.size,hits=hits)
            print(json.dumps(row,allow_nan=False),file=f,flush=True)
            if k%20==0:
                print(args.op,part,k,time.time(),flush=True)


if __name__=="__main__":
    main()
