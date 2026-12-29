"""RO artwork consistency gate. Never change the shared asset library."""
from collections import Counter
from contextlib import closing
from pathlib import Path
import os,sys
from tsr_p1_batch import ROOT,Queue,session,PLATFORM,read,digest,load_forms,atomic
from tsr_p1_balance import CAP,lookup
from tsr_p1_symbol_retry import bank_load,process,identity_test,confirmed
from tsr_p1_reconcile import verify_round,verify_jpegs,check
from tsr_p1_select import select_final
from tsr_p1_content import content
from tsr_p1_release import assemble

NAME="catalog-retry"
DIR=ROOT/NAME
# Restrict advisory triangle labels to checked originals. A filename family alone
# is insufficient: the source catalog includes different junctions and hazards.
FORMS={
    "warning_crossroad.png":"64549dbd2eb06af927328d57e46a12e0157cad1912069e636b48f55a134c5870",
    "warning_roadwork.png":"fcbf8ea5de7e82ead76f804a51cfbb036c45599ec3716879593e073b21a6f3e0",
    "warning_slippery.png":"c5ead6640c3014578670b3b9ff0b78f231c9f86679bbd4816a2086c786223599",
    "warning_steep.png":"fecb835251285fc4f2167295d4751c8269f2ac314b495d40fed991084fa050b6",
    "warning_steep_v2.png":"0468671892be242f9b5630d5ad17c35cfba53f527269e2f2a3a9b597f434337b",
}


def accepted(obj):
    return obj["shape"]!="triangle" or (obj["material"] in FORMS and
            FORMS[obj["material"]]==obj["material_sha256"])


def plan():
    package=ROOT/"final"/"packages"/read(ROOT/"final"/"receipt.json")["package_name"]
    check(digest((package/"manifest.json").read_bytes())==package.name,"catalog input mismatch")
    jobs=[]
    count=Counter()
    for f in read(package/"manifest.json")["frames"]:
        fid=f["frame_id"]
        raw=(package/(fid+".json")).read_bytes()
        check(digest(raw)==f["json_sha256"],"catalog provenance")
        rec=__import__("json").loads(raw)["record"]
        obj,=rec["objects"]
        if accepted(obj):
            count[obj["material"]]+=1
        else:
            jobs.append(dict(frame_id=fid,frame=rec["frame"],tid=obj["target_id"],exclude=obj["material"],
                             stage=rec["stage"],measured=rec["measured_source"],confirm=rec["source_confirmation"]))
    return jobs,count


def retry():
    sys.path.append(str(PLATFORM))
    jobs,used=plan()
    if not jobs:
        return
    DIR.mkdir(exist_ok=True)
    mats,_=load_forms()
    pools={"triangle":[m for m in mats["triangle"] if FORMS.get(m["material"])==m["sha256"]]}
    check(len(pools["triangle"])==len(FORMS),"missing verified templates")
    screen=read("screen.json")
    locations=read("relocated.json")
    history=read("history.json")
    bank=bank_load()
    with closing(Queue(DIR/"queue.db")) as q:
        q.enqueue(NAME,jobs,50)
        rows=q.results(NAME)
        for r in rows:
            if r["status"]=="passed":
                used.update(o["material"] for o in r["record"]["objects"])
        n=len(rows)
        print("queued",len(jobs),"prior",n,flush=True)
        if n==len(jobs):
            return
        with session() as engine:
            while True:
                claim=q.claim(NAME,str(os.getpid()),240)
                if not claim:break
                token=claim["token"]
                try:
                    result=process(claim["frame"],used,screen,locations,engine,pools,history,bank,token)
                except Exception as exc:
                    q.fail(NAME,token,str(exc)[:100])
                    raise
                result.update(token=token,batch_id=claim["batch_id"])
                check(q.finish(NAME,token,result),"lease expired")
                if result["status"]=="passed":
                    used.update(o["material"] for o in result["record"]["objects"])
                n+=1
                if n%20==0 or n==len(jobs):print(n,sum(used.values()),flush=True)


def verified():
    data=select_final()
    jobs,used=plan()
    rows=lookup(DIR,NAME) if jobs else {}
    check(list(rows)==[j["frame_id"] for j in jobs],"catalogue jobs")
    templates={a["sha256"]:a for a in load_forms()[0]["triangle"] if a["sha256"] in FORMS.values()}
    bank=bank_load()
    locations=read("relocated.json")
    stats=data["report"]
    denied=set()
    for job in jobs:
        fid=job["frame_id"]
        r=rows[fid]
        check(fid in data["ids"] and job["frame"]==data["winners"][fid]["frame"],"unbound retry")
        verify_round(r,job["frame"],templates,job["stage"]=="outer",locations,bank)
        if r["status"]=="passed":
            rec=r["record"]
            obj,=rec["objects"]
            check(accepted(obj) and obj["target_id"]==job["tid"],"catalog retry drift")
            used[obj["material"]]+=1
            data["rows"][fid]=r
            data["winners"][fid]=rec
            data["checks"][fid]=r["attempts"][-1]["postcheck"]
            data["recognition"][fid]=r["attempts"][-1]["symbol"]
            data["additions"][fid]=(r,data["selection"][fid])
        else:
            data["decisions"][fid]="catalog_quarantine"
            denied.add(fid)
    data["ids"]=[fid for fid in data["ids"] if fid not in denied]
    check(max(used.values())<=CAP and sum(used.values())==len(data["ids"]),"final cap")
    data["catalog_retry"]=rows
    stats["catalog"]=dict(retried=len(rows),recovered=len(rows)-len(denied),excluded=len(denied))
    stats["image_files"]+=verify_jpegs(rows.values())
    attempts=[a for r in rows.values() for a in r["attempts"]]
    stats["attempts"]+=len(attempts)
    stats["jpeg_attempts"]+=sum(a["rendered"] for a in attempts)
    stats["modes"].update(a["mode"] for a in attempts)
    stats.update(delivered=len(data["ids"]),distinct_tracks=len(data["ids"]),
                 decisions=Counter(data["decisions"].values()),assets=dict(used))
    return data


if __name__=="__main__":
    os.umask(0o077)
    retry()
    result=verified()
    print("audited",result["report"]["catalog"],"selected",len(result["ids"]),flush=True)
    out=ROOT/"delivery"
    out.mkdir(exist_ok=True)
    assemble(result,out)
