"""Build the P1 candidate ledger and refill vacancies without duplicate frames."""
from contextlib import closing
from pathlib import Path
import sys
import sqlite3
import json
import time
import os
from collections import Counter
from tsr_p1_batch import ROOT,ID,load_forms,read,atomic,session,execute,Queue,PLATFORM,digest
from tsr_p1_sources import baseline
from tsr_p1_content import choose,inspect_all
from tsr_p1_rescue import FOLDER, NAME
from tsr_p1_material import gaps

CAP=50
SECOND="rebalance"
QDIR=ROOT/SECOND


def lookup(folder, name):
    path=folder/"queue.db"
    if not path.is_file():
        raise FileNotFoundError(name)
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        expected=db.execute("SELECT n FROM jobs WHERE job=?", (name,)).fetchone()[0]
        rows={}
        for fid, state, result in db.execute("SELECT fid,state,result FROM items WHERE job=? ORDER BY seq",(name,)):
            if state!="done":
                raise ValueError("incomplete "+name)
            r=json.loads(result)
            if fid!=r["frame_id"] or fid in rows:
                raise ValueError("foreign row")
            rows[fid]=r
        if not rows or len(rows)!=expected:
            raise ValueError("missing rows")
    return rows


def aggregate():
    main=lookup(ROOT,ID)
    extra=lookup(FOLDER,NAME)
    old=baseline()
    combined=main.copy()
    proposals=read(ROOT/"selection.json")
    tracks=read("tracks.json")
    reserve=set(read("suppress-samples.json"))
    for fid,r in extra.items():
        if (fid in combined and combined[fid]["status"]=="passed") or fid in reserve or old[fid]["reason"]!="face_geometry_unverified":
            raise ValueError("ineligible rescue")
        if r["status"]=="passed" or fid not in combined:
            combined[fid]=r
        if r["status"]=="passed":
            original={t["target_id"]:t["shape"] for t in old[fid]["frame"]["targets"]}
            choices={t["target_id"]:dict(orig=original[t["target_id"]],proposed=True,
                        track=tracks[t["target_id"]]) for t in r["record"]["frame"]["targets"] if t["usable"]}
            proposals[fid]=dict(stage="candidate",p0_reason=old[fid]["reason"],targets=choices,reserved=False)
        elif fid not in proposals:
            proposals[fid]=dict(stage="candidate",p0_reason=old[fid]["reason"],targets={},reserved=False)
    winners={fid:r["record"] for fid,r in combined.items() if r["status"]=="passed"}
    checks=inspect_all(winners,tracks,ROOT/"content")
    ids,reasons,materials=choose(winners,tracks,checks,CAP)
    return main,extra,combined,winners,checks,ids,reasons,materials,tracks,proposals


def retryable(group):
    main,extra,combined,winners,checks,ids,reasons,materials,tracks,proposals=group
    occupied={tracks[o["target_id"]]["track_id"] for f in ids for o in winners[f]["objects"]}
    jobs=[]
    for f,reason in reasons.items():
        if reason not in ("material_cap","similar_content","weak_artwork","weak_change"):
            continue
        # Do not replace any earlier chosen frame, split a multi-edit, or change
        # the geometry policy of a second-pass edit.
        if f in extra or len(winners[f]["objects"])!=1:
            continue
        obj=winners[f]["objects"][0]
        track=tracks[obj["target_id"]]
        if track["track_id"] not in occupied:
            jobs.append((track["rank"],-track["quality"],f))
    return [x[2] for x in sorted(jobs)]


def pool_limits(pools,quota):
    available={a["material"] for rows in pools.values() for a in rows}
    if quota is None:
        return {m:CAP for m in sorted(available)}
    if not set(quota)<=available or any(type(v) is not int or not 0<=v<=CAP for v in quota.values()):
        raise ValueError("unsupported quota")
    return quota


def run():
    sys.path.append(str(PLATFORM))
    data=aggregate()
    main,extra,combined,winners,checks,ids,reasons,materials,tracks,proposals=data
    jobs=retryable(data)
    print("before balancing",len(winners),Counter(reasons.values()),len(jobs))
    pools,assets=load_forms()
    limits=pool_limits(pools,None)
    used=Counter(materials)
    history=read("history.json")
    geom=read("screen.json")
    QDIR.mkdir(exist_ok=True)
    plan=dict(earlier=ids,jobs=jobs,limits=limits,cap=CAP,used=materials,
              policy=digest(Path(__file__).read_bytes()))
    if (QDIR/"plan.json").exists() and plan!=read(QDIR/"plan.json"):
        raise ValueError("allocation drift")
    atomic(QDIR/"plan.json",plan)
    if not jobs:
        return
    filled=set()
    with closing(Queue(QDIR/"queue.db")) as q:
        q.enqueue(SECOND,[winners[f]["frame"] for f in jobs],50)
        prior=q.results(SECOND)
        for r in prior:
            if r.get("chosen"):
                obj=r["record"]["objects"][0]
                filled.add(tracks[obj["target_id"]]["track_id"])
                used[obj["material"]]+=1
        n=len(prior)
        if n==len(jobs):
            return
        with session() as engine:
            while True:
                item=q.claim(SECOND,str(os.getpid()),240)
                if not item:
                    break
                frame=item["frame"]
                fid=frame["frame_id"]
                prev=winners[fid]["objects"][0]
                tid=prev["target_id"]
                track=tracks[tid]["track_id"]
                token=item["token"]
                restricted={k:v for k,v in limits.items() if k!=prev["material"]}
                if track in filled:
                    row=dict(frame_id=fid,status="failed",reason="track_duplicate",attempts=[],route="hold")
                else:
                    try:
                        subset=dict(targets={tid:proposals[fid]["targets"][tid]},reserved=False)
                        row=execute(engine,frame,subset,None,geom,pools,assets,history,used,
                                    ROOT/"attempts"/fid/token,restricted)
                    except Exception as exc:
                        q.fail(SECOND,token,str(exc)[:160])
                        raise
                row.update(token=token,batch_id=item["batch_id"],chosen=False)
                if row["status"]=="passed":
                    record=row["record"]
                    o=record["objects"][0]
                    check=inspect_all({fid:record},tracks,QDIR/"content",1)[fid]
                    row["screen"]=check
                    if (not check["reasons"] and o["target_id"]==tid and o["material"] in restricted
                            and used[o["material"]]<limits[o["material"]]):
                        filled.add(track)
                        used[o["material"]]+=1
                        row["chosen"]=True
                if not q.finish(SECOND,token,row):
                    raise RuntimeError("lease expired")
                n+=1
                if n%25==0 or n==len(jobs):
                    print(time.strftime("%T"), n,"/",len(jobs),"added",len(filled),flush=True)
    atomic(QDIR/"capacity.json",dict(used=used,remaining=gaps(limits,used)))


if __name__=="__main__":
    run()
