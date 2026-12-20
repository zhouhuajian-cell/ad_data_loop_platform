"""Resumable Clip evidence worker. Release the GPU between bounded batches."""
import fcntl
import json
import os
import sys
import time
import traceback
import zlib
from pathlib import Path

import clip_flow as flow
import clip_evidence as evidence
import clip_refresh as refresh
import clip_static_obstacle_worker as static_obstacles
import clip_xml_objects

_detector = None
_verifier = None


def detect(rows):
    global _detector
    detector=_detector
    if detector is None:
        detector=evidence.Detector(batch=24)
        _detector=detector
    static_model=None
    static_names=None
    try:
        static_model,static_names=static_obstacles.load_static_model()
    except Exception:
        traceback.print_exc()
    road=None

    def run(paths):
        try:
            return detector.run(paths)
        except RuntimeError as exc:
            if detector.batch<=12 or "out of memory" not in str(exc).lower():raise
            import torch
            torch.cuda.empty_cache()
            detector.batch=12
            return detector.run(paths)

    def publish(row,source,result):
        nonlocal road
        flow.validate_source_revision(source)
        result["source_lineage"]=dict(video=source.get("video_id"),original_video=source.get("original_video_id"),
             source_revision=source.get("source_revision"),mapping=source.get("source_mapping"),
             original_frame_count=source.get("original_frame_count"),source_frame_indices=source.get("source_frame_indices"),
             original_frame_aliases=source.get("original_frame_aliases"))
        proposed=json.loads(row["tags"])
        summary=evidence.summarize(result,proposed)
        if any(x["label"] in ("行人","两轮车") for x in summary["motion_candidates"]):
            if road is None:road=evidence.RoadVerifier()
            summary=evidence.summarize(result,proposed,road)
        if static_model is not None:
            try:
                observations,raw_count,yolo_seconds=static_obstacles.predict_clip(static_model,static_names,result["frames"])
                summary=static_obstacles.merge_into_summary(summary,observations,raw_count=raw_count,yolo_seconds=yolo_seconds)
            except Exception:
                traceback.print_exc()
        if source.get("sensor_root"):
            try:
                xml_evidence=clip_xml_objects.evidence(source,detection_frames=result["frames"])
                summary=clip_xml_objects.merge_into_summary(summary,xml_evidence)
            except Exception:
                traceback.print_exc()
        if not refresh.stage(row["id"],row["src_hash"],result,summary):
            flow.write_evidence(row["id"],row["src_hash"],result,summary)
        print(row["id"],summary["confirmed"],flush=True)

    def process(group):
        paths=[path for _,_,source_paths in group for path in source_paths]
        try:
            combined=run(paths)
        except Exception:
            for row,source,source_paths in group:
                try:publish(row,source,run(source_paths))
                except Exception:fail(row["id"],"state",row["src_hash"])
            return
        start=0
        for row,source,source_paths in group:
            end=start+len(source_paths)
            frames=combined["frames"][start:end]
            for i,frame in enumerate(frames):frame["index"]=i
            try:publish(row,source,dict(policy=combined["policy"],models=combined["models"],frames=frames))
            except Exception:fail(row["id"],"state",row["src_hash"])
            start=end

    try:
        group=[]
        size=0
        for row in rows:
            try:
                with flow.db() as c:source=flow.source(c,row["id"])
                flow.validate_source_revision(source)
                paths=source.get("frame_paths") or []
                if not paths:raise ValueError("Clip 没有帧")
            except Exception:
                fail(row["id"],"state",row["src_hash"])
                continue
            if group and size+len(paths)>96:
                process(group)
                group=[]
                size=0
            group.append((row,source,paths))
            size+=len(paths)
        if group:process(group)
    finally:
        pass


def context(rows):
    from concurrent.futures import ThreadPoolExecutor
    global _verifier
    verifier=_verifier
    road=None
    geometry_workers=ThreadPoolExecutor(max_workers=12)

    def model():
        nonlocal verifier
        if verifier is None:
            verifier=evidence.ContextVerifier()
            verifier.segmenter=road
            globals()["_verifier"]=verifier
        return verifier

    def publish(entry,result_data):
        nonlocal road
        row,source_item,staged,record,source,reused=entry
        result,frames_cache,mask_cache=result_data
        flow.validate_source_revision(source_item)
        if staged:
            summary=json.loads(zlib.decompress(record[0]))["summary"]
            geometry=dict(policy="clip-context-geometry-shadow-v1",verification_policy="context-geometry-proof-v1",proposals={},observations=[],verified={},proof={})
            if len(evidence.distinct_frames(source["frames"]))>=5:
                if verifier is not None and verifier.segmenter is not None:road=verifier.segmenter
                if road is None:road=evidence.RoadVerifier()
                if verifier is not None:verifier.segmenter=road
                geometry=evidence.inspect_context(road,source,result,summary["confirmed"],
                            frames_cache,mask_cache,geometry_workers)
            result["geometry"]=geometry
            evidence.merge_context_geometry(result,geometry,summary)
            if source_item.get('sensor_root'):
                try:
                    import clip_lidar_events
                    result['lidar_events']=clip_lidar_events.analyze(source_item,source)
                except Exception as exc:
                    result['lidar_events']=dict(policy='lidar-vision-event-candidates-v3',state='error',error=str(exc)[:300],events=[])
            refresh.publish(row["id"],row["src_hash"],record[0],result)
        else:
            flow.write_context(row["id"],row["src_hash"],result)
        print(row["id"],"reused" if reused else "inferred",result["candidate"],flush=True)

    def process(group):
        fresh=[entry for entry in group if entry[5] is None]
        computed={}
        prefetched={}
        for entry in group:
            if entry[5] is None:continue
            frames=evidence.distinct_frames(entry[4]["frames"])
            if len(frames)<5:continue
            sample=[frames[round(i*(len(frames)-1)/4)] for i in range(5)]
            prefetched[entry[0]["id"]]={f["index"]:geometry_workers.submit(evidence.read_matching_frame,f) for f in sample}
        if fresh:
            try:
                results=model().run_many([entry[4] for entry in fresh])
                computed.update((entry[0]["id"],result) for entry,result in zip(fresh,results))
            except Exception:
                for entry in fresh:
                    row=entry[0]
                    try:computed[row["id"]]=model().run_many([entry[4]])[0]
                    except Exception:fail(row["id"],"context_state",row["src_hash"])
        for entry in group:
            row=entry[0]
            try:
                if entry[5] is not None:
                    cached={i:f.result() for i,f in prefetched.get(row["id"],{}).items()}
                    result=(entry[5],cached,{})
                else:
                    result=computed.get(row["id"])
                if result is not None:publish(entry,result)
            except Exception:fail(row["id"],"context_state",row["src_hash"])

    try:
        group=[]
        for row in rows:
            try:
                with flow.db() as c:
                    source_item=flow.source(c,row["id"])
                    staged=refresh.pending(c,row["id"],row["src_hash"])
                    record=staged or c.execute("SELECT evidence FROM evidence_records WHERE id=? AND source_hash=?",
                              (row["id"],row["src_hash"])).fetchone()
                    if not record:raise ValueError("检测证据不存在或已失效")
                    cache=c.execute("SELECT context FROM evidence_records WHERE id=? AND source_hash=? AND evidence=? AND context IS NOT NULL",
                                    (row["id"],row["src_hash"],record[0])).fetchone()
                flow.validate_source_revision(source_item)
                source=json.loads(zlib.decompress(record[0]))["detection"]
                reused=None
                if staged and cache:
                    prior=json.loads(zlib.decompress(cache[0]))
                    if prior.get("policy")=="clip-context-dual-embedding-v2" and len(prior.get("runs",[]))==2:
                        reused=prior
                group.append((row,source_item,staged,record,source,reused))
            except Exception:
                fail(row["id"],"context_state",row["src_hash"])
                continue
            if len(group)>=4:
                process(group)
                group=[]
        if group:process(group)
    finally:
        geometry_workers.shutdown(wait=True)
        if verifier is not None:verifier.close()


def fail(uid, column, source_hash):
    error = traceback.format_exc()
    print(error, flush=True)
    with flow.db() as c:
        c.execute(f"UPDATE evidence_queue SET {column}='failed',error=?,updated=? WHERE id=? AND {column}='running' AND EXISTS (SELECT 1 FROM clips WHERE id=evidence_queue.id AND active=1 AND src_hash=?)",
                  (error[-1800:], time.time(), uid,source_hash))


def main(role):
    if flow.evidence_paused():
        return
    column = "state" if role == "detect" else "context_state"
    pending = "queued" if role == "detect" else "waiting"
    with open(flow.ROOT / (role + ".lock"), "a") as own:
        try:
            fcntl.flock(own, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return
        with open("/data/render_hybrid/.objtask.lock", "a") as gpu:
            # Wait for the shared GPU lock instead of returning immediately. With both
            # supervisors polling, a non-blocking context worker could otherwise be
            # starved by detect and never publish its merged static obstacles.
            fcntl.flock(gpu, fcntl.LOCK_EX)
            if flow.evidence_paused():
                return
            flow.init()
            with flow.db() as c:
                refresh.init(c)
                c.execute("BEGIN IMMEDIATE")
                c.execute(f"UPDATE evidence_queue SET {column}=? WHERE {column}='running'", (pending,))
                extra = "" if role == "detect" else " AND e.state='done'"
                project_filter=flow.ROOT / 'evidence.project'
                project=project_filter.read_text(encoding='utf8').strip() if project_filter.exists() else ''
                project_args=[]
                if project:
                    extra += ' AND c.project=?'
                    project_args.append(project)
                extra += ' AND c.project NOT IN (SELECT project FROM clip_task_controls WHERE paused=1)'
                if role=="detect":
                    backlog=c.execute("SELECT count(*) FROM evidence_queue WHERE state='done' AND context_state IN ('waiting','running')").fetchone()[0]
                    if backlog>512 and not project:extra+=" AND e.priority=0"
                rows = list(c.execute(f"""SELECT id,tags,src_hash,n FROM (
                    SELECT c.id,c.tags,c.src_hash,c.n,e.priority,e.updated,
                           row_number() OVER(PARTITION BY c.project,e.priority ORDER BY c.n,e.updated) AS fair_rank
                    FROM evidence_queue e JOIN clips c USING(id)
                    WHERE c.active=1 AND e.{column}=? {extra})
                    ORDER BY priority,fair_rank,n,updated LIMIT ?""", (pending, *project_args, 64)))
                if role=="detect":
                    bounded=[]
                    frames=0
                    for row in rows:
                        if bounded and frames+row["n"]>960:break
                        bounded.append(row)
                        frames+=row["n"]
                    rows=bounded
                c.executemany(f"UPDATE evidence_queue SET {column}='running',updated=? WHERE id=?",
                              [(time.time(), row["id"]) for row in rows])
            if rows:
                try:
                    (detect if role == "detect" else context)(rows)
                except Exception:
                    for row in rows:
                        with flow.db() as c:
                            state = c.execute(f"SELECT {column} FROM evidence_queue WHERE id=?", (row["id"],)).fetchone()
                        if state and state[0] == "running":
                            fail(row["id"], column,row["src_hash"])


if __name__ == "__main__":
    main(sys.argv[1])
