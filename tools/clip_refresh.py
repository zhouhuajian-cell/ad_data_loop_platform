"""Atomic Clip refresh. Stage detections separately until both passes succeed."""
import json
import time
import traceback
import zlib

import clip_evidence as evidence
import clip_flow as flow

import clip_ten_rules
VERSION = clip_ten_rules.VERSION


def init(c):
    c.executescript("""
        CREATE TABLE IF NOT EXISTS clip_refresh(
          id TEXT PRIMARY KEY,src TEXT NOT NULL,version TEXT NOT NULL,
          staged BLOB,completed REAL,old_tags TEXT,old_revision TEXT,new_revision TEXT);
        CREATE TABLE IF NOT EXISTS clip_tag_versions(
          id TEXT,revision TEXT,src TEXT,tags TEXT,updated REAL,PRIMARY KEY(id,revision));
    """)


def schedule_new(c,uid,src,priority=0,force=False):
    """Enqueue a new source revision in the same atomic nine-dimensional flow."""
    row=c.execute("SELECT src,version FROM clip_refresh WHERE id=?",(uid,)).fetchone()
    if row and row["src"]==src and not force:return False
    c.execute("INSERT OR REPLACE INTO clip_refresh(id,src,version) VALUES(?,?,?)",(uid,src,VERSION))
    c.execute("INSERT OR REPLACE INTO evidence_queue VALUES(?,?,'queued','waiting',?,'')",(uid,priority,time.time()))
    return True


def schedule(c, ids=None):
    init(c)
    c.execute("BEGIN IMMEDIATE")
    c.execute("CREATE TEMP TABLE targets(id TEXT PRIMARY KEY)")
    if ids is not None:
        c.executemany("INSERT OR IGNORE INTO targets VALUES(?)",[(uid,) for uid in ids])
    else:
        c.execute("INSERT INTO targets SELECT id FROM clips WHERE active=1")
    c.execute("""DELETE FROM targets WHERE EXISTS (SELECT 1 FROM clip_refresh r JOIN clips c USING(id)
                 WHERE r.id=targets.id AND r.src=c.src_hash)""")
    if c.execute("""SELECT 1 FROM targets JOIN evidence_queue USING(id)
                    WHERE state='running' OR context_state='running' LIMIT 1""").fetchone():
        raise ValueError("等待当前判定批次结束再切换")
    count=c.execute("""INSERT OR REPLACE INTO clip_refresh(id,src,version)
        SELECT id,src_hash,? FROM clips JOIN targets USING(id) WHERE active=1""",(VERSION,)).rowcount
    c.execute("""INSERT OR REPLACE INTO evidence_queue
        SELECT c.id,coalesce(q.priority,30),
          'queued',
          'waiting',?,'' FROM clips c JOIN targets USING(id)
          LEFT JOIN evidence_queue q USING(id)
          WHERE c.active=1""",(time.time(),))
    c.execute("DROP TABLE targets")
    return count


def stage(uid,src,detection,summary):
    with flow.db() as c:
        c.execute("BEGIN IMMEDIATE")
        if not c.execute("""SELECT 1 FROM clip_refresh r JOIN clips c USING(id)
                WHERE id=? AND r.src=? AND c.src_hash=r.src AND active=1 AND completed IS NULL""",(uid,src)).fetchone():
            return False
        c.execute("UPDATE clip_refresh SET staged=? WHERE id=?",(flow.pack(dict(detection=detection,summary=summary)),uid))
        c.execute("UPDATE evidence_queue SET state='done',context_state='waiting',updated=?,error='' WHERE id=?",
                  (time.time(),uid))
    return True


def pending(c,uid,src):
    return c.execute("""SELECT coalesce(r.staged,e.evidence) AS payload FROM clip_refresh r
        LEFT JOIN evidence_records e ON e.id=r.id AND e.source_hash=r.src
        WHERE r.id=? AND r.src=? AND r.completed IS NULL""",(uid,src)).fetchone()


def publish(uid,src,payload,context,completed_revision=None):
    stored=json.loads(zlib.decompress(payload))
    detection,summary=stored["detection"],stored["summary"]
    frames=detection["frames"]
    static_marker=summary.get("static_obstacle_observations")
    evidence.refine_event_proof(summary)
    if summary.get("sign_policy")!=evidence.SIGN_POLICY:
        labels,proof=evidence.sign_evidence(frames)
        summary["confirmed"]["traffic_sign"]=labels
        summary["proof"]["traffic_sign"]=proof
        summary["sign_policy"]=evidence.SIGN_POLICY
    with flow.db() as c:
        c.execute("BEGIN IMMEDIATE")
        if completed_revision is None:
            current=pending(c,uid,src)
            state="running"
        else:
            current=c.execute("""SELECT e.evidence AS payload FROM clip_refresh r JOIN evidence_records e USING(id)
                WHERE r.id=? AND r.src=? AND e.source_hash=r.src AND r.completed IS NOT NULL AND r.new_revision=?""",
                (uid,src,completed_revision)).fetchone()
            state="done"
        clip=c.execute("""SELECT c.project,c.tags FROM clips c JOIN evidence_queue q USING(id)
            WHERE c.id=? AND c.active=1 AND c.src_hash=? AND q.state='done' AND q.context_state=?""",
            (uid,src,state)).fetchone()
        if not clip or not current or current["payload"]!=payload:
            raise ValueError("判定期间源或证据版本发生变化")
        item=flow.source(c,uid)
        flow.validate_source_revision(item)
        if not frames or item["frame_paths"]!=[f["path"] for f in frames] or any(
                not f.get("source_sha256") or evidence.frame_version(f["path"])!=f.get("source_version") for f in frames):
            raise ValueError("判定期间源帧版本发生变化")
        prev=c.execute("SELECT * FROM evidence_records WHERE id=? AND source_hash=?",(uid,src)).fetchone()
        if completed_revision is not None and (prev is None or flow.evidence_revision(prev)!=completed_revision):
            raise ValueError("补判期间标签版本发生变化")
        manual=json.loads(zlib.decompress(prev["evidence"]))["summary"].get("manual",{}) if prev else {}
        manual={dim:decision for dim,decision in manual.items() if decision.get("frames") and decision.get("source")!="human_tags"}
        summary["manual"]=manual
        summary["pending"]={}
        old=json.loads(clip["tags"])
        tags={}
        verified={d:list(summary["confirmed"].get(d,[])) for d in evidence.DIMENSIONS}
        if set(context["agreed"].get("scene",[])) & {"隧道","地下停车场"}:
            context["retractions"]=[dict(dim="time",values=verified["time"],reason="封闭空间亮度不代表户外时段")]
            verified["time"]=[]
        for dim,values in context["verified"].items():
            if dim in context["proof"]:
                if dim in ("objects","traffic_sign"):
                    verified[dim]=sorted(set(verified[dim])|set(values))
                    by_label=summary["proof"].setdefault(dim,{})
                    for label,tracks in context["proof"][dim].get("tracks",{}).items():
                        by_label.setdefault(label,[]).extend(tracks)
                    summary["confirmed"][dim]=verified[dim]
                else:
                    verified[dim]=values
        for dim,decision in manual.items():
            verified[dim]=decision["values"]
        if static_marker is not None:
            context["static_obstacle_observations"]=static_marker
        verified,checks=clip_ten_rules.decide(summary,context,verified)
        context["ten_checks"]=checks
        lidar_events=context.get('lidar_events') or {}
        if lidar_events.get('metadata_candidates'):
            import clip_lidar_events as lidar_rules
        for dim,labels in (lidar_events.get('metadata_candidates') or {}).items():
            if dim in manual:continue
            candidates=context.setdefault('candidate',{}).setdefault(dim,[])
            for label in labels:
                method=lidar_rules.metadata_support(dim,label,lidar_events,context,verified)
                if not verified.get(dim) and method:
                    verified[dim]=[label]
                    context.setdefault('verified',{})[dim]=[label]
                    context.setdefault('proof',{})[dim]=dict(
                        method=method,
                        annotation_sources=lidar_events['metadata_sources'],
                        model_policy=context.get('policy'))
                if label not in candidates:candidates.append(label)
        if 'events' not in manual:
            candidates=context.setdefault('candidate',{}).setdefault('events',[])
            for event in lidar_events.get('events',[]):
                if event.get('status')=='observed' and event.get('label') and event['label'] not in candidates:
                    candidates.append(event['label'])
        for dim,check in checks.items():
            if "label" in check:
                context["verified"][dim]=verified[dim]
                context["proof"][dim]=check
        pending_tags={}
        for dim in evidence.DIMENSIONS:
            candidates=set(context["candidate"].get(dim,[])) | set(context["geometry"]["proposals"].get(dim,[]))
            if dim in manual:
                verified[dim]=manual[dim]["values"]
                candidates.clear()
            pending_tags[dim]=sorted((candidates|set(old.get(dim,[])))-set(verified[dim]))
            tags[dim]=sorted(set(verified[dim])|candidates|set(old.get(dim,[])))
        if static_marker is not None:
            # Keep static obstacles in the same context verified/proof standard as every other dim.
            context.setdefault("verified",{})["static_obstacles"]=list(verified.get("static_obstacles",[]))
            context.setdefault("proof",{})["static_obstacles"]=dict(
                method="YOLO-World v2-l open-vocabulary on 8 representative frames (merged in detect)",
                model=static_marker.get("model"),labels=list(static_marker.get("labels") or []),
                observations=list(static_marker.get("observations") or []))
            context["static_obstacle_observations"]=static_marker
        context["refresh_policy"]=VERSION
        context["quality"]=evidence.quality(old,verified,summary,context)
        now=time.time()
        flow.archive_evidence(c,uid)
        c.execute("INSERT OR REPLACE INTO evidence_records VALUES(?,?,?,?,?,?,?,?)",
                  (uid,detection["policy"],src,json.dumps(verified,ensure_ascii=False),
                   json.dumps(pending_tags,ensure_ascii=False),flow.pack(stored),flow.pack(context),now))
        for table,values in (("verified_facet",verified),("review_facet",tags)):
            c.execute("DELETE FROM "+table+" WHERE id=?",(uid,))
            c.executemany("INSERT INTO "+table+" VALUES(?,?,?,?)",
                [(uid,clip["project"],dim,v) for dim in evidence.DIMENSIONS for v in values[dim]])
        # Canonical mode skips publish_verified(); keep the canonical facet copy in
        # sync for every newly published Clip as well.
        c.execute("DELETE FROM facet WHERE id=?",(uid,))
        c.executemany("INSERT OR IGNORE INTO facet VALUES(?,?,?,?)",
            [(uid,clip["project"],dim,v) for dim in evidence.DIMENSIONS for v in verified[dim]])
        flow.publish_final_tags(c,uid,clip["project"],"clip-refresh-v3")
        flow.publish_verified(c,uid,clip["project"],verified)
        c.execute("""UPDATE clips SET judged=1,status=CASE WHEN status='PENDING' THEN 'REVIEW'
                     ELSE status END WHERE id=?""",(uid,))
        revision=flow.evidence_revision(c.execute("SELECT * FROM evidence_records WHERE id=?",(uid,)).fetchone())
        prior=flow.evidence_revision(prev) if prev else None
        c.execute("INSERT OR IGNORE INTO clip_tag_versions VALUES(?,?,?,?,?)",
                  (uid,prior or "legacy:"+src,src,clip["tags"],now))
        c.execute("UPDATE clip_refresh SET staged=NULL,completed=?,old_tags=?,old_revision=?,new_revision=?,version=? WHERE id=?",
                  (now,clip["tags"],prior,revision,VERSION,uid))
        c.execute("UPDATE evidence_queue SET context_state='done',updated=?,error='' WHERE id=?",(now,uid))
        c.execute("UPDATE queue SET state='done',error='' WHERE id=?",(uid,))
        if hasattr(flow,"refresh_quality"):
            flow.refresh_quality(c,uid)
    if static_marker is not None:
        try:
            import clip_static_obstacle_worker as static_obstacles
            static_obstacles.mark_pipeline_done(uid,src,now,revision,static_marker.get("observations") or [],
                                                raw_count=static_marker.get("raw_count",0),
                                                yolo_seconds=static_marker.get("yolo_seconds",0.0))
        except Exception:
            traceback.print_exc()
    return verified
