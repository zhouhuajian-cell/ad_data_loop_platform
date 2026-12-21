"""Monitor RU-only fusion, retry recoverable work, and prepare the release audit.

The supervisor deliberately leaves the project filter in place until the audit
has been reviewed. Historical jobs cannot enter the GPU queue during validation.
"""
import argparse
import collections
import json
import os
import time
import traceback
import zlib
from pathlib import Path

import clip_flow as flow
import clip_refresh as refresh
import clip_lidar_events as lidar
import clip_ru_fusion_audit as audit

PROJECT="RU_compensate_2026"
POLICY="clip-context-sensor-fusion-v9"


def write_status(output,**values):
    values["updated"]=time.time()
    tmp=output/"status.next.json"
    tmp.write_text(json.dumps(values,ensure_ascii=False,indent=2),encoding="utf8")
    tmp.replace(output/"status.json")


def snapshot():
    with flow.db() as c:
        rows=list(c.execute("""SELECT c.id,c.name,q.state,q.context_state,q.error,q.updated
          FROM clips c JOIN evidence_queue q USING(id)
          WHERE c.active=1 AND c.project=?""",(PROJECT,)))
    return rows


def replay(uid):
    with flow.db() as c:
        row=c.execute("""SELECT e.* FROM evidence_records e JOIN clips c USING(id)
          JOIN clip_refresh r USING(id) WHERE c.id=? AND c.active=1 AND c.src_hash=e.source_hash
          AND c.src_hash=r.src AND r.completed IS NOT NULL""",(uid,)).fetchone()
        if not row:raise ValueError("source/evidence changed")
        revision=flow.evidence_revision(row)
        source=flow.source(c,uid)
    data=json.loads(zlib.decompress(row["evidence"]))
    context=json.loads(zlib.decompress(row["context"]))
    if context.get("context_fusion_policy")==POLICY and context.get("adjudication_policy")=="clip-evidence-adjudication-v1":return False
    previous=context.get("lidar_events") or {}
    if previous.get("policy")!=lidar.POLICY or previous.get("source_frame_count")!=len(data["detection"]["frames"]):
        context["lidar_events"]=lidar.analyze(source,data["detection"],data["summary"])
    refresh.publish(uid,row["source_hash"],row["evidence"],context,completed_revision=revision)
    return True


def run(output):
    output.mkdir(parents=True,exist_ok=True)
    retries=collections.Counter()
    previous=None
    if (output/"status.json").exists():
        old=json.loads((output/"status.json").read_text(encoding="utf8"))
        retries.update(old.get("retries",{}))
    while True:
        rows=snapshot()
        states=collections.Counter((row["state"],row["context_state"]) for row in rows)
        completed=states[("done","done")]
        failed=[row for row in rows if row["state"]=="failed" or row["context_state"]=="failed"]
        counts={f"{k[0]}/{k[1]}":v for k,v in states.items()}
        write_status(output,phase="processing",total=len(rows),completed=completed,states=counts,retries=dict(retries),
                     failures=[dict(id=r["id"],name=r["name"],error=r["error"]) for r in failed])
        if flow.evidence_paused():
            time.sleep(30);continue
        if len(rows)!=740:
            raise ValueError(f"RU project count changed: {len(rows)}")
        for row in failed:
            if retries[row["id"]]>=2 or time.time()-row["updated"]<45:continue
            with flow.db() as c:
                if row["state"]=="failed":
                    c.execute("UPDATE evidence_queue SET state='queued',context_state='waiting',error='',updated=? WHERE id=? AND state='failed'",(time.time(),row["id"]))
                else:
                    c.execute("UPDATE evidence_queue SET context_state='waiting',error='',updated=? WHERE id=? AND state='done' AND context_state='failed'",(time.time(),row["id"]))
            retries[row["id"]]+=1
        if completed==len(rows):break
        if failed and completed+len(failed)==len(rows) and all(retries[r["id"]]>=2 for r in failed):
            write_status(output,phase="failed",total=len(rows),completed=completed,states=counts,retries=dict(retries),
                         failures=[dict(id=r["id"],name=r["name"],error=r["error"]) for r in failed])
            return
        if counts!=previous:
            print(time.strftime("%F %T"),counts,flush=True);previous=counts
        time.sleep(20)
    # Replay only the affected context records from the earlier micro-batches.
    # Their source frames and stored detector evidence are retained and rechecked.
    with flow.db() as c:
        older=[row["id"] for row in c.execute("""SELECT e.id,e.context FROM evidence_records e JOIN clips c USING(id)
            WHERE c.project=? AND c.active=1""",(PROJECT,))
            if (lambda ctx:ctx.get("context_fusion_policy")!=POLICY or ctx.get("adjudication_policy")!="clip-evidence-adjudication-v1")(json.loads(zlib.decompress(row["context"])))]
    from concurrent.futures import ThreadPoolExecutor, as_completed
    def replay_retry(uid):
        while flow.evidence_paused():time.sleep(30)
        for attempt in range(3):
            try:
                replay(uid)
                return
            except Exception:
                traceback.print_exc()
                if attempt==2:raise
                time.sleep(3)
    done=0
    with ThreadPoolExecutor(max_workers=4) as pool:
        for future in as_completed([pool.submit(replay_retry,uid) for uid in older]):
            future.result()
            done+=1
            write_status(output,phase="context_replay",total=740,completed=740,replay_total=len(older),replay_done=done,retries=dict(retries))
    write_status(output,phase="audit",total=740,completed=740,replay_total=len(older),replay_done=done,retries=dict(retries))
    report=audit.inspect(PROJECT,output/"audit")
    write_status(output,phase="audit_ready",total=740,completed=740,replay_total=len(older),replay_done=done,
                 retries=dict(retries),structural_errors=len(report["errors"]),coverage=report["coverage"])
    print("audit ready; historical project filter remains active",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    try:run(args.output)
    except Exception as exc:
        traceback.print_exc()
        write_status(args.output,phase="supervisor_error",error=str(exc))
        raise
