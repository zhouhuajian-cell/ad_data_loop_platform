"""Extract cached SigLIP and local patch evidence without using the GPU or a training process."""
import argparse
from pathlib import Path
import os
import sys
import io
import json
import numpy as np
from PIL import Image
import hashlib

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
from tsr_rc3_local import local_root
from perception_features import describe

PIN={"frame_recall_truth.json":"7f01096fa531199093b6abd55890de9c039646461641142688f71ac744712096",
     "frame_retrieval_review.json":"57b185f0cc3fb4843e1a6e04c656dc765c4ded83d3c80c835e40bca130a59ec2"}


def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as fp:
        for part in iter(lambda:fp.read(1048576),b""):
            h.update(part)
    return h.hexdigest()


def collect(src,db,backbone,out):
    import faiss
    import torch
    from transformers import AutoImageProcessor,AutoModel
    torch.set_num_threads(1)
    faiss.omp_set_num_threads(1)
    if os.getenv("CUDA_VISIBLE_DEVICES")!="" or torch.cuda.is_available():
        raise RuntimeError("CPU only")
    if any(digest(src/file)!=value for file,value in PIN.items()):
        raise ValueError("label snapshot changed")
    old,new=[json.loads((src/n).read_bytes())["splits"] for n in PIN]
    meta=json.loads((db/"metadata.json").read_bytes())
    index=faiss.read_index(str(db/"index.faiss"))
    if index.ntotal!=105830 or len(meta)!=index.ntotal or index.d!=1152:
        raise ValueError("unknown index")
    proc=AutoImageProcessor.from_pretrained(backbone,local_files_only=True)
    net=AutoModel.from_pretrained(backbone,local_files_only=True).eval()
    used=set()
    for group,parts in (("fit",("list","fresh")),("dev",("hold",)),("test",("query","boundary"))):
        rows=[(part,i,k) for part in parts for i,k in enumerate((new if group=="test" else old)[part]["ids"])]
        outdir=out/group
        outdir.mkdir(exist_ok=True)
        manifest=[]
        for start in range(0,len(rows),6):
            ims=[]
            for part,i,k in rows[start:start+6]:
                entry=meta[k]
                path=Path(entry["path"])
                if entry["id"]!=k or not os.statvfs(path.parent).f_flag&os.ST_RDONLY:
                    raise ValueError("unverified source or writable mount")
                raw=path.read_bytes()
                key=hashlib.sha256(raw).hexdigest()
                if key in used:
                    raise ValueError("cross-split duplicate content")
                used.add(key)
                im=Image.open(io.BytesIO(raw)).convert("RGB")
                ims.append(im)
                manifest.append(dict(id=k,offset=i,part=part,sha=key,size=im.size))
            token=describe(proc,net,"cpu",ims)
            vectors=index.reconstruct_batch(np.array([k for _,_,k in rows[start:start+6]],np.int64))
            if token.shape!=(len(ims),257,384) or not np.isfinite(token).all() or not np.isfinite(vectors).all():
                raise ValueError("invalid image descriptor")
            for row,d,x in zip(manifest[-len(ims):],token,vectors):
                file=outdir/(row["sha"]+".npz")
                with file.open("xb") as f:
                    np.savez(f,local=d.astype(np.float16),global_vector=x)
                row["feature"]=digest(file)
            if start%60==0:
                print(group,start,len(rows),flush=True)
        (outdir/"manifest.json").write_text(json.dumps(dict(rows=manifest,pins=PIN,
            dino=digest(backbone/"model.safetensors"),index=digest(db/"index.faiss")),indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("source","index","dino","output"):
        parser.add_argument(key,type=Path)
    a=parser.parse_args()
    if a.output.name in ("",".",".."):
        raise ValueError("fresh output required")
    root=local_root(a.output.parent)/a.output.name
    root.mkdir()
    collect(a.source,a.index,a.dino,local_root(root))
