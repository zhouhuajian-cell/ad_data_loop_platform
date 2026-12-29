"""Conserve all submitted frames, export the eligible subset and verify on disk."""
import argparse
import base64
from collections import Counter
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sys

import cv2
import numpy as np

from tsr_p0_scan import atomic, read, digest
from tsr_p0_queue import Queue
from tsr_p0_report import summarize, write_html
from tsr_p0_package import build_package, readback


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def identity(record):
    return hashlib.sha256(json.dumps(record, sort_keys=True, ensure_ascii=False,
                                      allow_nan=False,separators=(",",":")).encode()).hexdigest()


def check_record(frame,record,material,root):
    check(record["frame"]==frame, "unbound frame")
    file=Path(record["image"])
    check((root/"attempts"/frame["frame_id"]) in file.resolve().parents,"foreign attempt")
    check(digest(file.read_bytes())==record["image_sha256"],"output changed")
    check(record["quality"]["passed"] and record["quality"]["rc10m"],"unqualified result")
    for obj in record["objects"]:
        rc=obj["rc10m_check"]
        check(rc["matched"] and rc["confidence"]>=record["quality"]["cut"] and rc["iou"]>=.5,"RC10M evidence")
        check(not obj.get("square_qc",{}).get("defects"),"defect hint")
        asset=material[obj["material_sha256"]]
        check(obj["material"]==asset["material"] and asset["shape"]==obj["shape"] and
              asset["class"]==obj["class"] and asset["semantic_verified"]==obj["semantic_verified"],
              "material substitution")
        check(digest(Path(asset["path"]).read_bytes())==asset["sha256"], "material changed")


def samples(records, exclude, count=8):
    chosen=[]
    for r in sorted(records,key=lambda r:(-len(r["objects"]),r["frame"]["frame_id"])):
        frame=r["frame"]
        if frame["sha256"] in exclude:
            continue
        marker=(r["objects"][0]["material"],len(r["objects"]))
        if any(tag==marker for tag,_ in chosen):
            continue
        chosen.append((marker,r))
        if len(chosen)>=count:
            break
    out=[]
    for n,(_,r) in enumerate(chosen):
        obj=max(r["objects"], key=lambda o:o["bbox"][2]-o["bbox"][0])
        x,y,u,v=obj["bbox"]
        w=max(96,3*max(u-x,v-y))
        h=round(w*9/16)
        cx,cy=(x+u)//2,(y+v)//2
        def crop(file,sha):
            data=Path(file).read_bytes()
            check(digest(data)==sha,"preview source")
            image=cv2.imdecode(np.frombuffer(data,np.uint8),1)
            a=max(0,min(cx-w//2,image.shape[1]-w))
            b=max(0,min(cy-h//2,image.shape[0]-h))
            pixels=image[b:b+h,a:a+w]
            ok,buf=cv2.imencode(".jpg",cv2.resize(pixels,(576,324),interpolation=cv2.INTER_CUBIC),
                                [cv2.IMWRITE_JPEG_QUALITY,94])
            check(ok,"preview JPEG")
            return "data:image/jpeg;base64,"+base64.b64encode(buf).decode()
        out.append(dict(id="样本 %02d"%(n+1),before=crop(r["frame"]["path"],r["frame"]["sha256"]),
                        after=crop(r["image"],r["image_sha256"]),
                        note="局部放大 · "+obj["material"]+" · 本帧替换 %d 个目标 · RC10M %.3f"%(
                            len(r["objects"]),obj["rc10m_check"]["confidence"])))
    return out


def finalize(root, page, truth_file=None, exclude=None):
    root=root.resolve()
    job=read(root/"job.json")
    job_id=job["job_id"]
    check(root.name==job_id,"job path")
    pool=root/"pools"/(job["pool_id"]+".json")
    check(digest(pool.read_bytes())==job["pool_sha256"],"source pool drift")
    manifest=read(pool)
    frames={f["frame_id"]:f for f in manifest["frames"]}
    materials=read(root/"materials.json")
    check(digest(json.dumps(materials,sort_keys=True).encode())==job["material_digest"],"material drift")
    assets={m["sha256"]:m for pool in materials.values() for m in pool}
    check((root/"queue.db").is_file(),"missing queue")
    with closing(Queue(root/"queue.db")) as queue:
        stats=queue.stats(job_id)
        results=queue.results(job_id)
    check(not stats["pending"] and not stats["running"],"jobs still running")
    check(not stats["failed"],"unresolved infrastructure error")
    check(len(results)==len(frames)==job["candidates"] and
          {r["frame_id"] for r in results}==frames.keys(),"coverage")
    records=[]
    stages=Counter()
    routes=Counter()
    residual=[]
    trace=[]
    for seq,r in enumerate(results):
        fid=r["frame_id"]
        frame=frames[fid]
        attempts=r["attempts"]
        check(r["batch_id"]==seq//job["batch_size"]+1 and attempts,"incomplete history")
        check(all(not a["passed"] for a in attempts[:-1]),"overwrote successful trial")
        check((r["status"]=="passed")==attempts[-1]["passed"],"terminal mismatch")
        check(len(attempts)<=8,"unbounded attempts")
        for index,a in enumerate(attempts,1):
            check(a["number"]==index,"attempt order")
            routes[a["route"]]+=1
            stages["attempts"]+=1
            if a["rendered"]:
                stages["jpeg_attempts"]+=1
            if a.get("quality"):
                stages["pixel_survived"]+=1
            stages["qc3_checked"]+=a.get("squares",{}).get("qc3_checked",0)
            stages["qc3_hits"]+=a.get("squares",{}).get("qc3_hits",0)
            stages["qc3_unavailable"]+=a.get("squares",{}).get("qc3_unavailable",0)
        stages["first_pass"]+=attempts[0]["passed"]
        stages["multi_input"]+=sum(t["usable"] for t in frame["targets"])>1
        passed=r["status"]=="passed"
        if passed:
            last=attempts[-1]
            rec=r["record"]
            check(all(last[k]==rec[k] for k in ("objects","image_sha256","image","quality")),"winner mismatch")
            check(all(q["status"]=="passed" for q in last["records"]) and
                  len(last["records"])==len(rec["objects"]),"unverified target")
            check_record(frame,rec,assets,root)
            records.append(dict(rec,batch_id=r['batch_id']))
            stages["edits"]+=len(rec["objects"])
            stages["multi_pass"]+=len(rec["objects"])>1
        else:
            residual.append(dict(frame_id=fid,reason=r["reason"],route=r["route"],tries=len(attempts)))
        trace.append(dict(frame_id=fid,batch_id=r["batch_id"],status=r["status"],
                          initial=attempts[0]["reason"],final=r["reason"],route=r["route"],
                          tries=len(attempts),ledger_sha256=identity(r)))
    check(records,"no eligible frames")
    sys.path.append("/opt/ue5_synth/tools")
    from tsr_p0_routes import consume_attempts
    replay=consume_attempts(results)
    check(replay["passed"]==len(records) and replay["attempts"]==stages["attempts"],"route ledger")
    atomic(root/"rework-audit.json",replay)
    replay.pop("audit")
    mode="formal" if truth_file else "prelabel"
    if truth_file:
        from tsr_p0_truth import ROOT, _parse, _bytes
        check(job["country"]=="DE" and digest(truth_file.read_bytes())==job["snapshot"],"unbound truth")
        truth=read(truth_file)["truth"]
        for r in records:
            f=r["frame"]
            t=truth[f["frame_id"]]
            xml=ROOT/t["source"]
            check(str(xml.with_suffix(".jpg"))==f["path"],"source path")
            labels,_=_parse(_bytes(ROOT,xml,t["xml_sha256"]),f["frame_id"])
            check(t["objects"]==labels,"truth drift")
            check(all(o["material_sha256"]=="08e5405f36e15ebbb898e7783c7f3f59eb4693f9032171cad39783a90ae3c610"
                      and o["class"]=="speed_limit_70" for o in r["objects"]),"semantic guard")
    else:
        truth=None
        try:
            build_package(records[:1],root/"negative-check","formal",None)
        except ValueError as e:
            if "missing trusted" not in str(e):
                raise
        else:
            raise ValueError("missing truth accepted")
    dest=root/"packages"
    receipt_path=root/"receipt.json"
    binding=identity(dict(job=job,mode=mode,trace=trace))
    if receipt_path.is_file():
        receipt=read(receipt_path)
        check(receipt["binding"]==binding,"receipt drift")
        package=dest/receipt["package_name"]
    else:
        try:
            package=build_package(records,dest,mode,truth)
        except FileExistsError as exc:
            package=Path(str(exc))
            check(package.parent==dest,"destination conflict")
        receipt=dict(binding=binding,package_name=package.name,mode=mode,job_id=job_id)
    m=readback(package)
    check(m["country"]==job["country"] and m["mode"]==mode and
          [r["image_sha256"] for r in records]==[f["image_sha256"] for f in m["frames"]],"package drift")
    check(m["frame_count"]==len(records) and len(records)+len(residual)==job["candidates"],"lost frames")
    atomic(receipt_path,receipt)
    atomic(root/"frame-trace.json",trace)
    atomic(root/"terminal-rejects.json",residual)
    done=read(root/"job.json")
    done.update(state="done",controls=False)
    delivery=dict(mode=mode,count=len(records),readback=True,package_name=package.name,
                  training_eligible=m["training_eligible"],
                  blockers=[] if truth else ["缺同帧完整原始真值及独立语义确认，预标注不可直接训练"])
    report=summarize(done,results,stats,delivery,samples(records,exclude) if exclude is not None else [])
    report["evidence"]=dict(steps=stages,routes=routes,source_pool=job["pool_id"],
                            mining=job.get("stages",{}),rework=replay,
                            labels=m["object_count"],auto_qc_rate=len(records)/job["candidates"],
                            readback_rate=m["frame_count"]/len(records))
    check(report["counts"]["recovered"]+stages["first_pass"]==len(records),"recovery mismatch")
    check(report["counts"]["recovered"]==replay["rework_success"],"recovered reconciliation")
    atomic(root/"summary.json",report)
    write_html(report,page,root/"report.html")
    print(json.dumps({k:v for k,v in report.items() if k not in ("batches","samples")},ensure_ascii=False))
    return package


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("--truth-input",type=Path)
    ap.add_argument("--exclude-samples",type=Path)
    ap.add_argument("--page",type=Path,required=True)
    a=ap.parse_args()
    exclude=set(read(a.exclude_samples)) if a.exclude_samples else None
    finalize(a.root,a.page,a.truth_input,exclude)
