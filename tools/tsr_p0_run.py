"""Run a frozen P0 job in an isolated workspace and resume exactly its ledger."""
import argparse
import sys
import os
import time
import traceback
from pathlib import Path
from contextlib import closing
import json
from collections import Counter
from tsr_p0_scan import PLATFORM, atomic, read, digest
from tsr_p0_manifest import freeze_pool, make_frame
from tsr_p0_queue import Queue
from tsr_p0_report import summarize


def snapshot(scan):
    meta=read(scan/"snapshot.json")
    complete=read(scan/"complete.json")
    if complete["snapshot"]!=meta["id"] or complete["done"]!=complete["total"]:
        raise ValueError("scan incomplete")
    frames=[]
    if not complete["parts"]:
        raise ValueError("empty scan")
    from rc10m_loop import BASE
    from rc10m_countries import check_review, rules
    if meta["country"] not in rules()["existing"]:
        raise ValueError("country review required")
    for filename, expected_sha in meta["files"].items():
        if digest(Path(filename).read_bytes())!=expected_sha:
            raise ValueError("upstream snapshot changed")
    for part,sha in sorted(complete["parts"].items()):
        data=(scan/part).read_bytes()
        if digest(data)!=sha:
            raise ValueError("scan part corrupt")
        for row in json.loads(data):
            if row["state"]!="candidate":
                continue
            frame=make_frame(row,meta["country"],meta["source_job"],meta["model"],meta["cut"],False)
            if any(t["source"]!=meta["model"] or t["score"]<meta["cut"] for t in frame["targets"]):
                raise ValueError("detector mismatch")
            stem="rc10m_%s_%06d"%(meta["source_job"][:10],row["index"])
            path=BASE/"jobs"/(stem+".json")
            if path.exists():
                job=read(path)
                if (job["path"]!=frame["path"] or job["sha"]!=frame["sha256"] or
                    job["country"]!=frame["country"] or job["model"]!=frame["model"] or
                    job["cut"]!=frame["cut"] or job["stem"]!=stem or
                    sorted((x["bbox"],x["shape"],x["usable"]) for x in job["dets"])!=
                    sorted((x["box"],x["shape"],x["usable"]) for x in frame["targets"])):
                    raise ValueError("stale prescreen record "+stem)
                check_review(job)
            elif meta["source_job"]=="890de4a3a0d44535826c9caf53492da4":
                raise ValueError("missing RO source "+stem)
            frames.append(frame)
    c=complete["counts"]
    if len(frames)!=c["candidate"]:
        raise ValueError("candidate reconciliation failed")
    info=dict(scanned=complete["total"],excluded=c.get("excluded",0),
              valid=complete["total"]-c.get("excluded",0),
              detected=sum(c.get(k,0) for k in ("candidate","shape","aspect","small")),
              boxes=c["boxes"],source_job=meta["source_job"],country=meta["country"],
              stages=c,snapshot=meta["id"])
    return frames,info


def prepare(root,frames,info,size=100):
    from tsr_p0_engine import catalog
    root.mkdir(parents=True,exist_ok=True)
    path=freeze_pool(frames,root/"pools",verify_files=False)
    pool=read(path)
    if pool["frames"]!=frames:
        raise ValueError("manifest roundtrip changed")
    materials=catalog(info["country"])
    encoded=json.dumps(materials,sort_keys=True).encode()
    job=dict(info,job_id=root.name,controls=True,candidates=len(frames),batch_size=size,
             pool_id=pool["pool_id"],pool_sha256=digest(path.read_bytes()),material_digest=digest(encoded))
    if (root/"job.json").exists() and read(root/"job.json")!=job:
        raise ValueError("immutable job already exists with different inputs")
    if (root/"materials.json").exists() and read(root/"materials.json")!=materials:
        raise ValueError("inconsistent material evidence")
    if not (root/"materials.json").exists():
        atomic(root/"materials.json",materials)
    atomic(root/"job.json",job)
    with closing(Queue(root/"queue.db")) as q:
        added=q.enqueue(root.name,frames,batch_size=size)
        print("inserted",added,"of",len(frames),path.name)
        if not (root/"summary.json").exists():
            progress(root,q,job,"queued")


def progress(root,q,info,state):
    with q.db:
        q.db.execute("BEGIN")
        stats=q.stats(info["job_id"])
        results=q.results(info["job_id"])
    report=summarize(dict(info,state=state),results,stats)
    c=report["counts"]
    if c["done"]+c["queued"]+c["running"]!=info["candidates"]:
        raise ValueError("queue coverage mismatch")
    atomic(root/"summary.json",report)
    print(time.strftime("%T"),state,c["done"],"passed",c["qc_passed"],"attempts",c["attempts"],"recovered",c["recovered"],flush=True)
    return report


def process_job(root,limit=0):
    from tsr_p0_engine import session,process
    info=read(root/"job.json")
    job=info["job_id"]
    if job!=root.name:
        raise ValueError("job binding")
    materials=read(root/"materials.json")
    if digest(json.dumps(materials,sort_keys=True).encode())!=info["material_digest"]:
        raise ValueError("material pool changed")
    path=root/"pools"/(info["pool_id"]+".json")
    if digest(path.read_bytes())!=info["pool_sha256"]:
        raise ValueError("pool drift")
    frames={r["frame_id"]:r for r in read(path)["frames"]}
    with closing(Queue(root/"queue.db")) as q:
        if not q.stats(job)["pending"] and not q.stats(job)["running"]:
            return
        count=errors=0
        owner="runner-%d"%os.getpid()
        while True:
            while q.db.execute("SELECT stopped FROM jobs WHERE job=?",(job,)).fetchone()[0]:
                time.sleep(2)
            with session() as engine:
                progress(root,q,info,"running")
                while True:
                    entry=q.claim(job,owner,lease_seconds=180)
                    if entry is None:
                        break
                    token=entry["token"]
                    try:
                        frame=entry["frame"]
                        if frames[frame["frame_id"]]!=frame:
                            raise ValueError("ledger identity mismatch")
                        folder=root/"attempts"/frame["frame_id"]/token
                        result=process(engine,frame,materials,folder)
                        result.update(batch_id=entry["batch_id"],token=token)
                        if not q.finish(job,token,result):
                            raise RuntimeError("lease lost")
                        errors=0
                    except Exception as exc:
                        traceback.print_exc()
                        q.fail(job,token,str(exc)[:200])
                        errors+=1
                        if errors>=3:
                            progress(root,q,info,"error")
                            raise
                    count+=1
                    if count%25==0 or count<=2:
                        progress(root,q,info,"running")
                    if limit and count>=limit:
                        progress(root,q,info,"paused")
                        return
            del engine
            stats=q.stats(job)
            if stats["pending"]+stats["running"]==0:
                progress(root,q,info,"processed")
                return
            progress(root,q,info,"stopped")
            while q.db.execute("SELECT stopped FROM jobs WHERE job=?",(job,)).fetchone()[0]:
                time.sleep(2)
            if not stats["pending"]:
                time.sleep(5)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("--scan",type=Path)
    ap.add_argument("--truth-input",type=Path)
    ap.add_argument("--prepare-only",action="store_true")
    ap.add_argument("--limit",type=int,default=0)
    args=ap.parse_args()
    sys.path.append(str(PLATFORM))
    root=args.root.resolve()
    if args.scan:
        prepare(root,*snapshot(args.scan))
    elif args.truth_input:
        from tsr_p0_truth import ROOT, _parse, _bytes
        from rc10m_countries import threshold,rules
        raw=args.truth_input.read_bytes()
        document=json.loads(raw)
        frames=document["frames"]
        origin="xml-"+digest(raw)
        for f in frames:
            t=document["truth"][f["sha256"]]
            xml=ROOT/t["source"]
            if f["path"]!=str(xml.with_suffix(".jpg")) or f["country"]!="DE":
                raise ValueError("XML association")
            labels,targets=_parse(_bytes(ROOT,xml,t["xml_sha256"]),f["sha256"])
            _bytes(ROOT,Path(f["path"]),f["sha256"])
            if (labels!=t["objects"] or f["targets"]!=targets or not t["trusted"] or not t["complete"]):
                raise ValueError("truth mismatch")
            f["source_job"]=origin
            f["cut"]=threshold("DE",rules())
            # Include all untouched truth as protected neighbors.
            for existing in labels:
                if not any(existing["bbox"]==t["box"] for t in f["targets"]):
                    f["targets"].append(dict(target_id=digest(json.dumps([f["sha256"],existing["bbox"]]).encode()),
                        box=existing["bbox"],shape=existing["shape"],score=1.0,usable=False))
            for t in f["targets"]:
                t["target_id"]=digest(json.dumps([f["sha256"],t["box"]],separators=(",",":")).encode())
                t["source"]="original_tsr_xml"
        prepare(root,frames,dict(scanned=len(frames),excluded=0,valid=len(frames),detected=len(frames),
                                 boxes=sum(len(f["targets"]) for f in frames),snapshot=digest(raw),
                                 country=frames[0]["country"],source_job=origin),10)
    if not args.prepare_only:
        process_job(root,args.limit)
