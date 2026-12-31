"""Learn a second, wider view of supports, lettering and advertising on training-only frames."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import re
import numpy as np

from tsr_country import digest
from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked
from tsr_rc4_full import encode
from tsr_rc8_gt import VERSION, new_dir
from tsr_rc8_data import blockers
from tsr_rc8_face import legacy_split, train_head, predict, operating
from tsr_rc8_features import encoder, BACKBONE
from tsr_v4_faces import crop

PAD=.80
SCRIPT=Path(__file__).resolve()


def training(base,v,w,data,pin):
    meta=json.loads(checked(data,"ready.json",pin))
    train,dev,skipped=legacy_split(base,w)
    for r in train+dev:
        path=w/r["file"]
        r["path"]=str(path)
    for line in checked(data,"review.jsonl",meta["reviews"]).splitlines():
        r=json.loads(line)
        day=re.search(r"/(2026[0-9]{4})",r["source"])[1]
        if r["split"]!="train" or r["reviewer"]!="assistant_visual" or r["country"]=="RO":
            raise ValueError("context provenance")
        train.append(dict(r,group=r["country"]+"/"+day,label=r["decision"],origin=r["board"]))
    if ({r["sha"] for r in train}&blockers(v,w,base) or
            {r["group"] for r in train}&{r["group"] for r in dev}):
        raise ValueError("context leakage")
    return train,dev,skipped


def run(base,v,w,data,pin,out):
    import torch
    import cv2
    if torch.cuda.is_available() or os.environ.get("CUDA_VISIBLE_DEVICES")!="":
        raise RuntimeError("CPU-only context training")
    cv2.setNumThreads(1)
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    train,dev,skipped=training(base,v,w,data,pin)
    rows=train+dev
    print("image crops",len(train),len(dev),skipped,flush=True)
    vectors=[]
    batch=[]
    legacy=np.load(w/"real-features.npy",allow_pickle=False)[:,:768]/.65
    probes=[]
    alignment=[]
    prev=None
    net=encoder("cpu")
    for n,r in enumerate(rows,1):
        p=Path(r["path"]).resolve(strict=True)
        root=next(a for a in (w,base,v/"raw") if a in p.parents)
        if r["sha"]!=prev:
            raw=checked(root,p,r["sha"])
            im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
            prev=r["sha"]
        batch.append(crop(im,r["box"],PAD))
        if "feature_row" in r and (r["feature_row"]%29==0 or r["feature_row"] in (0,1,5418)):
            probes.append((r["feature_row"],crop(im,r["box"])))
        if len(probes)>=8 or n==len(rows) and probes:
            z=net.encode([p[1] for p in probes])
            prior=legacy[[p[0] for p in probes]]
            similarity=np.sum(prior*z,axis=1)/(np.linalg.norm(prior,axis=1)*np.linalg.norm(z,axis=1))
            if not np.isfinite(similarity).all() or min(similarity)<.99:
                raise ValueError("DINO legacy alignment "+str(list(zip([p[0] for p in probes],similarity))))
            alignment.extend(map(float,similarity))
            probes.clear()
        if len(batch)==12 or n==len(rows):
            vectors.append(net.encode(batch))
            batch.clear()
        if n%500==0:
            print(n,len(rows),flush=True)
    x=np.concatenate(vectors)
    if x.shape!=(len(rows),768) or not np.isfinite(x).all() or len(alignment)<150:
        raise ValueError("incomplete embeddings")
    np.save(out/"context.npy",x)
    (out/"sources.jsonl").write_bytes(b"".join(encode(r) for r in rows))
    trials={}
    for name,landmarks in (("linear",0),("prototype",64)):
        params=train_head(x[:len(train)],train,landmarks)
        z=predict(x[len(train):],params)
        limits,metrics=operating(z,dev)
        np.savez(out/(name+".npz"),**params,**{k:np.array(v) for k,v in limits.items()})
        trials[name]=dict(scores=metrics,limits=limits,sha=digest(out/(name+".npz")))
        print(name,metrics["cut"],flush=True)
    def value(name):
        s=trials[name]["scores"]["cut"]
        return min(s["p"],s["r"]),s["p"]+s["r"]
    result=dict(version=VERSION,margin=PAD,code=digest(SCRIPT),head=digest(SCRIPT.with_name("tsr_rc8_face.py")),
                data=pin,backbone=BACKBONE,train=Counter(r["label"] for r in train),
                dev=Counter(r["label"] for r in dev),legacy_excluded=skipped,approved=[],validation_only=True,
                legacy_probes=len(alignment),legacy_min_cosine=min(alignment),
                sources=digest(out/"sources.jsonl"),features=digest(out/"context.npy"),
                trials=trials,choice=max(trials,key=value))
    (out/"ready.json").write_bytes(encode(result))
    print("frozen",digest(out/"ready.json"))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for k in ("v","w","data","out"):
        p.add_argument(k,type=Path)
    p.add_argument("data_pin")
    a=p.parse_args()
    run(local_root(Path.cwd()),local_root(a.v),local_root(a.w),local_root(a.data),a.data_pin,new_dir(a.out))
