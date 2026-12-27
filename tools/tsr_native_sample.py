"""Deterministic logs_new discovery. Requires a read-only mount; no sidecars or input edits."""
from pathlib import Path
import argparse
import bisect
from collections import Counter
import json
import hashlib
import os
import re
import struct
import sys
import math
import numpy as np

from tsr_rc3_local import local_root
from tsr_rc4_tiles import checked,PINS

COUNTRIES=("AT","BR","CZ","DE","ID","RU","SK","TH","RO")
BASE=Path("/mnt/logs_new")
EU=BASE/"018_LYNK01-001/overseas/Europe"
VEHICLES={"BR":BASE/"019_EX5-001/South_america/BR/2026/9","TH":BASE/"011_HS5002-OBJ/Overseas/TH/data_ok",
          "ID":BASE/"02_GS4-002/Overseas/ID/12","RU":BASE/"020_E5-001/Russia/Overseas/10",
          **{cc:EU/cc for cc in ("AT","DE","CZ","SK","RO")}}
DATES={"AT":"20261031 20261002 20260905 20260904 20261003",
       "BR":"20260916 20260910 20260922 20260925 20260903",
       "TH":"20260830 20260903 20260904 20260829 20260902 20260831",
       "ID":"20261210 20261212 20261202 20261213 20261208 20261214",
       "RU":"20261016 20261017 20261020 20261001 20261003 20261008",
       "DE":"2026/10/20261003 2026/10/20261031 2026/9/20260901",
       "CZ":"2026/20260729 2026/20260727 2026/20260728",
       "SK":"20260910 20260909 20260907 20260908",
       "RO":"20260918 20260915 20260919 20260921 20260917"}
SEED="tsr-native-stage1-20261227"
BUFFER=120


def sha(x):
    return hashlib.sha256(x).hexdigest()


def order(path):
    return sha((SEED+str(path)).encode())


def nearest(times,t):
    k=bisect.bisect_left(times,t)
    return min((abs(x-t) for x in times[max(0,k-1):k+1]),default=10**12)


def candidates(day):
    def scan(path,depth):
        if depth>6 or not path.is_dir() or path.is_symlink():
            return
        items=sorted(path.iterdir(),key=order)
        if path.name.lower()=="cam_st_x2f_front":
            yield from (f for f in items if f.is_dir() and "2m" in f.name.lower())
            return
        files=[f for f in items if f.suffix.lower()==".vin" and "2m" in f.name.lower()
               and not f.name.startswith("split_") and "8m" not in f.name.lower()]
        if files:
            yield from files
            return
        for d in items:
            s=d.name.lower()
            if (any(t in s for t in ("8m","imu","lidar","pose","gnd","output","error","废弃","无用","不可用","模板","标定"))
                    or s.startswith(".") or s=="ap18" or s=="obj"):
                continue
            if d.is_dir():
                yield from scan(d,depth+1)
    yield from scan(day,0)


def extract(path):
    import cv2
    if path.is_dir():
        jpgs=sorted(f for f in path.iterdir() if f.suffix.lower()==".jpg")
        if not jpgs:
            raise ValueError("no jpg")
        file=jpgs[len(jpgs)//2]
        m=re.match(r"^(\d+)_(\d{13})_13_",file.name)
        if not m or file.is_symlink():
            raise ValueError("not timestamped front camera")
        stamp=int(m[2])/1000
        data=file.read_bytes()
        im=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
        return file,stamp,int(m[1]),im,sha(data)
    from tsr_rc3_road import first
    with path.open("rb") as stream:
        size=os.fstat(stream.fileno()).st_size
        if stream.read(4)!=b"\x05\x13\0\0":
            raise ValueError("not vin")
        for _ in range(32):
            header=stream.read(284)
            length,hsize=struct.unpack_from("<II",header)
            if hsize!=276 or not 280<=length<=size-stream.tell()+280:
                raise ValueError("bad header")
            if header[24:280].split(b"\0",1)[0]!=b"VIN/F_H264":
                stream.seek(length-280,1)
                continue
            n,=struct.unpack("<I",stream.read(4))
            if length!=n+320 or not 6<=n<=32*1024**2:
                raise ValueError("invalid payload")
            data=stream.read(n)
            trailer,fid,ns,_,camera=struct.unpack("<IQQQQ",stream.read(36))
            if trailer!=32:
                raise ValueError("bad frame")
            return path,ns/1e9,fid,first(data),sha(data)
    raise ValueError("no camera")


def collect(v,rc4,out,limit):
    import cv2
    cv2.setNumThreads(1)
    if not os.statvfs(BASE).f_flag&os.ST_RDONLY:
        raise ValueError("network mount must be read only")
    source=json.loads(checked(v,"sources.json",PINS["sources.json"]))["selected"]
    blocked=set(source)
    clocks={cc:[] for cc in COUNTRIES}
    for k,r in source.items():
        clocks[r["country"]].append(float(Path(r["path"]).stem))
    for cc in ("BR","TH"):
        for r in map(json.loads,(rc4/cc/"index.jsonl").read_bytes().splitlines()):
            if "error" not in r:
                blocked.update((r["sha"],r["packet"]))
                clocks[cc].append(r["ns"]/1e9)
    negative=json.loads((v/"ro-diagnostic.json").read_bytes())
    blocked.update(negative)
    for r in negative.values():
        m=re.search(r"_(\d{13})_13_",r["path"])
        if m:clocks["RO"].append(int(m[1])/1000)
    seen=set()
    summary={}
    for cc in COUNTRIES:
        times=sorted(clocks[cc])
        pool=[]
        counts=Counter()
        (out/cc).mkdir()
        for day in DATES[cc].split():
            d=VEHICLES[cc]/day
            if d.is_dir():
                pool.append(iter(candidates(d)))
        used=[]
        ids=set()
        with (out/cc/"sources.jsonl").open("x") as stream:
            while pool and len(used)<limit and counts["attempts"]<limit*10:
                group=pool.pop(0)
                path=next(group,None)
                if path is None:
                    continue
                pool.append(group)
                counts["attempts"]+=1
                if path.is_symlink() or path.stem in ids or "8m" in str(path).lower():
                    continue
                path.resolve().relative_to(VEHICLES[cc].resolve())
                if not os.statvfs(path).f_flag&os.ST_RDONLY:
                    raise ValueError("unverified input")
                try:
                    file,t,no,im,original=extract(path)
                except (OSError,ValueError,struct.error,RuntimeError,cv2.error) as exc:
                    counts["unreadable"]+=1
                    continue
                if im is None or im.shape!=(1080,1920,3) or not 1.7e9<t<1.9e9:
                    counts["invalid"]+=1
                    continue
                gap=nearest(times,t)
                if gap<BUFFER or any(abs(t-a)<30 for a in used):
                    counts["excluded_time"]+=1
                    continue
                ok,buf=cv2.imencode(".jpg",im,[cv2.IMWRITE_JPEG_QUALITY,96])
                if not ok:
                    raise ValueError("jpeg")
                binary=buf.tobytes() if path.is_file() else file.read_bytes()
                key=sha(binary)
                if {original,key}&(blocked|seen):
                    counts["duplicate"]+=1
                    continue
                small=cv2.resize(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),(64,36),interpolation=cv2.INTER_AREA)
                fingerprint=sha(small.tobytes())
                if fingerprint in seen:
                    continue
                idx=len(used)
                (out/cc/(str(idx)+".jpg")).write_bytes(binary)
                print(json.dumps(dict(country=cc,index=idx,source=str(file),time=t,frame=no,sha=key,
                       source_sha=original,margin_s=round(gap,2),pixel_sha=fingerprint),ensure_ascii=False),file=stream,flush=True)
                used.append(t)
                seen.update((key,original,fingerprint))
                ids.add(path.stem)
        summary[cc]=dict(frames=len(used),stats=counts)
        print(cc,summary[cc],flush=True)
    (out/"collection.json").write_text(json.dumps(dict(summary=summary,pins=PINS,seed=SEED,buffer=BUFFER),indent=2))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("v3",type=Path)
    p.add_argument("rc4",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--limit",type=int,default=48)
    a=p.parse_args()
    if a.out.name in ("",".","..") or not 1<=a.limit<=200:
        raise ValueError("invalid destination")
    root=local_root(a.out.parent)/a.out.name
    root.mkdir()
    collect(local_root(a.v3),local_root(a.rc4),local_root(root),a.limit)
