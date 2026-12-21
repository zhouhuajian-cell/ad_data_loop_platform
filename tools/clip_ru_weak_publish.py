"""Publish RU-only weak visual/trajectory evidence; preserve confirmed labels."""
import argparse,json,zlib,subprocess
from collections import defaultdict,Counter
from pathlib import Path
import clip_flow as flow
import clip_refresh as refresh
from clip_weak_evidence import record,trajectory_candidates,camera_candidates

PROJECT="RU_compensate_2026"

def read(p):
    return json.loads(p.read_text(encoding="utf-8-sig"))

def run(root):
    for svc in ("clip-evidence-detect","clip-evidence-context"):
        if subprocess.run(["systemctl","is-active","--quiet",svc]).returncode==0:
            raise RuntimeError("worker active")
    audits=defaultdict(lambda:defaultdict(lambda:defaultdict(list)))
    for row in read(root/"geometry-review.json")["uncertain"]:
        proposal=row.get("proposal")
        road_support=row["dim"]=="road_shape" and proposal=="直路" and (row.get("straight",0)>=4 or row.get("pose")) and not row.get("curves")
        junction_support=row["dim"]=="junction" and proposal=="路口" and (
            row.get("cross",0)>=2 and max(row.get("signal",0),row.get("arms",0))>=2 or
            row.get("rail",0)<=3 and row.get("signal",0)>=3 and row.get("arms",0)>=3)
        if road_support or junction_support:
            audits[row["id"]][row["dim"]][proposal].append(row)
    for row in read(root/"lane-review.json")["uncertain"]:
        audits[row["uid"]]["events"]["车辆变道"].append(row)
    for row in read(root/"event-contact-review.json")["negative_uncertain"]:
        audits[row["uid"]]["events"]["车辆超车"].append(row)
    with flow.db() as c:
        ids=[row[0] for row in c.execute("SELECT id FROM clips WHERE active=1 AND project=?",(PROJECT,))]
    if len(ids)!=740:raise ValueError("scope mismatch")
    counts=Counter()
    for uid in ids:
        p=root/"events"/(uid+".json")
        event=read(p)
        for label,items in trajectory_candidates(event.get("risks",[])).items():
            audits[uid]["events"][label].extend(items)
        for label,items in camera_candidates(event.get("assessment",{}).get("camera_tracks",{}).get("risks",[])).items():
            # With aligned native data, a camera-only relative motion does not establish
            # crossing risk by itself. Use it to corroborate native lateral movement.
            if label in audits[uid]["events"]:
                audits[uid]["events"][label].extend(items)
        with flow.db() as c:
            row=c.execute("SELECT e.* FROM evidence_records e JOIN clips c USING(id) WHERE c.id=? AND c.active=1 AND c.project=? AND c.src_hash=e.source_hash",(uid,PROJECT)).fetchone()
        context=json.loads(zlib.decompress(row["context"]))
        if context.get("ru_focus_revision")!="ru-focus-reviewed-v1":raise ValueError(uid)
        confirmed=json.loads(row["confirmed"])
        if context.get("weak_review_policy")=="reviewed-weak-evidence-v2":
            counts["already"]+=1;continue
        previous=context.pop("weak_evidence",{})
        for dim,labels in previous.items():
            context["candidate"][dim]=[x for x in context["candidate"].get(dim,[]) if x not in labels]
        weak={dim:{label:proof for label,proof in labels.items() if label not in confirmed.get(dim,[])}
              for dim,labels in audits[uid].items() if not (dim=="events" and confirmed.get(dim)==["无事件"])}
        weak={dim:labels for dim,labels in weak.items() if labels}
        if not weak and not previous:continue
        if "车辆变道" in weak.get("events",{}) and "直路" not in confirmed.get("road_shape",[]):
            proofs=weak["events"]["车辆变道"]
            # An unconfirmed camera cross-lane review is still evidence; a
            # lateral displacement on a curved road is not necessarily a lane change.
            proofs=[p for p in proofs if p.get("track_id")]
            if proofs:weak["events"]["车辆变道"]=proofs
            else:weak["events"].pop("车辆变道")
        weak={dim:labels for dim,labels in weak.items() if labels}
        context["weak_review_policy"]="reviewed-weak-evidence-v2"
        record(context,weak)
        values=refresh.publish(uid,row["source_hash"],row["evidence"],context,completed_revision=flow.evidence_revision(row))
        if values!=confirmed:raise RuntimeError("confirmed label changed "+uid)
        counts["published"]+=1
        counts.update(weak.keys())
        if counts["published"]%50==0:print(dict(counts),flush=True)
    (root/"weak-status.json").write_text(json.dumps(counts,ensure_ascii=False),encoding="utf8")
    print(dict(counts),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",required=True,type=Path);run(p.parse_args().output)

