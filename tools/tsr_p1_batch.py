"""Reversible P1 experiment, same RO source hashes as P0, no production writes."""
import sys
import os
import re
import traceback
import time
import json
from collections import Counter
from pathlib import Path
from contextlib import closing
import numpy as np
import cv2
from tsr_p0_scan import PLATFORM,atomic,read,digest,MODEL
from tsr_p0_queue import Queue
from tsr_p0_manifest import freeze_pool
from tsr_p0_engine import session,checked_image,plain
from tsr_p1_sources import BASE,JOB,baseline,load_sources
from tsr_p1_material import rank
from tsr_p1_project import project
from tsr_p1_quality import inspect_edit

ID="RO-890de4a3-P1"
ROOT=Path(ID).resolve()
CUT=.89
FAMILIES={
    "circle":r"(?:speed_limit_(?:10|15|20|25|30|35|50|60|70|80|90|100|110|120|130)|mandatory_go_straight|prohibition_no_(?:entry|parking|overtaking|u_turn|left|right|trucks|pedestrians))\.png",
    "square":r"ro_road_sign_(?:g01|g02|g04|g09|g66|g67|g83|f26|f27)\.png",
    "triangle":r"warning_(?:crossroad|narrow|slippery|steep|roadwork)(?:_v[23])?\.png",
}


def load_forms():
    orig=read(JOB/"materials.json")
    if digest(json.dumps(orig,sort_keys=True).encode())!=read(JOB/"job.json")["material_digest"]:
        raise ValueError("material pool drift")
    pools={}
    for shape,materials in orig.items():
        pools[shape]=[]
        for m in materials:
            p=Path(m["path"])
            if p.is_symlink() or p.resolve().parent!=Path("/data/tsr_library_v2/RO") or digest(p.read_bytes())!=m["sha256"]:
                raise ValueError("source material identity")
            if re.fullmatch(FAMILIES[shape],m["material"]):
                pools[shape].append(m)
        if not pools[shape]:
            raise ValueError("material family empty")
    return pools, {m["sha256"]:m for group in orig.values() for m in group}


def file_versions():
    base=Path(__file__).resolve().parent
    code=[base/f for f in ("tsr_p0_engine.py","tsr_p1_batch.py","tsr_p1_project.py","tsr_p1_geometry.py",
                          "tsr_p1_screen.py","tsr_p1_material.py","tsr_p1_track.py","tsr_p1_quality.py")]
    code.extend(PLATFORM/f for f in ("tsr_sign_render.py","tsr_engine.py","pipeline6.py","quality_contract.py",
                                "tsr_shape_guard.py","auto_qc.py","tsr_square_qc.py","tsr_square_defects.py"))
    return {p.name:digest(p.read_bytes()) for p in code}


def prepare():
    sys.path.append(str(PLATFORM))
    from rc10m_countries import check_review
    rows=load_sources(Path("scan"))
    old=baseline()
    geometry=read("screen.json")
    suppressed=set(read("suppress-samples.json"))
    tracks=read("tracks.json")
    pools,assets=load_forms()
    selected=[]
    proposal={}
    count=Counter()
    prior_task="890de4a3a0d44535826c9caf53492da4"
    if read(Path("/data/avsynth/state/frame_screen")/prior_task/"excluded.json"):
        raise ValueError("review status changed")
    for frame,stage in rows:
        sha=frame["frame_id"]
        past=old.get(sha)
        if (stage=="candidate")!=bool(past) or (past and past["frame"]!=frame):
            raise ValueError("baseline mismatch")
        # Blind source material is never used to fit, choose, rank, or illustrate new variants.
        # Keep only the original fixed-policy output for this reserved subset.
        if sha in suppressed and not (past and past["status"]=="passed"):
            count["reserved_input"]+=1
            continue
        if past:
            reason=past["reason"]
        else:
            reason=stage
        recheck=reason=="ok"
        options={}
        for target in frame["targets"]:
            tid=target["target_id"]
            g=geometry.get(tid)
            if g and g["frame_id"]!=sha:
                raise ValueError("wrong geometry")
            orig=target["shape"]
            proposed=g and g["label"]!="unknown"
            if not recheck and proposed:
                target.update(shape=g["label"],usable=True)
            # Do not retry a rejected candidate as a rectangle just because Otsu said square.
            if not recheck and target["usable"] and not proposed and reason=="face_geometry_unverified":
                target["usable"]=False
            if target["usable"]:
                if sha not in suppressed and tid not in tracks:
                    raise ValueError("missing track")
                options[tid]=dict(orig=orig,proposed=bool(proposed),track=tracks.get(tid,dict(track_id=tid,
                        reason="reserved",quality=0.,rank=1,track_size=1)))
        if not options:
            count["no_proposal"]+=1
            continue
        count[reason]+=1
        selected.append(frame)
        proposal[sha]=dict(p0_reason=reason,stage=stage,targets=options,reserved=sha in suppressed)
    selected.sort(key=lambda f:(proposal[f["frame_id"]]["p0_reason"]!="ok",
                   proposal[f["frame_id"]]["p0_reason"]!="face_geometry_unverified",
                   min(t["track"]["rank"] for t in proposal[f["frame_id"]]["targets"].values()),
                   f["timestamp_ms"],f["frame_id"]))
    ROOT.mkdir(exist_ok=True)
    file=freeze_pool(selected,ROOT/"pools",verify_files=False)
    job=dict(job_id=ID,country="RO",source_job=prior_task,scanned=24715,valid=20942,excluded=3773,
             boxes=19456,detected=8187,batch_size=100,candidates=len(selected),pool_id=file.stem,
             pool_sha256=digest(file.read_bytes()),policy="p1.1",versions=file_versions(),categories=count,
             bindings={name:digest(Path(name).read_bytes()) for name in
                       ("screen.json","tracks.json","history.json","suppress-samples.json","scan/complete.json")})
    if (ROOT/"job.json").exists() and read(ROOT/"job.json")!=job:
        raise ValueError("job changed")
    atomic(ROOT/"job.json",job)
    atomic(ROOT/"selection.json",proposal)
    atomic(ROOT/"materials.json",pools)
    with closing(Queue(ROOT/"queue.db")) as q:
        inserted=q.enqueue(ID,selected,100)
    print("new",inserted,"candidates",len(selected),dict(count),"families",{k:len(v) for k,v in pools.items()})


def check_edit(engine, original, info):
    if not info["passed"]:
        return
    path=Path(info["image"])
    data=path.read_bytes()
    if digest(data)!=info["image_sha256"]:
        raise ValueError("post-encode drift")
    final=cv2.imdecode(np.frombuffer(data,np.uint8),1)
    risks=[]
    for obj in info["objects"]:
        value=inspect_edit(original,final,obj,engine.assets[obj["material_sha256"]])
        obj["visual_check"]=value
        if not value["accepted"]:
            risks.extend(value["reasons"])
    if risks:
        info.update(reason=risks[0],route="hold",passed=False)


def execute(engine,frame,selection,old,geometry,pools,assets,hist,used,folder,quota=None):
    im=checked_image(frame)
    tries=[]
    targets={t["target_id"]:t for t in frame["targets"]}
    native=engine.render
    def run(plan,mode):
        chosen=plan[0][0]
        geom=geometry.get(chosen["target_id"],{}).get("geometry")
        def render(image,box,asset,shape,neighbors):
            return project(image,chosen,geom,asset,plan[0][1]["direction"],variant=int(mode=="relight"))
        try:
            if mode in ("refit","relight"):
                engine.render=render
            result=engine.attempt(im,frame,plan,folder)
        finally:
            engine.render=native
        check_edit(engine,im,result)
        result.update(mode=mode,number=len(tries)+1)
        tries.append(result)
        return result["passed"]
    if old and old["status"]=="passed":
        # Repeat the precise P0 material choices and recheck independent models on the final JPEG.
        original=old["attempts"][-1]
        plan=[(targets[e["target_id"]],assets[e["material_sha256"]]) for e in original["targets"]]
        if run(plan,"replay") and tries[-1]["image_sha256"]!=original["image_sha256"]:
            raise ValueError("P0 winner JPEG does not reproduce")
    if not selection["reserved"] and (not tries or not tries[-1]["passed"]):
        opts=selection["targets"]
        order=sorted(opts,key=lambda k:(opts[k]["track"]["rank"],-opts[k]["track"]["quality"],-targets[k]["score"]))
        # Try each target independently. Other sign faces stay protected even on failure.
        for tid in order[:3]:
            t=targets[tid]
            x,y,r,b=t["box"]
            label=t["shape"]
            g=geometry.get(tid,{})
            use_refit=bool(g.get("geometry")) and g["label"]==label
            mats=rank(pools,label,tid,hist,used,quota,limit=7,short_side=min(r-x,b-y))
            if g.get("blue",0.)>.45 and label=="square":
                mats=[m for m in mats if m["material"] not in ("ro_road_sign_g01.png","ro_road_sign_g02.png")]
            if not mats:
                continue
            # Try independently supported perspective geometry and the legacy estimator.
            modes=["refit","legacy"] if use_refit else ["legacy"]
            rejected=set()
            for m in mats:
                if len(tries)>=12:
                    break
                for mode in modes:
                    if mode in rejected or len(tries)>=12:
                        continue
                    if run([(t,m)],mode):
                        break
                    a=tries[-1]
                    if a["reason"] in ("perspective_unstable","geometry_area","source_geometry","clipped",
                                       "triangle_orientation_mismatch","triangle_orientation_unverified",
                                       "source_circle_aspect_ambiguous"):
                        rejected.add(mode)
                    if a["reason"]=="pixel_check_failed" and mode=="refit" and len(tries)<12:
                        if run([(t,m)],"relight"):
                            break
                    if a["rendered"]:
                        break
                if tries and tries[-1]["passed"]:
                    break
            if tries and tries[-1]["passed"]:
                break
    if not tries:
        tries=[dict(rendered=False,mode="selection",reason="no_asset",passed=False,number=1,targets=[],route="hold")]
    end=tries[-1]
    record=dict(frame_id=frame["frame_id"],status="passed" if end["passed"] else "failed",
                attempts=tries,reason=end["reason"],route=end["route"])
    if end["passed"]:
        record["record"]=dict(frame=frame,**{k:end[k] for k in ("image","image_sha256","objects","quality")})
    return json.loads(json.dumps(record,default=plain,allow_nan=False))


def run(limit=0):
    sys.path.append(str(PLATFORM))
    job=read(ROOT/"job.json")
    if job["versions"]!=file_versions():
        raise ValueError("pipeline version drift")
    for name,sha in job["bindings"].items():
        if digest(Path(name).read_bytes())!=sha:
            raise ValueError("input drift")
    frozen=ROOT/"pools"/(job["pool_id"]+".json")
    if digest(frozen.read_bytes())!=job["pool_sha256"]:
        raise ValueError("pool drift")
    frames={f["frame_id"]:f for f in read(frozen)["frames"]}
    old=baseline()
    selection=read(ROOT/"selection.json")
    pools,assets=load_forms()
    geometry=read("screen.json")
    hist=read("history.json")
    used=Counter()
    with closing(Queue(ROOT/"queue.db")) as q:
        prior=q.results(ID)
        for r in prior:
            used.update(o["material"] for o in r.get("record",{}).get("objects",[]))
        t0=time.monotonic()
        passed=sum(r["status"]=="passed" for r in prior)
        done=len(prior)
        if done==len(frames):
            return
        with session() as engine:
            while True:
                item=q.claim(ID,"p1-"+str(os.getpid()),lease_seconds=240)
                if not item:
                    break
                f=item["frame"]
                fid=f["frame_id"]
                try:
                    if f!=frames[fid]:
                        raise ValueError("frame drift")
                    result=execute(engine,f,selection[fid],old.get(fid),geometry,pools,assets,hist,used,
                                   ROOT/"attempts"/fid/item["token"])
                    result.update(token=item["token"],batch_id=item["batch_id"])
                    if not q.finish(ID,item["token"],result):
                        raise RuntimeError("lease lost")
                    passed+=result["status"]=="passed"
                    used.update(o["material"] for o in result.get("record",{}).get("objects",[]))
                except Exception as exc:
                    q.fail(ID,item["token"],str(exc)[:160])
                    raise
                done+=1
                if done%20==0 or done==len(frames) or done==len(prior)+1:
                    stats=dict(done=done,passed=passed,total=len(frames),elapsed=round(time.monotonic()-t0,1),
                               previous=len(prior),edits=sum(used.values()))
                    atomic(ROOT/"progress.json",stats)
                    print(time.strftime("%T"),stats,flush=True)
                if limit and done-len(prior)>=limit:
                    break


if __name__=="__main__":
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument("--limit",type=int,default=0)
    ap.add_argument("--prepare",action="store_true")
    args=ap.parse_args()
    if args.prepare:
        prepare()
    run(args.limit)
