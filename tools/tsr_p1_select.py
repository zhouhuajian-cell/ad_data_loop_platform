"""Confirm symbol-family evidence only after the primary package has been sealed."""
import collections
from pathlib import Path

from tsr_p1_reconcile import combined,verify_round,verify_jpegs,check
from tsr_p1_balance import CAP,lookup
from tsr_p1_batch import ROOT,load_forms,read,atomic,digest
from tsr_p1_symbol_retry import workset,DIR,NAME,BANK,bank_load,confirmed,identity_test
from tsr_p1_symbol import family


def select_final():
    data=combined()
    interim=read(ROOT/"release"/"selection.json")
    check(data["ids"]==interim,"intermediate selection drift")
    proof=read(BANK/"symbol.json")
    items,count=workset()
    jobs={j["frame_id"]:j for j in items}
    check(set(interim)==proof["rows"].keys(),"scope mismatch")
    review=lookup(DIR,NAME)
    check(list(jobs)==list(review),"retry coverage")
    bank=bank_load()
    pools,_=load_forms()
    approved={m["sha256"]:m for group in pools.values() for m in group}
    outline=read("relocated.json")
    audit={}
    counts=collections.Counter()
    for fid in interim:
        lock=proof["rows"][fid]
        rec=data["winners"][fid]
        predictions=identity_test(rec,bank)
        check(len(predictions)==1 and len(lock["objects"])==1,"single-edit scope")
        a=predictions[0]
        original=lock["objects"][0]
        check(all(original[k]==a[k] for k in a),"score drift")
        seen=rec["objects"][0]["material_sha256"] in approved
        check(lock["eligible"]==bool(seen and confirmed(a)),"symbol gate")
        if not lock["eligible"]:
            data["decisions"][fid]=original["reasons"][0]
            counts[original["reasons"][0]]+=1
        else:
            audit[fid]=a
    for fid,r in review.items():
        job=jobs[fid]
        verify_round(r,job["frame"],approved,job["stage"]=="outer",outline,bank)
        for trial in r["attempts"]:
            for e in trial["targets"]:
                check(e["target_id"]==job["tid"] and family(e["material"])!=family(job["exclude"]),"same artwork")
                check(count[e["material"]]<CAP,"over cap")
        if r["status"]!="passed":
            continue
        count.update(o["material"] for o in r["record"]["objects"])
        last=r["attempts"][-1]
        data["winners"][fid]=r["record"]
        data["rows"][fid]=r
        data["decisions"][fid]="selected"
        data["additions"][fid]=(r,data["selection"][fid])
        data["checks"][fid]=last["postcheck"]
        audit[fid]=last["symbol"]
    ids=[f for f in interim if f in audit]
    check(max(count.values())<=CAP and sum(count.values())==len(ids),"unbalanced final")
    check(set(ids)=={k for k,r in data["decisions"].items() if r=="selected"},"decision coverage")
    data["ids"]=ids
    data["recognition"]=audit
    data["symbol_retry"]=review
    stats=data["report"]
    stats["symbol"]=dict(before=len(interim),disagreement=counts,prototypes=proof["sha256"],
                         validation=proof["synthetic"],retried=len(review),
                         recovered=sum(1 for r in review.values() if r["status"]=="passed"))
    stats["image_files"]+=verify_jpegs(review.values())
    stages=[a for r in review.values() for a in r["attempts"]]
    stats["attempts"]+=len(stages)
    stats["jpeg_attempts"]+=sum(a["rendered"] for a in stages)
    stats["modes"].update(a["mode"] for a in stages)
    stats.update(delivered=len(ids),distinct_tracks=len(ids),decisions=collections.Counter(data["decisions"].values()),
                 assets=dict(count))
    return data


if __name__=="__main__":
    from tsr_p1_release import assemble
    output=ROOT/"final"
    output.mkdir(exist_ok=True)
    data=select_final()
    print("checked",len(data["ids"]),data["report"]["symbol"],flush=True)
    assemble(data,output)
