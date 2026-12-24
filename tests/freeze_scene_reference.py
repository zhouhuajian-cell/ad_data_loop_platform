"""Freeze a separate, label-only reference. No use of predictions or review answers."""
import os
import sys
import json
import sqlite3
import zlib
from pathlib import Path
from collections import defaultdict,Counter
from contextlib import closing
import argparse
import cv2
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from clip_lidar_evidence import read_lidar_evidence
from clip_calibration import digest,FROZEN


def project(s,w,h):
    c=s["calibration"]
    rot,trans=np.array(c["rvec"]),np.array(c["tvec"])
    seen=[]
    for obj in s["vehicles"]+s["vulnerable"]:
        pos=np.array(obj["position"])
        if (not obj["track_id"] or obj["points"]<5 or not 0<pos[0]<=120
                or (cv2.Rodrigues(rot)[0]@pos+trans)[2]<=0):
            continue
        u,v=cv2.projectPoints(pos.reshape(1,3),rot,trans,np.array(c["K"]).reshape(3,3),
                              np.array(c["distortion"]))[0].reshape(2)
        if not (0<=u<w and 0<=v<h):
            continue
        kind={"Pedestrian":"person","Rider":"rider"}.get(obj["group"],obj["kind"])
        seen.append((kind,obj["track_id"]))
    return set(seen)


def freeze(source,old,sealed,output,n):
    if n<1 or output.exists():
        raise ValueError("invalid size or existing cohort")
    manifest=json.loads(sealed.read_bytes())
    if digest(manifest)!=FROZEN:
        raise ValueError("unsealed split")
    blocked={x for r in manifest["rows"] for x in (r["uid"],r["video"],*r["frames"]) if x}
    for path in old:
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as index:
            for raw, in index.execute("SELECT payload FROM clips"):
                r=json.loads(zlib.decompress(raw))
                blocked.update([r["uid"],digest(r["group"])])
                blocked.update(f.get("source_sha256") for f in r["frames"])
    stats=Counter()
    items=[]
    with closing(sqlite3.connect(source.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        ids=db.execute("""SELECT c.id,c.video FROM clips c JOIN evidence_records e USING(id)
            WHERE c.active AND c.project='TH_2M' AND c.src_hash=e.source_hash ORDER BY c.id""").fetchall()
        for uid,video in sorted(ids,key=lambda x:digest(["scene57-v1",x[0]])):
            if uid in blocked or digest(video) in blocked:
                stats["overlap"]+=1
                continue
            payload,evidence=db.execute("SELECT d.payload,e.evidence FROM detail d JOIN evidence_records e USING(id) WHERE d.id=?",(uid,)).fetchone()
            frames=json.loads(zlib.decompress(evidence))["detection"]["frames"]
            hashes=[f.get("source_sha256") for f in frames]
            if not all(hashes) or blocked.intersection(hashes):
                stats["overlap"]+=1
                continue
            data=json.loads(zlib.decompress(payload))
            if [f["path"] for f in frames]!=data["frame_paths"] or not all(f.get("width") and f.get("height") for f in frames):
                stats["invalid"]+=1
                continue
            try:
                annotations=read_lidar_evidence(data,True)["frames"]
            except (ValueError,OSError) as exc:
                stats["invalid"]+=1
                if stats["invalid"]<3:print(str(exc)[:90])
                if stats["invalid"]>=20 and not items:raise
                continue
            observations=defaultdict(list)
            for frame,s in zip(frames,annotations):
                for key in project(s,frame["width"],frame["height"]):
                    observations[key].append(s["index"])
            positive=defaultdict(set)
            for (kind,_),indices in observations.items():
                for a,b,c in zip(indices,indices[1:],indices[2:]):
                    if c-a<=3:positive[kind].update([a,b,c])
            items.append(dict(uid=uid,video=digest(video),frames=digest(hashes),
                              xml=digest([s["annotation_revision"] for s in annotations]),
                              visible={k:sorted(v) for k,v in positive.items()}))
            blocked.update([uid,digest(video),*hashes])
            if len(items)%10==0:print("clips",len(items),flush=True)
            if len(items)==n:break
    if len(items)!=n:raise ValueError("incomplete reference")
    with output.open("x") as f:
        json.dump(dict(version="native-projection-1",items=items,sha=digest(items),skipped=stats),f)
    print("sealed",len(items),stats,digest(items))


if __name__=="__main__":
    os.nice(14)
    cv2.setNumThreads(1)
    p=argparse.ArgumentParser()
    for arg in ("source","sealed","output"):
        p.add_argument(arg,type=Path)
    p.add_argument("--exclude",type=Path,nargs="+",required=True)
    p.add_argument("--size",type=int,default=120)
    a=p.parse_args()
    freeze(a.source,a.exclude,a.sealed,a.output,a.size)
