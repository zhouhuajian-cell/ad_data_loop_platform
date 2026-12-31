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
import perception_pipeline as core
import clip_evidence as evidence
import perception_engine as engine
import clip_refresh as refresh
import clip_static_obstacle_worker as static_obstacles
import clip_xml_objects
from clip_sensor_manifest import has_native_annotations

_detector = None
_verifier = None


def detect(rows):
    global _detector
    detector=_detector
    base_models=[evidence.revision(evidence.COCO_MODEL),evidence.revision(evidence.SIGN_MODEL)]
    static_model,static_names=static_obstacles.load_static_model()
    road=None
    from concurrent.futures import ThreadPoolExecutor
    sensor_pool=ThreadPoolExecutor(max_workers=2)

    def run(paths,cache_paths):
        nonlocal detector
        global _detector
        if detector is None:
            detector=engine.Detector(batch=24)
            _detector=detector
        cache={}
        try:
            return detector.run(paths,cache,cache_paths),cache
        except RuntimeError as exc:
            if detector.batch<=12 or "out of memory" not in str(exc).lower():raise
            import torch
            torch.cuda.empty_cache()
            detector.batch=12
            cache.clear()
            return detector.run(paths,cache,cache_paths),cache

    def static_sample(paths):
        return {paths[i] for i in static_obstacles.sample_positions(len(paths))}

    def publish(row,source,result,frame_cache=None,sensor_future=None):
        nonlocal road
        flow.validate_source_revision(source)
        from perception_pipeline import release_record, OBJECT_MODEL, SIGN_MODEL
        result["perception_release"]=release_record("clip-detect",OBJECT_MODEL,SIGN_MODEL)
        result["source_lineage"]=dict(video=source.get("video_id"),original_video=source.get("original_video_id"),
             source_revision=source.get("source_revision"),mapping=source.get("source_mapping"),
             original_frame_count=source.get("original_frame_count"),source_frame_indices=source.get("source_frame_indices"),
             original_frame_aliases=source.get("original_frame_aliases"))
        from clip_visual_corrections import correct
        correct(result,cache=frame_cache)
        engine.attach_bumps(result["frames"])
        proposed=json.loads(row["tags"])
        summary=engine.summarize(result,proposed)
        if any(x["label"] in ("行人","两轮车") for x in summary["motion_candidates"]):
            if road is None:road=engine.RoadVerifier()
            summary=engine.summarize(result,proposed,road)
        diagnostics={}
        observations,raw_count,yolo_seconds=static_obstacles.predict_clip(static_model,static_names,result["frames"],frame_cache,diagnostics)
        summary=static_obstacles.merge_into_summary(summary,observations,raw_count=raw_count,yolo_seconds=yolo_seconds,diagnostics=diagnostics)
        if has_native_annotations(source):
            try:
                xml_evidence=sensor_future.result() if sensor_future else clip_xml_objects.evidence(source,detection_frames=result["frames"])
                summary=clip_xml_objects.merge_into_summary(summary,xml_evidence)
            except Exception as exc:
                summary["sensor_fusion_error"]=str(exc)[:300]
                traceback.print_exc()
        if not refresh.stage(row["id"],row["src_hash"],result,summary):
            flow.write_evidence(row["id"],row["src_hash"],result,summary)
        print(row["id"],summary["confirmed"],flush=True)

    def reusable_detection(row,paths):
        # Reuse exact raw model outputs only when the model weights and every
        # indexed source version still agree. The dense static pass reads and
        # re-hashes all these frames before the newly fused evidence is staged.
        if len(paths)>static_obstacles.K:
            return None
        with flow.db() as c:
            old=c.execute("SELECT evidence,source_hash FROM evidence_records WHERE id=? AND source_hash=?",
                          (row["id"],row["src_hash"])).fetchone()
        if not old:
            return None
        result=json.loads(zlib.decompress(old["evidence"]))["detection"]
        if (result.get("perception_release") or {}).get("build") != core.release_id():
            return None
        frames=result.get("frames",[])
        expected_models=evidence.detection_models(base_models,evidence.sign_routes(paths))
        if result.get("policy")!=evidence.POLICY or result.get("models")!=expected_models or len(frames)!=len(paths):
            return None
        try:
            if any(f.get("index")!=i or f.get("path")!=path or not f.get("readable") or not f.get("source_sha256") or
                   f.get("source_version")!=evidence.frame_version(path)
                   for i,(f,path) in enumerate(zip(frames,paths))):
                return None
        except (OSError,ValueError):
            return None
        result["raw_detection_reuse"]=dict(source_hash=row["src_hash"],models=expected_models,method="完整静态复判重新核验源帧哈希")
        return result

    def process(group):
        prepared=[]
        fresh=[]
        for row,source,source_paths in group:
            reused=reusable_detection(row,source_paths)
            if reused is None:
                fresh.append((row,source,source_paths))
                continue
            future=sensor_pool.submit(clip_xml_objects.evidence,source,reused["frames"]) if has_native_annotations(source) else None
            prepared.append((row,source,source_paths,reused,future))
        for row,source,source_paths,result,future in prepared:
            try:
                publish(row,source,result,None,future)
            except ValueError:
                # A failed source-content check invalidates cached detections.
                fresh.append((row,source,source_paths))
            except Exception:
                fail(row["id"],"state",row["src_hash"])
        if not fresh:
            return
        paths=[path for _,_,source_paths in fresh for path in source_paths]
        cache_paths=set().union(*(static_sample(source_paths) for _,_,source_paths in fresh))
        try:
            combined,cache=run(paths,cache_paths)
        except Exception:
            for row,source,source_paths in fresh:
                try:
                    result,cache=run(source_paths,static_sample(source_paths))
                    publish(row,source,result,cache)
                except Exception:fail(row["id"],"state",row["src_hash"])
            return
        start=0
        prepared=[]
        for row,source,source_paths in fresh:
            end=start+len(source_paths)
            frames=combined["frames"][start:end]
            for i,frame in enumerate(frames):frame["index"]=i
            future=sensor_pool.submit(clip_xml_objects.evidence,source,frames) if has_native_annotations(source) else None
            models=evidence.detection_models(detector.models,
                (tuple(f["tsr_v4"]) for f in frames if f.get("tsr_v4")))
            prepared.append((row,source,dict(policy=combined["policy"],models=models,frames=frames),future))
            start=end
        for row,source,result,future in prepared:
            try:publish(row,source,result,cache,future)
            except Exception:fail(row["id"],"state",row["src_hash"])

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
            if group and size+len(paths)>150:
                process(group)
                group=[]
                size=0
            group.append((row,source,paths))
            size+=len(paths)
        if group:process(group)
    finally:
        sensor_pool.shutdown(wait=True)


def context(rows):
    from concurrent.futures import ThreadPoolExecutor
    global _verifier
    verifier=_verifier
    road=None
    recovery=None
    geometry_workers=ThreadPoolExecutor(max_workers=12)
    sensor_workers=ThreadPoolExecutor(max_workers=2)

    def sensor_analysis(source_item,source,summary=None):
        try:
            return engine.lidar_events(source_item,source,summary)
        except Exception as exc:
            return dict(policy='lidar-vision-event-candidates-v3',state='error',error=str(exc)[:300],events=[])

    def model():
        nonlocal verifier
        if verifier is None:
            verifier=engine.ContextVerifier()
            verifier.segmenter=road
            globals()["_verifier"]=verifier
        return verifier

    def publish(entry,result_data,sensor_future=None):
        nonlocal road,recovery
        row,source_item,staged,record,source,reused=entry
        result,frames_cache,mask_cache=result_data
        flow.validate_source_revision(source_item)
        if staged:
            summary=json.loads(zlib.decompress(record[0]))["summary"]
            geometry=dict(policy="clip-context-geometry-shadow-v1",verification_policy="context-geometry-proof-v1",proposals={},observations=[],verified={},proof={})
            if len(evidence.distinct_frames(source["frames"]))>=5:
                if verifier is not None and verifier.segmenter is not None:road=verifier.segmenter
                if road is None:road=engine.RoadVerifier()
                if verifier is not None:verifier.segmenter=road
                geometry=engine.inspect_context(road,source,result,summary["confirmed"],
                            frames_cache,mask_cache,geometry_workers,summary.get("sign_observations",[]))
            result["geometry"]=geometry
            engine.merge_context_geometry(result,geometry,summary)
            if summary.get("proof",{}).get("objects",{}).get("施工机械"):
                from perception_engine import verify
                result["construction_vision"]=verify(model(),source,summary,frames_cache)
            if source_item.get('sensor_root'):
                result['lidar_events']=sensor_future.result() if sensor_future else sensor_analysis(source_item,source,summary)
                if has_native_annotations(source_item) and not result.get('verified',{}).get('road_shape'):
                    try:
                        from clip_ru_road_audit import propose
                        road_proof=propose(source_item,summary['confirmed'],result)
                        if road_proof:
                            candidates=result.setdefault('candidate',{}).setdefault('road_shape',[])
                            if road_proof['label'] not in candidates:candidates.append(road_proof['label'])
                            result.setdefault('audit_supplement',{}).setdefault('road_shape',{})[road_proof['label']]=road_proof
                    except (OSError,ValueError,KeyError,TypeError):
                        traceback.print_exc()
            from perception_engine import Recovery
            if recovery is None:
                if road is None:road=engine.RoadVerifier()
                recovery=Recovery(model(),road)
            result.pop("ru_focus_review",None)
            result.pop("ru_focus_revision",None)
            recovery.analyze(source_item,source,summary,result)
        else:
            summary=json.loads(zlib.decompress(record[0]))["summary"]
            if sensor_future:
                result["lidar_events"]=sensor_future.result()
        frames=source["frames"]
        tags={**summary["confirmed"],**(result.get("verified") or {})}
        result["contextual_scenarios"]=engine.contextual(
            evidence.tracks(frames,evidence.object_detections),result,
            evidence.time_label(evidence.distinct_frames(frames)),tags)
        if staged:
            refresh.publish(row["id"],row["src_hash"],record[0],result)
        else:
            result["perception_release"]=core.release_record("clip-context",core.CLIP,core.SIGLIP)
            flow.write_context(row["id"],row["src_hash"],result)
        print(row["id"],"reused" if reused else "inferred",result["candidate"],flush=True)

    def process(group):
        fresh=[entry for entry in group if entry[5] is None]
        computed={}
        prefetched={}
        sensor_futures={entry[0]["id"]:sensor_workers.submit(sensor_analysis,entry[1],entry[4],json.loads(zlib.decompress(entry[3][0]))["summary"])
                        for entry in group if entry[1].get('sensor_root')}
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
                if result is not None:publish(entry,result,sensor_futures.get(row["id"]))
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
                core.check_release(source.get("perception_release") or {})
                reused=None
                if staged and cache:
                    prior=json.loads(zlib.decompress(cache[0]))
                    if (prior.get("policy")=="clip-context-dual-embedding-v2" and len(prior.get("runs",[]))==2
                            and (prior.get("perception_release") or {}).get("build")==core.release_id()):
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
        sensor_workers.shutdown(wait=True)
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
            project_file=flow.ROOT/"evidence.project"
            reserved_project=project_file.read_text(encoding="utf-8").strip() if project_file.exists() else ""
            # The validated RU raw-evidence path uses a bounded static model
            # and leaves enough VRAM for the independent context worker.
            # Both hold a shared lock, so rendering still waits for either.
            parallel=(reserved_project=="RU_compensate_2026" and (flow.ROOT/"evidence.shared_gpu").exists())
            fcntl.flock(gpu,fcntl.LOCK_SH if parallel else fcntl.LOCK_EX)
            if flow.evidence_paused():
                return
            if parallel and (not project_file.exists() or project_file.read_text(encoding="utf-8").strip()!=reserved_project):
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
                        if bounded and frames+row["n"]>(2400 if project else 960):break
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

