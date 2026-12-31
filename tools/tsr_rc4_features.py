"""One resumable, local embedding pass over the pinned human XML archive."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import argparse
import io
import json
import os
from pathlib import Path
import shutil
import sys
import time
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image
from tsr_country import canonical, checked as verified_file, digest, taxonomy
from tsr_geometry import bounds
from tsr_rc3_local import local_root
from tsr_rc4_tiles import PINS, checked, inventory, sha
from tsr_training_guard import training_lease
from tsr_v3_mine import free


def atomic(path,obj):
    import tempfile
    with tempfile.NamedTemporaryFile(dir=path.parent,mode="w",delete=False) as f:
        json.dump(obj,f,sort_keys=True,indent=2,allow_nan=False)
    Path(f.name).replace(path)


def read_frame(v,keys,mapper,classes,record):
    key,entry=record
    path=Path(entry["path"])
    xml_path=path.with_suffix(".xml")
    root=ET.fromstring(checked(v/"raw",xml_path,keys[xml_path.as_posix()]))
    out=[]
    missed=Counter()
    with Image.open(io.BytesIO(checked(v/"raw",path,key))) as im:
        image=im.convert("RGB")
        for item in root.findall(".//TrafficSign/Object"):
            if item.get("labelType","").upper()!="POS" or item.get("isVirtualScene","false").lower()!="false":
                missed["not_real_pos"]+=1
                continue
            try:
                code=canonical(mapper(item.attrib))
                x,y,r,b=bounds(item.attrib)
                if not (code in classes and 0<=x<r<=im.width and 0<=y<b<=im.height):
                    raise ValueError("unverified object")
            except (KeyError,ValueError):
                missed["invalid_sign"]+=1
                continue
            if min(r-x,b-y)<8:
                # Still used by the high resolution detector. Avoid ambiguous class supervision.
                missed["tiny_for_fine_head"]+=1
                continue
            pad=max(r-x,b-y)*.14
            crop=image.crop((max(0,int(x-pad)),max(0,int(y-pad)),min(im.width,int(r+pad)),min(im.height,int(b+pad))))
            out.append((crop,entry["country"],code,entry["split"],key,sha(str(path.parent).encode()),(x,y,r,b)))
    return out,missed


def encode(v,manifest,root,limit):
    import torch
    from torch.nn.functional import normalize
    import train_per_country_heads as mapper
    from transformers import AutoImageProcessor, AutoModel
    if not torch.cuda.is_available():
        raise RuntimeError("GPU required")
    inventory(v)
    # The reference describes training inputs only. No inference or deployment policy is loaded.
    pin=manifest.parent.name
    if digest(manifest)!=pin:
        raise ValueError("source snapshot changed")
    bundle=json.loads(manifest.read_bytes())
    classes=taxonomy(verified_file(manifest.parent,bundle["taxonomy"]))
    backbones=bundle["backbones"]
    if len(backbones)!=2 or not bundle["backbone_hashes"]:
        raise ValueError("unverified backbones")
    for file,value in bundle["backbone_hashes"].items():
        if digest(file)!=value:
            raise ValueError("input weight changed")
    keys={name:pin for name,pin,_ in map(json.loads,checked(v,"copies.jsonl",PINS["copies.jsonl"]).splitlines())}
    inputs=sorted(json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"].items())
    if limit:
        inputs=inputs[:limit]
    contract=dict(version="tsr-gt-rc4-1",backbones=backbones,release=pin,pins=PINS,
                  mapper=digest(Path(mapper.__file__)),script=digest(Path(__file__)),frames=len(inputs),
                  limited=bool(limit),weights=[{k:digest(Path(b)/k) for k in
                  ("model.safetensors","config.json","preprocessor_config.json")} for b in backbones])
    for base,files in zip(backbones,contract["weights"]):
        if any(bundle["backbone_hashes"].get(str(Path(base)/k))!=value for k,value in files.items()):
            raise ValueError("missing backbone hash")
    state=root/"state.json"
    if state.exists():
        status=json.loads(state.read_bytes())
        if any(status.get(k)!=value for k,value in contract.items()):
            raise ValueError("feature extraction contract changed")
    else:
        status=dict(contract,files={},rows=0,skipped={},complete=False,min_free_mib=free())
        atomic(state,status)
    if (root/"cache.json").exists():
        raise FileExistsError("completed cache")
    torch.cuda.set_per_process_memory_fraction(.46)
    torch.set_num_threads(3)
    sig_proc,dino_proc=[AutoImageProcessor.from_pretrained(b,local_files_only=True) for b in backbones]
    sig,dino=[AutoModel.from_pretrained(b,local_files_only=True,torch_dtype=torch.float16).cuda().eval()
              for b in backbones]
    def transform(images):
        with torch.inference_mode():
            a,b=[p(images=images,return_tensors="pt").pixel_values.to("cuda",dtype=torch.float16)
                 for p in (sig_proc,dino_proc)]
            semantic=normalize(sig.get_image_features(pixel_values=a).float(),dim=-1)
            tokens=dino(pixel_values=b).last_hidden_state
            detail=normalize(torch.cat([tokens[:,0],tokens[:,1:].mean(1)],dim=1).float(),dim=-1)
            encoded=normalize(torch.cat([semantic*.75,detail*.66],dim=1),dim=-1)
            if encoded.shape!=(len(images),1920) or not torch.isfinite(encoded).all():
                raise ValueError("nonfinite or invalid feature")
            return encoded.half().cpu().numpy()
    def decode(r):
        return read_frame(v,keys,mapper.map_xml_object_to_class,classes,r)
    with ThreadPoolExecutor(5) as pool:
        for offset in range(0,len(inputs),512):
            name=f"batch-{offset//512:05d}.npz"
            file=root/name
            if name in status["files"]:
                if digest(file)!=status["files"][name]:
                    raise ValueError("cached batch drift")
                continue
            if shutil.disk_usage(root).free<4*(1<<30):
                raise RuntimeError("low storage")
            skipped=Counter(status["skipped"])
            features=[]
            rows=[]
            batch=[]
            def flush():
                status["min_free_mib"]=min(status["min_free_mib"],torch.cuda.mem_get_info()[0]>>20)
                if status["min_free_mib"]<2600:
                    raise RuntimeError("GPU reserve below 2600 MiB")
                features.append(transform(batch))
                batch.clear()
            for crops,misses in pool.map(decode,inputs[offset:offset+512]):
                skipped.update(misses)
                for item in crops:
                    batch.append(item[0])
                    rows.append(item[1:])
                    if len(batch)==12:
                        flush()
            if batch:
                flush()
            if not rows:
                raise ValueError("no usable annotations for batch")
            fields={k:np.asarray(col) for k,col in zip(("cc","code","split","sha","group","box"),zip(*rows))}
            # Only finished groups are referenced by the atomic manifest.
            import tempfile
            with tempfile.NamedTemporaryFile(dir=root,delete=False) as tmp:
                np.savez(tmp,X=np.concatenate(features),**fields)
            Path(tmp.name).replace(file)
            status["files"][name]=digest(file)
            status.update(skipped=skipped,rows=status["rows"]+len(rows),updated=time.time(),
                          done=min(offset+512,len(inputs)),peak_reserved_mib=torch.cuda.max_memory_reserved()>>20)
            atomic(state,status)
            print(name,status["done"],status["rows"],status["min_free_mib"],flush=True)
    status["complete"]=not limit
    atomic(root/"cache.json",status)


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    for key in ("v3","manifest","out"):
        cli.add_argument(key,type=Path)
    cli.add_argument("--limit",type=int,default=0)
    args=cli.parse_args()
    parent=local_root(args.out.parent)
    if args.limit<0 or args.out.name in ("",".",".."):
        raise ValueError("invalid feature run")
    root=parent/args.out.name
    root.mkdir(exist_ok=True)
    if root.is_symlink():
        raise ValueError("local directory required")
    local_root(root)
    os.environ.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_HUB_DISABLE_TELEMETRY="1")
    with training_lease():
        encode(local_root(args.v3),args.manifest.resolve(strict=True),root,args.limit)
