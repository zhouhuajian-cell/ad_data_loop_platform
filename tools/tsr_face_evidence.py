"""Candidate-only sign face evidence. Reuse the exact fine35 crop via Hub IPC."""
import argparse
from contextlib import ExitStack
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time

import cv2
import numpy as np
from PIL import Image

import scene_adapter
from tsr_generic_review import DETECTOR,key
from tsr_geometry import review_box

PROMPTS={
    "front":["front of a circular road traffic sign with a border and a symbol", "a triangular warning road sign with a red outline", "a blue and white pedestrian crossing sign", "a rectangular motorway direction board with place names and arrows", "a reflective road chevron board marking a curve", "a speed limit sign", "a parking traffic sign", "a road construction traffic sign", "a blue mandatory traffic sign with an arrow", "a roadside regulatory traffic sign on a pole", "a route number or highway exit sign"],
    "back":["the plain grey metal rear of a road sign on a pole", "the back of a traffic sign showing its mounting bracket and metal post", "a blank dark gray circular sign seen from behind on a pole", "the unpainted backside of a rectangular traffic sign", "the grey back of a triangular road sign"],
    "commercial":["an advertising billboard", "a company's logo on a building or shop sign", "a fuel station logo on a tall pylon", "a commercial brand logo on a truck", "advertisement posters", "a business sign for a store or restaurant", "advertising sign for a gas station"],
    "noise":["a speed limit sticker on the back of a truck", "a car wheel with a tire", "the side mirror or rear light of a vehicle", "a convex traffic mirror", "an object which is not a traffic sign", "a building, roof or window", "a traffic light", "a streetlamp or utility pole"]
}


def raw_crops(row):
    raw=Path(row["path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=row["sha256"]:
        raise ValueError("source changed")
    im=Image.open(io.BytesIO(raw)).convert("RGB")
    crops=[]
    for h in row["hits"]:
        if h.get("model_sha256")!=DETECTOR or h.get("expanded"):
            raise ValueError("unexpected source")
        x,y,r,b=review_box(im,h)
        pad=max(r-x,b-y)*.14
        crop=im.crop((max(0,int(x-pad)),max(0,int(y-pad)),min(im.width,int(r+pad)),min(im.height,int(b+pad))))
        a=np.asarray(im.crop((x,y,r,b)))
        color=np.ptp(a,axis=2)
        colorbar=(y<4 and b<=20 and r<=170 and (color>100).mean()>.25 and a.std(axis=0).mean()<23)
        crops.append((crop,[x,y,r,b,float((color>38).mean()),float(a.mean()),bool(colorbar)]))
    return crops


def run(folder,panel):
    cv2.setNumThreads(1)
    read=lambda f:json.loads(f.read_bytes())
    state=read(folder/"status.json")
    rows=read(folder/"rows.json")
    if state["state"]!="review" or state["matched"]!=len(rows):
        raise ValueError("completed review job required")
    cfg=read(panel)
    if hashlib.sha256(Path(cfg["registry"]).read_bytes()).hexdigest()!=cfg["pin"]:
        raise ValueError("hub changed")
    spec=read(Path(cfg["registry"]))["profiles"]["production"]
    db=sqlite3.connect(folder/"sign-faces.sqlite3",timeout=20)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS evidence (id TEXT PRIMARY KEY, boxes TEXT, vectors BLOB)")
    db.execute("CREATE TABLE IF NOT EXISTS meta (name TEXT PRIMARY KEY, payload BLOB)")
    binding=json.dumps([folder.name,cfg["pin"],PROMPTS,hashlib.sha256(Path(__file__).read_bytes()).hexdigest()])
    with db:
        db.execute("INSERT OR IGNORE INTO meta VALUES('binding',?)",(binding,))
        if db.execute("SELECT payload FROM meta WHERE name='binding'").fetchone()[0]!=binding:
            raise ValueError("face version changed")
    done={v for v, in db.execute("SELECT id FROM evidence")}
    with scene_adapter._client_process(spec,"production",cfg["pin"]) as hub:
        next_check=0
        def invoke(method,*args):
            nonlocal next_check
            while True:
                try:
                    with ExitStack() as locks:
                        for path in ("/data/avsynth/state/clip_flow/.mining.lock","/data/render_hybrid/.objtask.lock"):
                            handle=locks.enter_context(open(path,"a"))
                            fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
                        if time.monotonic()>next_check:
                            free=int(subprocess.check_output(["nvidia-smi","-i","0","--query-gpu=memory.free",
                                    "--format=csv,noheader,nounits"],text=True,timeout=3))
                            if free<2400:
                                raise BlockingIOError()
                            next_check=time.monotonic()+5
                        return method(*args)
                except BlockingIOError:
                    time.sleep(2)
        prompts=sum(PROMPTS.values(),[])
        bank=np.asarray(invoke(hub.texts,prompts),dtype=np.float32)
        with db:
            db.execute("INSERT OR REPLACE INTO meta VALUES('bank',?)",(bank.tobytes(),))
        for n,row in enumerate(rows):
            k=key(row)
            if k in done:
                continue
            crops=raw_crops(row)
            vectors=[]
            for i in range(0,len(crops),2):
                vectors.extend(invoke(hub.vectors,[c[0] for c in crops[i:i+2]]))
            if len(vectors)!=len(crops):
                raise ValueError("missing face features")
            with db:
                db.execute("INSERT INTO evidence VALUES(?,?,?)",(k,json.dumps([c[1] for c in crops]),
                                                               np.asarray(vectors,dtype=np.float16).tobytes()))
            if n%200==0:
                print(n,time.time(),flush=True)
    print("complete",len(rows))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("folder",type=Path)
    parser.add_argument("panel",type=Path)
    args=parser.parse_args()
    run(args.folder,args.panel)
