"""Extract training-only proposal evidence as verified images reach the detector cache."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time
import numpy as np

from tsr_rc4_tiles import checked, PINS
from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_v4_faces import crop, Encoder, KINDS, evidence
from tsr_v4_train import DINO

# Prior fitted on train-side sign regions only.
FACE="ca14288b66a578076ef751d281554928f723cfb8bea5e68f06985bf1e6bd5cc8"


def processor(path,device):
    pin=json.loads((path/"freeze.json").read_bytes())
    if (pin["head"]!=FACE or digest(path/"face.npz")!=FACE
            or any(digest(DINO/f)!=v for f,v in pin["encoder"].items())):
        raise ValueError("face model identity changed")
    with np.load(path/"face.npz",allow_pickle=False) as params:
        if tuple(params["kinds"])!=KINDS:
            raise ValueError("unexpected head taxonomy")
        weights={k:params[k] for k in ("mean","coef")}
    return Encoder(DINO,device),weights


def attach(frame_groups,encoder,weights):
    panels=[]
    hits=[]
    for frame,row in frame_groups:
        for h in row["hits"]:
            panels.append(crop(frame,h["box"]))
            panels.append(crop(frame,h["box"],.48))
            hits.append(h)
    if not hits:
        return np.empty((0,1536),dtype="f")
    features=encoder.encode(panels).reshape(len(hits),1536)
    z=evidence(features[:,:768],weights)
    for h,gap in zip(hits,z[:,0]-z[:,1:].max(axis=1)):
        h["face_gap"]=float(gap)
    return features


def extract(v,data,model,sources,out,unit):
    import torch
    import cv2
    cv2.setNumThreads(1)
    torch.set_num_threads(3)
    encoder,weights=processor(model,"cpu")
    origins=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    selected=json.loads((sources/"training.json").read_bytes())
    if not selected or len(set(selected))!=len(selected) or any(origins[k]["split"]!="train" for k in selected):
        raise ValueError("unverified image collection")
    if not unit.replace("-","").isalnum():
        raise ValueError("invalid unit")
    feats=[]
    frame_groups=[]
    count=0
    source=sources/"training.jsonl"
    with source.open("rb") as stream, (out/"rows.jsonl").open("x") as log:
        while count<len(selected):
            start=stream.tell()
            line=stream.readline()
            if not line.endswith(b"\n"):
                stream.seek(start)
                if subprocess.check_output(["systemctl","show",unit,"-p","ActiveState","--value"],
                                           timeout=10,text=True).strip()!="active":
                    if (sources/"prepared.json").is_file() and source.stat().st_size>start:
                        continue
                    raise ValueError("upstream job ended before the expected frame")
                time.sleep(2)
                continue
            r=json.loads(line)
            key=r["sha"]
            if (key!=selected[count] or origins[key]["country"]!=r["cc"]):
                raise ValueError("training sequence mismatch")
            data_bytes=checked(data,"images/train/full_"+key+".jpg",key)
            image=cv2.imdecode(np.frombuffer(data_bytes,np.uint8),cv2.IMREAD_COLOR)
            count+=1
            frame_groups.append((image,r))
            if len(frame_groups)==5 or count==len(selected):
                features=attach(frame_groups,encoder,weights)
                feats.append(features)
                for _,row in frame_groups:
                    print(json.dumps(row,allow_nan=False),file=log)
                frame_groups.clear()
                log.flush()
                if count%100==0:
                    print(count,sum(len(f) for f in feats),flush=True)
    for _ in range(30):
        if (sources/"prepared.json").exists():
            break
        time.sleep(1)
    meta=json.loads((sources/"prepared.json").read_bytes())
    if meta["sha256"]!=digest(source) or meta["selection"]!=digest(sources/"training.json"):
        raise ValueError("proposal data changed")
    matrix=np.concatenate(feats)
    if len(matrix)!=meta["proposals"] or not np.isfinite(matrix).all():
        raise ValueError("incomplete local features")
    np.save(out/"roi.npy",matrix)
    (out/"info.json").write_text(json.dumps(dict(source=meta,face=FACE,rows=digest(out/"rows.jsonl"),
        matrix=digest(out/"roi.npy"),code=digest(Path(__file__))),indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for k in ("v3","dataset","face","proposals","output"):
        parser.add_argument(k,type=Path)
    parser.add_argument("--unit",required=True)
    args=parser.parse_args()
    if args.output.name in ("",".",".."):
        raise ValueError("expected fresh output")
    root=local_root(args.output.parent)/args.output.name
    root.mkdir()
    os.environ.update(CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1")
    extract(local_root(args.v3),local_root(args.dataset),local_root(args.face),
            local_root(args.proposals),local_root(root),args.unit)
