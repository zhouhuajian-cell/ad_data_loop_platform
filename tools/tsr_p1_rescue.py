"""Second pass on independently measured original sign surfaces. Never replace an accepted image."""
from pathlib import Path
from collections import defaultdict,Counter
from contextlib import closing
import numpy as np
import cv2
import json,sys,os,time

from tsr_p1_sources import baseline,read,atomic,checked_image,PLATFORM,digest
from tsr_p1_batch import ROOT,ID,load_forms,rank,session,check_edit,plain
from tsr_p1_relocate import iou
from tsr_p0_queue import Queue
from tsr_p1_project import project

NAME="geometry-confirm"
FOLDER=ROOT/NAME


def original_hit(engine,im,box):
    from eval_square_qc3 import predict
    for ratio in (.35,1.5,None):
        hits = predict(engine.detector.net,im,box,ratio) if ratio else predict(engine.detector.net,im)
        good = [(iou(coords,box),score,cid,coords) for coords,score,cid in hits
                if iou(coords,box)>=.5 and score>=.35]
        if good:
            overlap,score,cid,rect=max(good)
            return dict(iou=overlap,conf=score,category=cid,box=rect,pad=ratio)
    return None


def input_frame(frame,measurements):
    # Preserve the detector target ID and raw extent for both truth merging and comparison.
    frame=json.loads(json.dumps(frame))
    for t in frame["targets"]:
        geom=measurements.get(t["target_id"])
        if not geom:
            t["usable"]=False
            continue
        if (geom["frame_id"]!=frame["frame_id"] or not t["usable"] or t["box"]!=geom["raw_box"]
                or t["shape"]!=geom["raw_shape"] or geom["evidence"]["consistent_masks"]<2
                or geom["evidence"]["weakest"]<.55 or iou(geom["box"],t["box"])<.5):
            raise ValueError("unsafe edge evidence")
        t["shape"]=geom["shape"]
    return frame


def rescue(engine,frame,measurements,pools,used,hist,path):
    im=checked_image(frame)
    attempts=[]
    native=engine.render
    for t in frame["targets"]:
        if not t["usable"]:
            continue
        geom=measurements[t["target_id"]]
        x,y,r,b=geom["box"]
        if min(r-x,b-y)<24:
            continue
        proof=original_hit(engine,im,geom["box"])
        if not proof:
            continue
        shape=geom["shape"]
        mats=rank(pools,shape,t["target_id"]+"-edge",hist,used,limit=8,short_side=min(r-x,b-y))
        if shape=="square":
            mats=[m for m in mats if m["material"] not in ("ro_road_sign_g01.png","ro_road_sign_g02.png")]
        for m in mats:
            if len(attempts)>=12:
                break
            def render(image,box,asset,shape,neighbors):
                return project(image,dict(t,box=geom["box"]),geom,asset,m["direction"])
            engine.render=render
            try:
                result=engine.attempt(im,frame,[(t,m)],path)
            finally:
                engine.render=native
            result.update(mode="outer",number=len(attempts)+1,source_confirmation=proof,
                          measured_source=geom["box"])
            if result["rendered"] and iou(result["objects"][0]["bbox"],t["box"])<.5:
                if result["passed"]:
                    result.update(passed=False,route="hold",reason="raw_overlap")
            check_edit(engine, im, result)
            attempts.append(result)
            if result["passed"]:
                break
        if attempts and attempts[-1]["passed"]:
            break
    if not attempts:
        attempts=[dict(number=1,mode="precheck",rendered=False,passed=False,
                       reason="unconfirmed_source",route="hold",targets=[])]
    a=attempts[-1]
    out=dict(frame_id=frame["frame_id"],attempts=attempts,
             status="passed" if a["passed"] else "failed",reason=a["reason"],route=a["route"])
    if a["passed"]:
        out["record"]=dict(frame=frame,**{k:a[k] for k in ("objects","image","image_sha256","quality")})
    return json.loads(json.dumps(out,default=plain,allow_nan=False))


def run():
    sys.path.append(str(PLATFORM))
    material,_=load_forms()
    old=baseline()
    geom=read("relocated.json")
    reserve=set(read("suppress-samples.json"))
    history=read("history.json")
    with closing(Queue(ROOT/"queue.db")) as main:
        if main.stats(ID)["done"]!=read(ROOT/"job.json")["candidates"]:
            raise ValueError("primary incomplete")
        primary=main.results(ID)
    used=Counter(o["material"] for r in primary for o in r.get("record",{}).get("objects",[]))
    passed={r["frame_id"] for r in primary if r["status"]=="passed"}
    keys=sorted({g["frame_id"] for g in geom.values()})
    if not keys or set(keys)&(passed|reserve) or any(old[k]["reason"]!="face_geometry_unverified" for k in keys):
        raise ValueError("unexpected source")
    frames=[input_frame(old[k]["frame"],geom) for k in keys]
    FOLDER.mkdir(exist_ok=True)
    plan=dict(n=len(keys),inputs=digest(Path("relocated.json").read_bytes()),
              tool=digest(Path(__file__).read_bytes()),projector=digest(Path(sys.modules["tsr_p1_project"].__file__).read_bytes()))
    job=FOLDER/"job.json"
    if job.exists() and read(job)!=plan:
        raise ValueError("job changed")
    atomic(job,plan)
    with closing(Queue(FOLDER/"queue.db")) as q:
        q.enqueue(NAME,frames,50)
        prior=q.results(NAME)
        if len(prior)==len(keys):
            return
        for row in prior:
            used.update(o["material"] for o in row.get("record",{}).get("objects",[]))
        count=len(prior)
        total=sum(r["status"]=="passed" for r in prior)
        with session() as engine:
            while True:
                entry=q.claim(NAME,str(os.getpid()),lease_seconds=240)
                if not entry:
                    break
                frame=entry["frame"]
                token=entry["token"]
                try:
                    result=rescue(engine,frame,geom,material,used,history,ROOT/"attempts"/frame["frame_id"]/token)
                    result.update(token=token,batch_id=entry["batch_id"])
                except Exception as e:
                    q.fail(NAME,token,str(e)[:120])
                    raise
                if not q.finish(NAME,token,result):
                    raise ValueError("lost claim")
                count+=1
                total+=result["status"]=="passed"
                used.update(o["material"] for o in result.get("record",{}).get("objects",[]))
                if count%20==0 or count==len(keys):
                    print(time.strftime("%T"),count,total,flush=True)


if __name__=="__main__":
    run()
