"""Exact vocabulary binding for isolated distilled detectors and parity-tested TensorRT engines."""
import hashlib
import json
import os
from pathlib import Path
from functools import lru_cache
import re

VERSION="fusion-fast-1"


def pin():
    value=os.getenv("PERCEPTION_FUSION_FAST_SHA256","")
    if value and not re.fullmatch(r"[a-f0-9]{64}",value):
        raise ValueError("malformed fast path identity")
    return value


def digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for part in iter(lambda:f.read(1<<20),b""):
            h.update(part)
    return h.hexdigest()


def resolve(key,prompts):
    """Only the Hub resolves local files. Request payloads cannot supply model paths."""
    if not key or key!=pin():
        raise ValueError("unregistered fusion bundle")
    manifest=Path(os.environ["PERCEPTION_FUSION_FAST_MANIFEST"]).resolve(strict=True)
    raw=manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=key:
        raise ValueError("fusion manifest changed")
    data=json.loads(raw)
    if data["version"]!=VERSION or data["mode"]!="shadow":
        raise ValueError("invalid fusion manifest")
    matches=[row for row in data["routes"] if row["prompts"]==prompts]
    if not matches:
        # Novel prompts always need an open vocabulary model.
        return None
    if len(matches)!=1:
        raise ValueError("ambiguous vocabulary")
    spec=matches[0]
    if (not prompts or len(set(prompts))!=len(prompts) or spec["input"]!=[1,3,640,640]
            or spec["backend"] not in ("distilled","tensorrt") or spec.get("scope")!="generic"
            or not all(re.fullmatch("[a-f0-9]{64}",spec[k]) for k in ("teacher","student","training_split"))):
        raise ValueError("incompatible fusion route")
    trt=spec["backend"]=="tensorrt"
    file=(manifest.parent/spec["file"]).resolve(strict=True)
    file.relative_to(manifest.parent)
    if file.suffix!=(".engine" if trt else ".pt"):
        raise ValueError("weight type mismatch")
    if trt:
        parity=spec["parity"]
        if (parity["engine"]!=spec["sha256"] or parity["student"]!=spec["student"]
                or parity["frames"]<=0 or parity["different"]!=0):
            raise ValueError("unverified engine")
    elif spec["student"]!=spec["sha256"]:
        raise ValueError("student mismatch")
    # Re-hash only on a stat change. The process does not accept a drifted snapshot.
    stat=file.stat()
    if _checked(str(file),stat.st_dev,stat.st_ino,stat.st_size,stat.st_ctime_ns,stat.st_mtime_ns)!=spec["sha256"]:
        raise ValueError("fusion model changed")
    return file,spec


@lru_cache(maxsize=16)
def _checked(name,*stat):
    return digest(Path(name))


def detect(engine,key,route,arrays,loader):
    import torch
    file,spec=route
    trt=spec["backend"]=="tensorrt"
    if len(arrays)!=1 or engine.device!=0:
        raise ValueError("GPU single-frame route required")
    if trt:
        import tensorrt
        if spec["trt"]!=tensorrt.__version__ or spec["device"]!=torch.cuda.get_device_name(0):
            raise ValueError("TensorRT build mismatch")
    if torch.cuda.mem_get_info()[0]<3072*(1<<20):
        raise RuntimeError("insufficient GPU reserve")
    model=engine.load((VERSION,key,spec["sha256"]),lambda:loader(str(file),task="detect"))
    row,=model.predict(arrays,device=0,imgsz=640,rect=False,conf=.25,batch=1,verbose=False,save=False)
    if [row.names[i] for i in range(len(row.names))]!=spec["prompts"] or not row.boxes.data.is_cuda:
        raise ValueError("invalid fusion detector result")
    return dict(names=spec["prompts"],backend=spec["backend"]),[row.boxes.data.float().cpu().numpy()]
