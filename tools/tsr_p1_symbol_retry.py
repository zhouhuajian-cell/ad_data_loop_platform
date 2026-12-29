"""Bounded artwork retries for the rejected subset only, never edit an earlier JPEG."""
import sys
import os
import time
import json
import cv2
import numpy as np
from contextlib import closing
from pathlib import Path
from collections import Counter
from tsr_p1_batch import ROOT,ROOT as BASE,Queue,session,read,atomic,checked_image,plain,digest,PLATFORM,check_edit,load_forms
from tsr_p1_balance import CAP,lookup
from tsr_p1_material import rank
from tsr_p1_symbol import family,identify
from tsr_p1_content import content
from tsr_p1_reconcile import verify_round
from tsr_p1_project import project
from tsr_p1_audit import check

DIR=ROOT/"symbol-retry"
NAME="symbol_retry"
BANK=ROOT/"symbols"


def bank_load():
    identity=read(BANK/"prototype.json")
    model=identity["bank"]
    check(identity["model_id"]==digest(json.dumps(model,sort_keys=True).encode()),"prototype changed")
    bank={}
    with np.load(BANK/"prototype.npz",allow_pickle=False) as params:
        for k,v in model.items():
            mat=params[k]
            check(digest(mat.tobytes())==v["sha"],"prototype digest")
            bank[k]=v["labels"],mat
    return bank


def identity_test(rec,bank):
    raw=Path(rec["image"]).read_bytes()
    check(digest(raw)==rec["image_sha256"],"delivery modified")
    image=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
    preds=[]
    for obj in rec["objects"]:
        x,y,u,v=obj["bbox"]
        pred=identify(bank,obj["shape"],image[y:v,x:u])
        preds.append(dict(prediction=pred,expected=family(obj["material"]),target_id=obj["target_id"]))
    return preds


def confirmed(pred):
    x=pred["prediction"]
    return x["label"]==pred["expected"] and x["score"]>=.54 and x["margin"]>=.025


def workset():
    receipt=read(ROOT/"release"/"receipt.json")
    proof=read(BANK/"symbol.json")
    check(proof["reference"]==receipt["package_name"] and
          proof["sha256"]==read(BANK/"prototype.json")["model_id"],"reference drift")
    package=ROOT/"release"/"packages"/receipt["package_name"]
    check(digest((package/"manifest.json").read_bytes())==package.name,"manifest")
    count=Counter()
    tasks=[]
    for frame in read(package/"manifest.json")["frames"]:
        fid=frame["frame_id"]
        evidence=proof["rows"][fid]
        data=(package/(fid+".json")).read_bytes()
        check(digest(data)==frame["json_sha256"] and frame["image_sha256"]==evidence["image_sha256"],"identity")
        rec=json.loads(data)["record"]
        check(len(rec["objects"])==1,"expected single edits for this cohort")
        obj=rec["objects"][0]
        if evidence["eligible"]:
            count[obj["material"]]+=1
        else:
            tasks.append(dict(frame_id=fid,frame=rec["frame"],tid=obj["target_id"],exclude=obj["material"],
                              stage=rec["stage"],measured=rec.get("measured_source"),
                              confirm=rec.get("source_confirmation")))
    return tasks,count


def run():
    sys.path.append(str(PLATFORM))
    DIR.mkdir(exist_ok=True)
    jobs,used=workset()
    locations=read("relocated.json")
    screen=read("screen.json")
    hist=read("history.json")
    pools,all_assets=load_forms()
    bank=bank_load()
    plan=dict(version=digest(Path(__file__).read_bytes()),cohort=digest((BANK/"symbol.json").read_bytes()),
              jobs=[r["frame_id"] for r in jobs],occupied=used)
    if (DIR/"plan.json").exists():
        check(read(DIR/"plan.json")==plan,"retry job drift")
    atomic(DIR/"plan.json",plan)
    with closing(Queue(DIR/"queue.db")) as q:
        q.enqueue(NAME,jobs,50)
        prior=q.results(NAME)
        for r in prior:
            if r["status"]=="passed":
                used.update(o["material"] for o in r["record"]["objects"])
        n=len(prior)
        ok=sum(r["status"]=="passed" for r in prior)
        if n==len(jobs):
            return
        with session() as engine:
            while True:
                entry=q.claim(NAME,str(os.getpid()),240)
                if not entry:
                    break
                job=entry["frame"]
                fid=job["frame_id"]
                token=entry["token"]
                try:
                    result=process(job,used,screen,locations,engine,pools,hist,bank,token)
                except Exception as e:
                    q.fail(NAME,token,str(e)[:120])
                    raise
                result.update(token=token,batch_id=entry["batch_id"])
                check(q.finish(NAME,token,result),"lost claim")
                n+=1
                if result["status"]=="passed":
                    ok+=1
                    used.update(o["material"] for o in result["record"]["objects"])
                if n%20==0 or n==len(jobs):
                    print(time.strftime("%T"),n,len(jobs),ok,flush=True)


def process(job,used,screen,locations,engine,pools,hist,bank,token):
    tid=job["tid"]
    frame=job["frame"]
    f=frame["frame_id"]
    t=next(t for t in frame["targets"] if t["target_id"]==tid)
    shape=t["shape"]
    stage=job["stage"]
    g=locations[tid] if stage=="outer" else screen.get(tid,{}).get("geometry")
    mats=rank(pools,shape,tid+"-symbol",hist,used,
              {m["material"]:CAP for m in pools[shape] if family(m["material"])!=family(job["exclude"])},limit=7)
    im=checked_image(frame)
    checks=[]
    for m in mats:
        # Reuse only a verified alignment. The source is always the original full image.
        def render(image,box,asset,shape,neighbors):
            measure=dict(t,box=g["box"]) if stage=="outer" else t
            return project(image,measure,g,asset,m["direction"],variant=int(stage=="relight"))
        native=engine.render
        try:
            if stage in ("outer","refit","relight"):
                engine.render=render
            a=engine.attempt(im,frame,[(t,m)],ROOT/"attempts"/f/token)
        finally:
            engine.render=native
        a.update(mode=stage if stage!="replay" else "legacy",number=len(checks)+1)
        if stage=="outer":
            from tsr_p1_relocate import iou
            a.update(measured_source=job["measured"],source_confirmation=job["confirm"])
            if a["passed"] and iou(t["box"],a["objects"][0]["bbox"])<.5:
                a.update(passed=False,route="hold",reason="raw_overlap")
        check_edit(engine,im,a)
        if a["passed"]:
            rec=dict(frame=frame,**{k:a[k] for k in ("image","image_sha256","quality","objects")})
            a["postcheck"]=content(rec)
            a["symbol"]=identity_test(rec,bank)[0]
            if a["postcheck"]["reasons"] or not confirmed(a["symbol"]):
                a.update(passed=False,reason="symbol_screen",route="hold")
        checks.append(a)
        if a["passed"]:
            break
    if not checks:
        checks=[dict(passed=False,route="hold",number=1,rendered=False,mode="selection",reason="no_asset",targets=[])]
    a=checks[-1]
    row=dict(frame_id=f,attempts=checks,status="passed" if a["passed"] else "failed",
             reason=a["reason"],route=a["route"])
    if a["passed"]:
        row["record"]=rec
    return json.loads(json.dumps(row,default=plain,allow_nan=False))


if __name__=="__main__":
    run()
