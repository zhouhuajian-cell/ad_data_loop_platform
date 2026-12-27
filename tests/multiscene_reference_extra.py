"""Compute missing reference scores only after the verifier has been locked."""
import json
import os
import io
from pathlib import Path
import hashlib
import sys
from PIL import Image
import torch
from transformers import AutoModel, AutoProcessor

tools=Path(__file__).resolve().parents[1]/"tools"
if tools.is_dir():
    sys.path.insert(0,str(tools))
from tsr_rc3_local import local_root


def run():
    if torch.cuda.is_available() or os.getenv("CUDA_VISIBLE_DEVICES")!="":
        raise ValueError("CPU only")
    torch.set_num_threads(2)
    root=local_root(Path.cwd()/"replay")
    need=json.loads((root/"needed.json").read_bytes())
    old=json.loads(Path("frame_recall_truth.json").read_bytes())
    meta=json.loads(Path("/opt/ad_mining/index_store/mapillary/metadata.json").read_bytes())

    def fetch(idx,sha=None):
        path=Path(meta[idx]["path"])
        if not os.statvfs(path.parent).f_flag & os.ST_RDONLY:
            raise ValueError("expected immutable inputs")
        raw=path.read_bytes()
        if sha and hashlib.sha256(raw).hexdigest()!=sha:
            raise ValueError("input changed")
        return Image.open(io.BytesIO(raw)).convert("RGB")
    name="google/siglip-so400m-patch14-384"
    model=AutoModel.from_pretrained(name,local_files_only=True,low_cpu_mem_usage=True).eval()
    proc=AutoProcessor.from_pretrained(name,local_files_only=True)
    def features(ims):
        with torch.inference_mode():
            return torch.nn.functional.normalize(model.get_image_features(**proc(images=ims,return_tensors="pt")).float(),dim=1)
    refs=[]
    for j in (0,1,3,4):
        offset,*box=old["refs"][j]
        im=fetch(old["splits"]["list"]["ids"][offset])
        refs.append(im.crop([round(a*b) for a,b in zip(im.size*2,box)]))
    bank=features(refs)
    results={}
    for i in range(0,len(need),4):
        keys=list(need)[i:i+4]
        imgs=[fetch(need[k]["id"],need[k]["sha"]).crop(need[k]["box"]) for k in keys]
        results.update(zip(keys,(features(imgs)@bank.T).tolist()))
        print(len(results),len(need),flush=True)
    with (root/"visual-extra.json").open("x") as f:
        json.dump(results,f,allow_nan=False)


if __name__=="__main__":
    run()
