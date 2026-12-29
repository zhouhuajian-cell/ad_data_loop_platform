"""Verify the first and second geometry ledgers and immutable selection with no label promotion."""
import json
from pathlib import Path
from collections import Counter
import sys
import cv2
import numpy as np
from tsr_p1_balance import ROOT,ID,NAME,SECOND,FOLDER,QDIR,CAP,aggregate,retryable,lookup
from tsr_p1_sources import baseline,read,atomic,digest
from tsr_p1_batch import load_forms
from tsr_p1_relocate import iou
from tsr_p1_rescue import input_frame
from tsr_p1_audit import check,encode,audit,evidence,delivery
from tsr_p1_content import content


def replay_notes():
    state=read(ROOT/"job.json")
    return dict(policy=state["policy"],pool=state["pool_id"],sources=state["bindings"])


def verify_round(row,f,allowed,outer,measures=None,symbols=None):
    """Check original source evidence, neighbor/shape constraints, model agreement and exact outputs."""
    fid=f["frame_id"]
    targets={t["target_id"]:t for t in f["targets"]}
    check(row["frame_id"]==fid and 0<len(row["attempts"])<=12,"additional attempts")
    seen=set()
    for n,a in enumerate(row["attempts"],1):
        check(n==a["number"],"attempt number")
        if a["mode"] in ("precheck","selection"):
            check(len(row["attempts"])==1 and not a["rendered"] and not a["passed"] and
                  a["route"]=="hold" and not a["targets"],"no source")
            continue
        check(len(a["targets"])==1,"additional target")
        e=a["targets"][0]
        m=allowed[e["material_sha256"]]
        target=targets[e["target_id"]]
        key=target["target_id"],m["sha256"],a["mode"]
        check(target["usable"] and m["shape"]==target["shape"] and e["material"]==m["material"] and
              key not in seen,"additional material")
        seen.add(key)
        edited=e["reason"]=="rendered"
        if outer:
            check(a["mode"]=="outer","outer mode")
            g=measures[target["target_id"]]
            p=a["source_confirmation"]
            check(g["box"]==a["measured_source"] and .35<=p["conf"]<=1 and
                  p["pad"] in (.35,1.5,None) and iou(p["box"],g["box"])>=.5 and
                  abs(p["iou"]-iou(p["box"],g["box"]))<1e-5,"original confirmation")
        else:
            check(a["mode"] in ("legacy","refit","relight"),"supplementary mode")
        reason,route=evidence(a,f,[(target,m)] if edited else [],row["token"],True)
        if outer and edited and reason=="ok" and iou(a["objects"][0]["bbox"],target["box"])<.5:
            reason,route="raw_overlap","hold"
        if symbols and reason=="ok":
            from tsr_p1_symbol_retry import identity_test, confirmed
            rec=dict(frame=f,**{k:a[k] for k in ("image","image_sha256","quality","objects")})
            check(identity_test(rec,symbols)==[a["symbol"]] and a["postcheck"]==content(rec),"symbol retry evidence")
            if a["postcheck"]["reasons"] or not confirmed(a["symbol"]):
                reason,route="symbol_screen","hold"
        check(reason==a["reason"] and route==a["route"] and a["passed"]==(route=="passed")
              and (not a["passed"] or n==len(row["attempts"])),"additional gate")
    last=row["attempts"][-1]
    check(row["reason"]==last["reason"] and row["route"]==last["route"] and
          (row["status"]=="passed")==last["passed"]==("record" in row),"additional terminal")
    if last["passed"]:
        expected=dict(frame=f,**{k:last[k] for k in ("image","image_sha256","objects","quality")})
        check(encode(row["record"])==encode(expected),"additional winner")


def verify_jpegs(results):
    seen=set()
    for row in results:
        for a in row["attempts"]:
            if "image" not in a:
                continue
            p=Path(a["image"])
            if p in seen:
                continue
            check(not p.is_symlink() and p.resolve()==p and p.parent==ROOT/"attempts"/row["frame_id"]/row["token"]
                  and digest(p.read_bytes())==a["image_sha256"],"changed trial")
            seen.add(p)
    return len(seen)


def combined():
    first=audit(ROOT)
    check(first["ok"],"primary audit")
    old=baseline()
    data=aggregate()
    main,extra,rows,winners,checks,ids,reasons,used,tracks,selection=data
    pools,assets=load_forms()
    allowed={m["sha256"]:m for mat in pools.values() for m in mat}
    geom=read("relocated.json")
    check(read(FOLDER/"job.json")["inputs"]==digest(Path("relocated.json").read_bytes()),"geometry drift")
    check(set(extra)=={v["frame_id"] for v in geom.values()},"missing extra")
    additions={}
    for fid,r in extra.items():
        f=input_frame(old[fid]["frame"],geom)
        verify_round(r,f,allowed,True,geom)
        if r["status"]=="passed":
            additions[fid]=(r,selection[fid])
    plan=read(QDIR/"plan.json")
    check(plan["earlier"]==ids and plan["used"]==used and plan["cap"]==CAP and
          plan["jobs"]==retryable(data),"quota plan")
    balanced=lookup(QDIR,SECOND) if plan["jobs"] else {}
    check(list(balanced)==plan["jobs"],"rebalance order")
    previously=set(ids)
    occupied={tracks[o["target_id"]]["track_id"] for fid in ids for o in winners[fid]["objects"]}
    tally=Counter(used)
    for fid,r in balanced.items():
        before=winners[fid]
        obj=before["objects"][0]
        tid=obj["target_id"]
        track=tracks[tid]["track_id"]
        if not r["attempts"]:
            check(track in occupied and not r["chosen"] and r["reason"]=="track_duplicate","unexpected skip")
            continue
        check(track not in occupied,"track already assigned")
        verify_round(r,before["frame"],allowed,False)
        for a in r["attempts"]:
            for e in a["targets"]:
                check(e["target_id"]==tid and e["material"]!=obj["material"] and tally[e["material"]]<CAP,
                      "invalid material substitution")
        if r["status"]=="passed":
            check(r["chosen"]==(not r["screen"]["reasons"]),"unexpected rebalance decision")
        if r["chosen"]:
            check(r["status"]=="passed" and fid not in previously,"replaced accepted frame")
            record=r["record"]
            check(content(record)==r["screen"],"content screen drift")
            selected=record["objects"][0]
            check(selected["target_id"]==tid,"different target")
            occupied.add(track)
            tally[selected["material"]]+=1
            ids.append(fid)
            rows[fid]=r
            winners[fid]=record
            checks[fid]=r["screen"]
            reasons[fid]="selected"
            additions[fid]=(r,selection[fid])
    check(max(tally.values())<=CAP and len(ids)==len(set(ids)),"cap or duplicate")
    check(set(ids).isdisjoint(read("suppress-samples.json")),"blind release")
    check(len(occupied)==sum(tally.values()),"track count")
    all_rows=list(main.values())+list(extra.values())+list(balanced.values())
    attempts=[a for r in all_rows for a in r["attempts"]]
    passed={f for f,r in rows.items() if r["status"]=="passed"}
    check(passed==set(winners),"winning set")
    report=dict(primary=first,extra=len(extra),extra_success=sum(r["status"]=="passed" for r in extra.values()),
        balanced=len(balanced),balanced_selected=len(ids)-len(previously),material_cap=CAP,
        decisions=Counter(reasons.values()),image_files=verify_jpegs(all_rows),
        attempts=len(attempts),jpeg_attempts=sum(a["rendered"] for a in attempts),
        modes=Counter(a["mode"] for a in attempts),
        additional_qc=Counter(a["reason"] for a in attempts if a["reason"] in ("broken_band","bright_halo",
        "structure_mismatch","texture_loss","severe_deformation","almost_unchanged")),
        delivered=len(ids),distinct_tracks=len(occupied),unique_frames=len(rows),model_passed=len(winners),
        assets=dict(tally),evidence=replay_notes())
    return dict(old=old,rows=rows,main=main,extra=extra,balanced=balanced,selection=selection,
                winners=winners,checks=checks,ids=ids,decisions=reasons,tracks=tracks,additions=additions,report=report)
