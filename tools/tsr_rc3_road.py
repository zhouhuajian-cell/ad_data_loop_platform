"""Read-only, date-isolated discovery pass on BR and TH front-camera VINs."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import json
import hashlib
import os
import re
import struct
import sys
import av
import cv2

# Picked ahead of model inference. Keep full acquisition directories together.
TEST={"20261021","20261022","20261023","20261024","20261026"}
DEV={"20261014","20261015","20261016"}


def inventory(root,country="BR"):
    valid=r"202610[0-9]{2}" if country=="BR" else r"2026(?:07|08|09)[0-9]{2}"
    def fail(error):
        raise error
    clips={}
    for day in sorted(root.iterdir()):
        if not day.is_dir() or not re.fullmatch(valid,day.name):
            continue
        for base,dirs,files in os.walk(day,onerror=fail):
            dirs[:]=sorted(n for n in dirs if not re.search(r"8m|无用数据|废弃|recycle",n,re.I))
            for name in sorted(files):
                path=Path(base)/name
                if path.suffix.lower()!=".vin" or "2m" not in str(path).lower() or "8m" in str(path).lower():
                    continue
                key=path.name.lower()
                clips.setdefault(key,dict(day=day.name,path=str(path)))
    # Exclude boundary recordings which cross splits at midnight.
    for record in clips.values():
        day=record["day"]
        match=re.search(r"_(2026[01][0-9][0-3][0-9])_(\d{6})_",record["path"])
        def split(d):
            if country=="TH":
                return "holdout" if d>="20260825" else "dev" if d>="20260819" else "train"
            return "holdout" if d in TEST else "dev" if d in DEV else "train"
        record["split"]=split(day)
        if match and split(match[1])!=split(day):
            record["split"]="boundary"
    if country=="TH":
        # Deterministic per-date sample, no duplication of equivalent AVI or 8M feeds.
        from collections import defaultdict
        groups=defaultdict(list)
        for c in clips.values():
            groups[c["day"]].append(c)
        for group in groups.values():
            for item in sorted(group,key=lambda r:hashlib.sha256(r["path"].encode()).digest())[90:]:
                if item["split"]!="boundary":
                    item["split"]="unused"
    return list(clips.values())


def first(packet):
    ctx=av.CodecContext.create("h264","r")
    ctx.thread_count=1
    frames=ctx.decode(av.Packet(packet))+ctx.decode(None)
    if len(frames)!=1:
        raise ValueError("not an independent frame")
    return frames[0].to_ndarray(format="bgr24")


def extract(record):
    path=Path(record['path'])
    try:
        with path.open("rb") as f:
            stat=os.fstat(f.fileno())
            if f.read(4)!=b'\x05\x13\0\0':
                raise ValueError("not M57")
            for _ in range(32):
                head=f.read(284)
                size,hsize=struct.unpack_from("<II",head)
                if size<280 or hsize!=276 or size-280>stat.st_size-f.tell():
                    raise ValueError("bad header")
                if head[24:280].split(b'\0',1)[0]!=b'VIN/F_H264':
                    f.seek(size-280,1)
                    continue
                length,=struct.unpack("<I",f.read(4))
                if size!=length+320 or not 6<=length<=32*1024**2:
                    raise ValueError("bad payload")
                packet=f.read(length)
                tail,n,ns,_,cam=struct.unpack("<IQQQQ",f.read(36))
                if tail!=32:
                    raise ValueError("bad trailer")
                im=first(packet)
                if im.shape[:2]!=(1080,1920):
                    raise ValueError("not 2M full HD "+str(im.shape))
                sha=hashlib.sha256(packet).hexdigest()
                ok,blob=cv2.imencode(".jpg",im,[cv2.IMWRITE_JPEG_QUALITY,96])
                if not ok:
                    raise ValueError("JPEG failure")
                raw=blob.tobytes()
                out=Path(record.get("country","BR"))/record["split"]/(sha+".jpg")
                out.write_bytes(raw)
                return dict(record,stamp=[stat.st_size,stat.st_mtime_ns],packet=sha,
                            number=n,ns=ns,camera=cam,sha=hashlib.sha256(raw).hexdigest(),
                            luminance=round(float(im[::12,::12].mean()),1))
            raise ValueError("no front camera")
    except (ValueError,OSError,struct.error,av.error.FFmpegError) as exc:
        return dict(record,error=str(exc)[:130])


if __name__=="__main__":
    from tsr_rc3_local import local_root
    local_root(Path.cwd())
    cv2.setNumThreads(1)
    country="TH" if "--thai" in sys.argv else "BR"
    root=Path(country)
    resume="--resume" in sys.argv
    clips=json.loads((root/"inventory.json").read_bytes()) if resume else inventory(Path(sys.argv[1]),country)
    root.mkdir(exist_ok=resume)
    local_root(root)
    for item in clips:item["country"]=country
    if not resume:(root/"inventory.json").write_text(json.dumps(clips,ensure_ascii=False))
    print("inventory",Counter(r["day"] for r in clips),Counter(r["split"] for r in clips),flush=True)
    for part in ["train","dev","holdout"]:
        (root/part).mkdir(exist_ok=True)
        local_root(root/part)
    usable=[r for r in clips if r["split"] not in ("boundary","unused")]
    usable.sort(key=lambda r:hashlib.sha256(r["path"].encode()).digest())
    seen=set()
    stats=Counter()
    previous=[json.loads(line) for line in open(root/"index.jsonl")] if resume else []
    if [r["path"] for r in previous]!=[r["path"] for r in usable[:len(previous)]]:
        raise ValueError("resume inventory mismatch")
    for row in previous:
        if "error" not in row:seen.add(row["sha"])
        stats["error" if "error" in row else row["split"]]+=1
    with open(root/"index.jsonl","a" if resume else "x") as dst,ThreadPoolExecutor(6) as pool:
        for i,row in enumerate(pool.map(extract,usable[len(previous):]),len(previous)):
            if "error" in row:
                stats["error"]+=1
            elif row["sha"] in seen:
                row["error"]="duplicate frame across recordings"
                stats["error"]+=1
            else:
                seen.add(row["sha"])
                stats[row["split"]]+=1
            print(json.dumps(row,ensure_ascii=False),file=dst)
            if i%150==0:
                print(i,stats,flush=True)
                dst.flush()
    print(stats)
