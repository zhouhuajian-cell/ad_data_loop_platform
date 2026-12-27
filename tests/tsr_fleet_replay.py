"""CPU-only blind fleet replay. Sealed detector output never enters training."""
import argparse
import json
import os
from pathlib import Path
import time

from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked
from tsr_rc4_full import encode
from tsr_rc5_detector import config, check_model
from tsr_rc8_forward import CONTROL, samples, image, infer
from tsr_rc8_gt import new_dir
from tsr_mining import CLASSES
from tsr_fleet_sample import VERSION

SCRIPT=Path(__file__).resolve()
EPOCH6="b36b655ded065964366e43ba2c2c9f83583db9c10adad4bad453a213f2776127"
QUEUE="1240952fb308c38766941c079f3c3196558a1a4109be209a4d314da8775533da"
LEGACY=("production","v3","rc4")
CASES=(*LEGACY,"rc5_e6","rc5","rc8")


def teacher(q):
    from tsr_rc8_chain import parent_gate
    return q/"train/fit/weights/best.pt",parent_gate(q),1536


def registered(base,code):
    archive=base.parent
    q=archive/"v4-rc5-20261227"
    if digest(base/"chain01/queue.json")!=QUEUE:
        raise ValueError("unregistered evaluator")
    if code=="rc5":
        return teacher(q)
    if code=="rc8":
        job=base/"chain01"
        receipt=json.loads((job/"checkpoints.json").read_bytes())
        _,parent,_=teacher(q)
        info=json.loads((job/"fit/trained.json").read_bytes())
        if (not info["validation_only"] or info["approved"] or info["parent"]!=parent
                or receipt["rc5"]!=parent or receipt["rc8"]!=info["best"] or info["mode"]!="fit"
                or info["status"]["oom"] or info["status"]["batches"]!=98304
                or info["status"]["boxes_seen"]!=355247):
            raise ValueError("fine-tune provenance mismatch")
        return job/"fit/fit/weights/best.pt",info["best"],1536
    if code=="rc5_e6":
        return q/"train/fit/weights/epoch5.pt",EPOCH6,1536
    path={"production":Path("/opt/ad_mining/tsr_sign.pt"),
          "v3":archive/"v3-ro-20261226/tsr_sign_global_v3.pt",
          "rc4":archive/"v4-rc3-20261226/run-44/detector/fit/weights/last.pt"}[code]
    return (path,*CONTROL[code])


def frozen(root,pin):
    lock=json.loads(checked(root,"lock.json",pin))
    if (lock["version"]!=VERSION or lock["role"]!="test" or not lock["validation_only"] or lock["approved"]):
        raise ValueError("not the frozen test split")
    rows=list(map(json.loads,checked(root,"sample.jsonl",lock["manifest"]).splitlines()))
    if (len(rows)!=lock["frames"] or len({r["sha"] for r in rows})!=len(rows)
            or len({r["name"] for r in rows})!=len(rows)
            or any(r["role"]!="test" or "labels" in r or "prediction" in r for r in rows)):
        raise ValueError("changed, duplicate or unblinded input")
    return rows


def pipeline(base,cpu):
    from tsr_rc8_face import checked_heads
    from tsr_rc8_features import encoder
    from perception_engine import sign_front_evidence
    pin=json.loads((base/"chain01/status.json").read_bytes())["face_pin"]
    if pin!="8a04edc77a1ae6cce15d27e5704c5ff9aea903382ab6b49e1c19b9bb96518899":
        raise ValueError("unverified classification head")
    params=checked_heads(base/"face1",pin)
    if "surround" not in params or cpu!="cpu":
        raise RuntimeError("incomplete front and context verification")
    net=encoder(cpu)
    def evidence(im,hits):
        result,=sign_front_evidence([(im,hits)],net,params)
        return result["hits"]
    return pin,evidence


def inference(base,out,code,mode,n,indices,root,pin,preview):
    if os.environ.get("CUDA_VISIBLE_DEVICES")!="" or not os.statvfs("/mnt").f_flag&os.ST_RDONLY:
        raise RuntimeError("CPU, private caches and read-only inputs required")
    source=local_root(Path.cwd())
    if not 1<=n<=32 or not indices or any(k<0 or k>=n for k in indices) or len(set(indices))!=len(indices):
        raise ValueError("invalid shards")
    if preview:
        if preview>16 or code!="rc5_e6" or n!=1 or pin or root:
            raise ValueError("only calibration can be previewed")
        rows=[dict(sha=k,path=str(p)) for _,k,p in samples(base,["calibration"])][:preview]
        roots=(base,base.parent/"v3-ro-20261226")
    else:
        rows=frozen(root,pin)
        roots=(source/"photos",)
    path,expected,size=registered(base,code)
    if digest(path)!=expected:
        raise ValueError("detector weight drift")
    if code in LEGACY and mode!="baseline":
        raise ValueError("control systems have their own frozen operating point")
    config(out)
    import torch
    import cv2
    from ultralytics import YOLO
    from ultralytics.utils import torch_utils
    cv2.setNumThreads(1)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch_utils.NUM_THREADS=1
    if torch.cuda.is_available():
        raise RuntimeError("unexpected GPU")
    m=YOLO(str(path))
    if code not in LEGACY:
        check_model(m.model)
    if tuple(m.names.values())!=CLASSES:
        raise ValueError("wrong output labels")
    heads,compute=pipeline(base,"cpu") if mode=="tiles" else (None,None)
    signature=dict(version=VERSION,code=code,weight=expected,size=size,pool=pin,mode=mode,source=digest(SCRIPT),
                   heads=heads,
                   total=len(rows),indices=indices,shards=n,device="cpu",preview=preview,
                   approved=[],validation_only=True)
    record=out/"detections.jsonl"
    start=time.monotonic()
    count=0
    with record.open("xb") as f:
        for i,r in enumerate(rows):
            if i%n not in indices:
                continue
            im=image(Path(r["path"]),r["sha"],roots)
            marks=infer(m,im,size,"cpu",mode)
            result=dict(index=i,sha=r["sha"],**marks)
            if compute:
                result["verified"]=compute(im,result)
            f.write(encode(result))
            count+=1
            if preview or count%20==0 or count==1:
                f.flush()
                print(code,mode,count,round(time.monotonic()-start,2),flush=True)
    if digest(path)!=expected or count!=sum(len(rows[k::n]) for k in indices) or not count:
        raise RuntimeError("model changed or incomplete replay")
    result=dict(signature,sha=digest(record),count=count,seconds=time.monotonic()-start)
    (out/"ready.json").write_bytes(encode(result))
    print(count,digest(out/"ready.json"),round(result["seconds"],2),flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("base",type=Path)
    ap.add_argument("out",type=Path)
    ap.add_argument("code",choices=CASES)
    ap.add_argument("mode",choices=("baseline","tiles"))
    ap.add_argument("--n",type=int,default=1)
    ap.add_argument("--index",type=int,nargs="+",default=[0])
    ap.add_argument("--root",type=Path)
    ap.add_argument("--pin")
    ap.add_argument("--preview",type=int,default=0)
    a=ap.parse_args()
    inference(local_root(a.base),new_dir(a.out),a.code,a.mode,a.n,a.index,
              local_root(a.root) if a.root else None,a.pin,a.preview)
