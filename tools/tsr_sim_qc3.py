"""Offline, ordered QC3 localization and pixel checks for one replacement per frame.

"accepted" means the image-change and localization gates passed. It does not
assert the sign semantics or grant training or delivery approval.
"""
import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from functools import lru_cache
import hashlib
import json
import math
import os
from pathlib import Path
import subprocess
import tempfile

import tsr_qc3_cpu as qc

CONF = .75
IOU = .50


@lru_cache(maxsize=64)
def _disk(directory):
    if os.name == "nt":
        import ctypes
        ok = ctypes.windll.kernel32.GetDriveTypeW(directory.anchor) == 3
    else:
        fs = subprocess.check_output(["findmnt", "-T", str(directory), "-no", "FSTYPE"], text=True)
        ok = fs.strip() in ("ext4", "xfs", "btrfs")
    if not ok:
        raise ValueError("verified local disk required")


def _local(path):
    path = Path(path).absolute()
    if path.resolve() != path or path.is_symlink() or not path.parent.is_dir():
        raise ValueError("invalid local path")
    _disk(path.parent)
    return path


@contextmanager
def _runtime(folder):
    """Keep Ultralytics, CUDA and OpenCV caches and temporary files local."""
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        original = Path.cwd()
        env = qc._environment(tmp)
        for key in ("PATH","CUDA_VISIBLE_DEVICES","HIP_VISIBLE_DEVICES"):
            env.pop(key)
        old = {key:os.environ.get(key) for key in env}
        tempdir = tempfile.tempdir
        try:
            os.chdir(tmp)
            tempfile.tempdir = tmp
            os.environ.update(env)
            yield
        finally:
            os.chdir(original)
            tempfile.tempdir = tempdir
            for key, val in old.items():
                if val is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = val


def load_model(device):
    import cv2
    import torch
    from ultralytics import YOLO
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    if device == "auto":
        device = "0" if torch.cuda.is_available() else "cpu"
    if device != "cpu" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable; use --device cpu")
    local = Path.cwd() / "verified-qc3.pt"
    local.write_bytes(qc._verified(qc.WEIGHT, qc.SHA))
    model = YOLO(str(local))
    if model.task != "detect" or model.names != dict(enumerate(qc.NAMES)):
        raise ValueError("QC3 taxonomy mismatch")
    return model, device


def _decode(path, sha):
    import cv2
    import numpy as np
    if not path.is_absolute() or not path.is_file():
        raise ValueError("missing absolute image path")
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("image digest mismatch")
    img = cv2.imdecode(np.frombuffer(raw,np.uint8), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
    if img is None:
        raise ValueError("image decode failed")
    return img


def _box(box, image):
    if not isinstance(box,(tuple,list)) or len(box)!=4 or any(type(x) not in (int,float) for x in box):
        raise ValueError("invalid xyxy")
    x,y,r,b = qc._box(box)
    if not (0 <= x < r <= image.shape[1] and 0 <= y < b <= image.shape[0]):
        raise ValueError("box outside image")
    return [x,y,r,b]


def iou(a,b):
    w = max(0,min(a[2],b[2])-max(a[0],b[0]))
    h = max(0,min(a[3],b[3])-max(a[1],b[1]))
    union = (a[2]-a[0])*(a[3]-a[1]) + (b[2]-b[0])*(b[3]-b[1]) - w*h
    return w*h/union if union>0 else 0.


def pixels(original, image, src_box, box):
    """Use the existing pixel-only gate plus no-op, drift and background checks."""
    import cv2
    from auto_qc import qc_check
    if original.shape != image.shape:
        return False, {"reason":"size_changed"}
    x,y,r,b = map(round,box)
    if min(r-x,b-y)<18:
        return False, {"reason":"too_small"}
    if iou(src_box,box)<.25:
        return False, {"reason":"misplaced"}
    ok, detail = qc_check(original,image,box,edge_jump_max=38.,bright_diff_max=38.)
    detail = dict(detail)
    detail.pop("passed",None)
    # Allow JPEG variation around the source and rendered bounds, but require
    # non-trivial change in the sign itself and a stable background elsewhere.
    diff = cv2.absdiff(original,image)
    inside = diff[y:b,x:r]
    changed = float((inside.max(axis=2)>20).mean())
    left = max(0,math.floor(min(x,src_box[0]))-16)
    top = max(0,math.floor(min(y,src_box[1]))-16)
    right = min(image.shape[1],math.ceil(max(r,src_box[2]))+16)
    bottom = min(image.shape[0],math.ceil(max(b,src_box[3]))+16)
    remaining = image.shape[0]*image.shape[1] - (bottom-top)*(right-left)
    if not remaining:
        return False, {"reason":"no_background"}
    diff[top:bottom,left:right] = 0
    outside = float(diff.sum()/(remaining*3))
    detail.update(changed_fraction=round(changed,6),background_mae=round(outside,4))
    if changed<.01:
        detail["reason"]="no_local_change"
        ok=False
    elif outside>6.0:
        detail["reason"]="background_changed"
        ok=False
    return bool(ok), detail


def _predict(group, model, device):
    """Run full images only. Split failing batches without dropping other rows."""
    try:
        results = model.predict([v[1] for v in group], imgsz=1280, batch=len(group),
                                iou=.7, conf=CONF-1e-6, device=device,
                                save=False, show=False, verbose=False)
        if len(results)!=len(group):
            raise RuntimeError("QC3 batch length mismatch")
    except Exception as exc:
        if len(group)==1:
            group[0][0].update(error=type(exc).__name__,reason="model_error")
            return
        results=None
    if results is None:
        mid=len(group)//2
        _predict(group[:mid],model,device)
        _predict(group[mid:],model,device)
        return
    for (record, image),result in zip(group,results):
        try:
            if tuple(result.orig_shape) != image.shape[:2]:
                raise ValueError("QC3 image alignment")
            candidates=[]
            for *coords,score,cid in result.boxes.data.cpu().tolist():
                coords=_box(coords,image)
                if not 0 <= score <= 1 or cid not in range(len(qc.NAMES)):
                    raise ValueError("invalid QC3 output")
                if score>=CONF:
                    candidates.append((iou(record["box"],coords),score,int(cid)))
            overlap,conf,cls=max(candidates, default=(0.,0.,None))
            matched=overlap>=IOU
            ok=matched and record["pixel_ok"]
            record.update(matched=matched,iou=overlap,conf=conf,qc3_class_id=cls,accepted=ok,
                          reason=("ok" if ok else "pixel_failed" if not record["pixel_ok"] else "no_match"))
        except (ValueError,TypeError,AttributeError,RuntimeError) as exc:
            record.update(reason="model_error",error=type(exc).__name__)


def audit(lines, model, device="cpu", batch=6):
    """Emit exactly one result per input line, including malformed or unreadable lines."""
    import cv2
    if not 1 <= batch <= 32:
        raise ValueError("batch must be between 1 and 32")
    records=[]
    groups=defaultdict(list)
    def flush():
        for group in groups.values():
            _predict(group,model,device)
        groups.clear()
        yield from records
        records.clear()
    for i,line in enumerate(lines,1):
        result=dict(line=i,path=None,matched=False,iou=0.,conf=0.,pixel_ok=False,accepted=False,
                    qc3_sha=qc.SHA,device=device,reason="invalid_input")
        records.append(result)
        try:
            row=json.loads(line)
            if not isinstance(row,dict):
                raise ValueError("expected JSON object")
            for field in ("path","code","country","sha","output_sha"):
                if not isinstance(row[field],str) or not row[field].strip():
                    raise ValueError("missing "+field)
                result[field]=row[field]
            path=Path(row["path"])
            if not path.is_absolute():
                raise ValueError("expected absolute simulation path")
            original=_decode(Path(row["original"]),row["sha"])
            image=_decode(_local(path),row["output_sha"])
            box=_box(row["box"],image)
            src=_box(row["src_box"],original)
            ok,detail=pixels(original,image,src,box)
            result.update(box=box,src_box=src,pixel_ok=ok,pixel=detail)
            groups[image.shape].append((result,image))
        except (KeyError,ValueError,TypeError,OverflowError,OSError,cv2.error,subprocess.CalledProcessError) as exc:
            result["error"]=str(exc)[:140]
        if len(records)==batch:
            yield from flush()
    yield from flush()


def run(src,dest,device="auto",batch=6):
    src,dest=_local(src),_local(dest)
    if os.path.lexists(dest):
        raise FileExistsError(dest)
    counts=Counter()
    with _runtime(dest.parent):
        model,device=load_model(device)
        temp=Path.cwd()/"checked.jsonl"
        with src.open("rb") as lines,temp.open("w",encoding="utf8") as out:
            for item in audit(lines,model,device,batch):
                out.write(json.dumps(item,allow_nan=False)+"\n")
                counts["rows"]+=1
                counts[item["reason"]]+=1
                for key in ("matched","pixel_ok","accepted"):
                    counts[key]+=int(item[key])
        os.link(temp,dest)
    return dict(counts)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--device",default="auto",choices=("auto","cpu","0"))
    p.add_argument("--batch",type=int,default=6)
    args=p.parse_args()
    summary=run(args.input,args.output,args.device,args.batch)
    print(json.dumps(summary))
    if summary.get("model_error") or summary.get("invalid_input"):
        raise SystemExit(2)
