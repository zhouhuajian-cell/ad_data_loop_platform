"""Read-only, cursor-based scene mining on the Clip evidence store."""
import json
import os
import zlib
import sqlite3
import threading
from collections import Counter
from contextlib import closing
from pathlib import Path

if __package__:
    from . import scene_quality as quality, scene_raw, scene_clip_sq8 as clip_sq8
    from . import scene_diversity as diversity, scene_two_pass as two_pass
    from . import scene_language as language, scene_mining as mining, clip_evidence as ce
    from .clip_calibration import FROZEN, digest, cohort
else:
    import scene_quality as quality, scene_raw, scene_clip_sq8 as clip_sq8
    import scene_diversity as diversity, scene_two_pass as two_pass
    import scene_language as language, scene_mining as mining, clip_evidence as ce
    from clip_calibration import FROZEN, digest, cohort

_slots=threading.BoundedSemaphore(2)


def reserved(root):
    path=root/"calibration"/"manifest.json"
    if not path.exists():
        rows=[]
        if path.parent.exists():
            for name in ("truck50","truck100"):
                batch=json.loads((path.parent/name/"batch.json").read_bytes())
                if batch["frozen"]!=FROZEN or digest(batch["rows"])!=cohort(name)[2]:
                    raise ValueError("冻结批次不匹配")
                rows.extend(batch["rows"])
    else:
        manifest=json.loads(path.read_bytes())
        if digest(manifest)!=FROZEN:
            raise ValueError("验证集清单已变更")
        rows=manifest["rows"]
    return ({r["uid"] for r in rows},{r["video"] for r in rows},
            {sha for r in rows for sha in r["frames"] if sha})


def label_for(plan):
    items=plan["branches"]
    if len(items)==1 and items[0]["preset"] and not items[0]["tags"]:
        return items[0]["preset"]
    return "nl:"+digest([plan["version"],plan["branches"]])[:32]


def augment(clip,labels,ground,counts):
    """Append ephemeral open-vocabulary tracks without changing stored evidence."""
    from PIL import Image
    frames=clip["frames"]
    hits={}
    for i in (range(len(frames)) if clip.get("source_sampling") else mining.sampling_indices(clip,5,.5)):
        frame=frames[i]
        if not frame.get("readable") or not frame.get("source_sha256"):
            continue
        im=Image.fromarray(ce.read_matching_frame(frame)[:,:,::-1])
        w,h=im.size
        hits[i]=[]
        detections=[]
        if "traffic sign" in labels:
            if hasattr(ground,"signs"):
                detections.extend(ground.signs(im,source_path=frame.get("path","")))
            else:
                raise RuntimeError("标牌专项接口缺失，禁止通用替代")
            counts["tsr_frames"]=counts.get("tsr_frames",0)+1
        other={k:v for k,v in labels.items() if k!="traffic sign"}
        if other:
            detections.extend(ground(im,other))
        for d in detections:
            l,t,r,b=d["box"]
            if d["label"] not in labels or not (0<=l<r<=w and 0<=t<b<=h and 0<=d["score"]<=1):
                raise ValueError("开放词汇模型返回无效结果")
            hits[i].append(dict(d,box=[l/w,t/h,r/w,b/h],raw_label=d["label"]))
        counts["grounded_frames"]+=1
    # Associate on the actual sampled timeline, but keep original frame indices
    # for duration/continuity checks. Never interpolate missing detections.
    idx=sorted(hits)
    sampled=[dict(frames[i],index=j) for j,i in enumerate(idx)]
    tracks=ce.tracks(sampled,lambda f:hits[idx[f["index"]]])
    for track in tracks:
        for det in track:
            det["sample_index"]=det["frame"]
            det["frame"]=idx[det["frame"]]
        clip["tracks"].append(track)


def _read(db,project,cursor,size):
    sql="""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
      FROM clips c LEFT JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
      LEFT JOIN detail d ON c.id=d.id
      WHERE c.active=1 AND c.project=? AND c.id>? ORDER BY c.id LIMIT ?"""
    return db.execute(sql,(project,cursor,size+1))


def _indexed_project(root,project):
    if not isinstance(project,str) or not project.startswith("场景·"):
        return False
    with closing(sqlite3.connect((Path(root)/"clips.db").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        row=db.execute("SELECT stamp FROM snapshots WHERE project=?",(project,)).fetchone()
        return bool(row and row[0].startswith("scene-source-2:"))


def _needs_inference(root,project,plan):
    """Pin mixed projects to the same execution mode for the entire job."""
    if not isinstance(project,str) or not project:
        raise ValueError("请选择项目")
    with closing(sqlite3.connect((Path(root)/"clips.db").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        # Inspect flags and tag presence only. Never consult review answers.
        query="""SELECT e.id IS NULL OR e.evidence IS NULL,e.confirmed
          FROM clips c LEFT JOIN evidence_records e ON c.id=e.id AND c.src_hash=e.source_hash
          WHERE c.active=1 AND c.project=?"""
        needed=scene_raw.fields(plan)
        for missing,raw in db.execute(query,(project,)):
            if missing or not raw or not raw.strip():
                return True
            tags=json.loads(raw)
            if not any(tags.values()) or any(not tags.get(field) for field in needed):
                return True
    return False


def search_page(root,body,*,ground=None,judge=None):
    """No automatic writes. Optional model adapters must be explicitly bound by the caller."""
    if not _slots.acquire(False):
        raise RuntimeError("挖掘请求繁忙，请稍后重试")
    try:
        mode=body.get("mode") if isinstance(body,dict) else None
        auto=mode=="auto"
        deferred=""
        if auto:
            plan=language.plan_scene(body.get("query"))
            mode=plan["recommended"]
            if _indexed_project(root,body.get("project")):
                mode="indexed"
                if not ground and not os.getenv("SCENE_HUB_REGISTRY"):
                    raise RuntimeError("共享索引需要绑定统一感知服务")
            elif _needs_inference(root,body.get("project"),plan) and (ground is None or hasattr(ground,"objects")):
                if (body.get("queued_mining") and mode=="vote"
                        and language.scene_lidar.local_experiment() is not None
                        and (judge or os.getenv("SCENE_HUB_REGISTRY"))):
                    mode="vote"
                else:
                    mode="hybrid"
                    if not ground and not os.getenv("SCENE_HUB_REGISTRY"):
                        raise RuntimeError("项目缺少证据，原始帧挖掘需要绑定统一感知服务")
            if mode!="evidence" and not (ground or judge or os.getenv("SCENE_HUB_REGISTRY")):
                if plan.get("tsr_route"):
                    raise RuntimeError("TSR 专项未绑定感知服务，禁止降级")
                deferred="未绑定感知模型服务，本轮只查询已有证据"
                mode="evidence"
            body=dict(body,mode=mode)
        if mode=="evidence" and body.get("fusion_pin") and body.get("queued_mining") and ground is None:
            if __package__:
                from .scene_adapter import bound_models
            else:
                from scene_adapter import bound_models
            with bound_models("ground") as adapter:
                return _page(Path(root),body,adapter,None)
        if mode in ("ground","vote","hybrid","raw","indexed") and ground is None and judge is None:
            if __package__:
                from .scene_adapter import bound_models,GpuBusy
            else:
                from scene_adapter import bound_models,GpuBusy
            try:
                request=language.plan_scene(body.get("query"))
                bump=mode in ("raw","hybrid","ground","indexed") and any(
                    "speed_bump" in b["targets"]+b["exclude"] for b in request["branches"])
                with bound_models(mode,bump=bump) as adapter:
                    return _page(Path(root),body,adapter if mode!="vote" else None,
                                 adapter if mode=="vote" else None)
            except GpuBusy as exc:
                no_anchor=any(b.get("semantic") and not b["targets"] for b in request["branches"])
                if request.get("tsr_route") or no_anchor or mode in ("hybrid","indexed") or body.get("queued_mining") or body.get("fill") or not auto or body.get("cursor"):
                    raise
                deferred=str(exc)+"，本轮只查询已有证据"
                body=dict(body,mode="evidence")
        result=_page(Path(root),body,ground,judge)
        if deferred:
            result["warnings"].append(deferred)
        return result
    finally:
        _slots.release()


def shortlist(rows, plan, judge, held, uids, videos, counts, warnings):
    import re
    import numpy as np
    build = os.getenv("SCENE_HUB_SHA256")
    offline = hasattr(judge, "rank_client")
    if len(plan["branches"]) != 1 or (not offline and not build):
        return set()
    branch = plan["branches"][0]
    if not branch.get("semantic") or branch["rule"] or branch["relation"]:
        return set()
    prompt = next((g.split(" (")[0] for pat,g in language.SEMANTIC_GLOSS
                   if re.search(pat, plan["query"])), plan["query"])
    if not offline and language.scene_lidar.local_experiment() is None:
        return set()
    candidates = []
    for r in rows:
        if (not r["payload"] or not r["evidence"] or not r["confirmed"]
                or r["id"] in uids or digest(r["video"]) in videos):
            continue
        try:
            clip = mining._record(r)
            if any(f.get("source_sha256") in held for f in clip["frames"]):
                continue
            events = language.language_events(clip,plan)
            if events:
                frames = max(events,key=lambda e:len(e["observed_frames"]))["observed_frames"]
                if len(frames) >= 3:
                    candidates.append((r["id"], [clip["frames"][frames[i]] for i in
                                                 (len(frames)//3, 2*len(frames)//3)]))
        except (ValueError,KeyError,IndexError,TypeError,zlib.error):
            continue
    if len(candidates) < 5:
        return set()
    try:
        # Production encoding triggers a 60s vote cooldown. Only the separate
        # indexing pass may invoke SigLIP. Vote workers consume complete scores.
        base = language.scene_lidar.local_experiment() if build else None
        keys = [digest(["siglip-v1",build,prompt,uid,[f.get("source_sha256") for f in pair]])
                for uid,pair in candidates]
        if __package__:
            from . import scene_vector_cache
        else:
            import scene_vector_cache
        if not offline:
            if base is None:
                return set()
            try:
                scores = [float((base/("score-"+key)).read_text()) for key in keys]
            except FileNotFoundError:
                scores = scene_vector_cache.score(base,build,candidates,prompt,None,ce.read_matching_frame)
            if not np.isfinite(scores).all():
                raise ValueError("invalid cached scores")
        else:
            model=judge.rank_client()
            if base and isinstance(getattr(model,"capabilities",None),dict) and "vectors" in model.capabilities:
                scores=scene_vector_cache.score(base,build,candidates,prompt,model,ce.read_matching_frame)
            else:
                scores=_score_pairs(model,candidates,prompt)
            if base:
                import tempfile
                for key,score in zip(keys,scores):
                    with tempfile.NamedTemporaryFile(dir=base, delete=False) as tmp:
                        tmp.write(str(float(score)).encode())
                    os.replace(tmp.name,base/("score-"+key))
    except (RuntimeError,OSError,ValueError,KeyError,TypeError,EOFError,sqlite3.Error):
        counts["siglip_fallback"] += 1
        warnings.add("图文粗排不可用，回退全量复核")
        return set()
    counts["siglip_scored"] += len(scores)
    return {candidates[i][0] for i in low_similarity(scores)}


def low_similarity(scores):
    """Keep uncertain batches intact and protect the upper score band."""
    import numpy as np
    values=np.asarray(scores,dtype=float)
    if len(values)<8 or not np.isfinite(values).all():
        return set()
    median=float(np.median(values))
    mad=float(np.median(abs(values-median)))
    if mad<.003 or max(values)-median<.012:
        return set()
    cutoff=min(median, max(values)-max(2*mad,.018))
    return {i for i,value in enumerate(scores) if value<cutoff}


def _score_pairs(model, candidates, prompt):
    import numpy as np
    from PIL import Image
    scores = []
    for start in range(0,len(candidates),4):
        batch = candidates[start:start+4]
        images = [Image.fromarray(ce.read_matching_frame(f)[:,:,::-1]).resize((384,384))
                  for _,pair in batch for f in pair]
        sims = np.asarray(model.contrast(images, [prompt]), dtype=float).reshape(len(batch),2)
        if not np.isfinite(sims).all():
            raise ValueError("invalid scores")
        scores.extend(sims.max(axis=1))
    return scores


def _page(root,body,ground,judge):
    if not isinstance(body,dict) or set(body)-{"query","project","size","cursor","plan_id","mode","fill","queued_mining","country_index","tile_crowds","fusion_pin"}:
        raise ValueError("未知查询参数")
    plan=language.plan_scene(body.get("query"))
    project=body.get("project")
    mode=body.get("mode","evidence")
    cursor=body.get("cursor","")
    if not isinstance(project,str) or not project.strip() or len(project)>160:
        raise ValueError("请选择项目")
    if mode not in ("evidence","ground","vote","raw","hybrid","indexed"):
        raise ValueError("未知挖掘模式")
    size=body.get("size",100 if mode=="evidence" else 2)
    if type(size)!=int or not 1<=size<=(200 if mode=="evidence" else 4):
        raise ValueError("批量超出限制")
    model=getattr(ground or judge,"identity",None)
    pin=body.get("fusion_pin")
    cascade=None
    shadow=[]
    if pin:
        if __package__:
            from .perception_engine import shared_fusion
            from .fusion_clients import clip_review
            from .perception_fusion import validate
        else:
            from perception_engine import shared_fusion
            from fusion_clients import clip_review
            from perception_fusion import validate
        validate(pin)
        if not body.get("queued_mining"):
            raise ValueError("影子融合需要队列任务")
        if mode in ("ground","raw","hybrid","indexed","evidence") and ground is not None:
            cascade=shared_fusion(pin,ground)
    identity=digest([plan["plan_id"],project,mode,model,quality.VERSION,scene_raw.VERSION]+([pin] if pin else [])+
                    (["fill-1"] if body.get("fill") else []))
    if not isinstance(cursor,str) or len(cursor)>160 or (cursor and body.get("plan_id")!=identity):
        raise ValueError("条件已变更，请重新开始")
    if (mode in ("ground","raw","hybrid","indexed") and ground is None) or (mode=="vote" and judge is None):
        raise RuntimeError("当前环境未绑定对应的统一感知服务")
    uids,videos,held=reserved(root)
    counts=Counter()
    result=[]
    warnings=set()
    labels={t:t for b in plan["branches"] for t in b["targets"] if t not in ("vehicle","rider")}
    if mode in ("raw","hybrid","indexed"):
        labels={t:t for b in plan["branches"] for t in b["targets"]+b["exclude"] if t not in language.TRACKED}
        labels.pop("speed_bump",None)
        warnings.add("原帧按需推理，环境标签为视觉估计。缺少标定时不推算米制条件")
        if scene_raw.fields(plan)-scene_raw.ENV.keys():
            warnings.add("部分行为需要时序标注或专项证据，不能仅由图像推断")
    mixed_bump=plan.get("tsr_route") and any(
        "speed_bump" in b["targets"]+b["exclude"] for b in plan["branches"])
    if mode=="ground" and plan.get("tsr_route"):
        labels["traffic sign"]="traffic sign"
        labels.pop("speed_bump",None)
    if mode=="ground" and not labels:
        raise ValueError("此查询请使用已有证据或多帧复核")
    if any(b["exclude"] for b in plan["branches"]):
        warnings.add("排除条件仅核对已有检测和标签，未检出不代表实际不存在")
    if any(b["relation"] or b["front"] for b in plan["branches"]):
        warnings.add("画面中心和框底部位置仅用于粗筛，跟随关系需人工确认")
    if plan["recommended"]=="ground" and mode=="evidence":
        warnings.add("当前只查已记录目标和标签，缺少对应检测时请使用开放词汇补检")
    if mode=="vote" and plan["recommended"]=="ground":
        warnings.add("缺少现成目标轨迹时仅抽帧询问模型，未定位的片段不能当作命中")
    if mode=="ground" or (mode in ("hybrid","raw","indexed") and labels):
        warnings.add("已指定路径抽帧策略时按选中帧补检；旧项目默认约 0.5 秒抽一帧，无时间戳时每 5 帧一次")
    next_id=""
    scan_limit=64 if (body.get("queued_mining") and mode=="vote") else size
    vote_budget=max(size,4)
    votes_used=0
    country_mode=mode=="indexed" and body.get("queued_mining") and body.get("country_index")==1
    if country_mode:
        if __package__:from . import country_reuse as country
        else:import country_reuse as country
    cache_base=language.scene_lidar.local_experiment()
    build_pin=os.getenv("SCENE_HUB_SHA256","")
    sq8_mode=False
    sq8_cursors=[]
    source=(root/"clips.db").resolve()
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
        db.row_factory=sqlite3.Row
        # Bound the DB snapshot lifetime; never wait on GPU inside a read transaction.
        if country_mode:
            rows=list(_read(db,project,country.unpack_cursor(cursor)[1],country.WINDOW))
        else:
            sq8_page=(clip_sq8.read_ranked_page(db,cache_base,build_pin,project,plan,cursor,scan_limit,uids,counts)
                      if body.get("queued_mining") else None)
            if sq8_page is not None:
                rows,sq8_cursors,sq8_more=sq8_page
                sq8_mode=True
            else:
                rows=list(_read(db,project,cursor,scan_limit))
        weak={}
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='weak_facet'").fetchone():
            for r in (rows[:country.WINDOW] if country_mode else rows[:scan_limit]):
                facets={}
                for k,v in db.execute("SELECT dim,val FROM weak_facet WHERE id=? AND src=?",(r["id"],r["src_hash"])):
                    facets.setdefault(k,[]).append(v)
                weak[r["id"]]=facets
    if country_mode:
        rows,country_next=country.clip_page(rows,cursor,scan_limit,mining._unpack,plan,ground,counts)
    if sq8_mode:
        has_more=sq8_more
    else:
        has_more=len(rows)>scan_limit
        if has_more:
            rows.pop()
    skipped = shortlist(rows,plan,judge,held,uids,videos,counts,warnings) if mode=="vote" else set()
    suppressor = (diversity.build_suppressor(root,cache_base,project,label_for(plan),build_pin)
                  if body.get("queued_mining") else diversity.FeedbackSuppressor([],[]))
    consumed=0
    last_id=""
    for row in rows:
        consumed+=1
        last_id=row["id"]
        counts["visited"]+=1
        if row["id"] in skipped:
            counts["siglip_skipped"]+=1
            continue
        if row["id"] in uids or digest(row["video"]) in videos:
            counts["reserved"]+=1
            continue
        if suppressor.active and suppressor.should_suppress(clip_sq8.lookup_clip_vector(cache_base,project,row["id"],build_pin)):
            counts["feedback_suppressed"]+=1
            continue
        if not row["payload"]:
            counts["missing_source"]+=1
            continue
        indexed=mode=="indexed" or (mode in ("raw","hybrid") and mining._unpack(row["payload"]).get("asset_clip"))
        raw=bool(indexed) or mode=="raw" or (mode in ("hybrid","ground")
                and (mixed_bump or not row["evidence"] or not row["confirmed"]))
        if indexed:
            if __package__:
                from . import scene_indexed
            else:
                import scene_indexed
            clip=scene_indexed.build(root,row,plan,ground,held,counts,refresh=mode=="raw")
            if clip is None:
                continue
        elif raw:
            clip=scene_raw.build(row,plan,ground,held,counts)
            if clip is None:
                continue
        elif not row["evidence"] or not row["confirmed"]:
            staged=(two_pass.load_staged_clip(cache_base,row,build_pin,plan,held,counts,
                                              tile_crowds=bool(body.get("tile_crowds")))
                    if mode=="vote" else None)
            if staged=="RESERVED":
                continue
            if isinstance(staged,dict):
                clip=staged
                raw=True
            else:
                counts["missing_evidence"]+=1
                continue
        else:
            try:
                if plan.get("tsr_route") and mode in ("evidence","vote"):
                    clip=mining._record(row,stored_signs=True)
                else:
                    clip=mining._record(row)
                if mode=="vote" and cache_base is not None and build_pin:
                    extra_tr=two_pass.load_staged_extras(cache_base,row,build_pin,plan,
                                                         tile_crowds=bool(body.get("tile_crowds")))
                    if extra_tr:
                        clip["tracks"].extend(extra_tr)
                        counts["two_pass_extras"]+=1
            except (ValueError,KeyError,IndexError,TypeError,zlib.error):
                counts["invalid_evidence"]+=1
                continue
        if any(f.get("source_sha256") in held for f in clip["frames"]):
            counts["reserved"]+=1
            continue
        stats=set()
        if mode=="hybrid" and not raw:
            if not any(clip["tags"].values()) and not clip["tracks"]:
                clip=scene_raw.build(row,plan,ground,held,counts)
                if clip is None:
                    continue
                raw=True
            else:
                scene_raw.supplement(clip,plan,ground,counts)
        counts["examined"]+=1
        counts["frames"]+=len(clip["frames"])
        if mode in ("ground","hybrid","raw","indexed") and labels and any(language._common(clip,b,stats) for b in plan["branches"]):
            if len(clip["frames"])>512:
                raise ValueError("请先将超长视频切分为 Clip")
            if indexed:
                scene_indexed.augment(root,clip,labels,ground,counts,mode=="raw",augment)
            else:
                augment(clip,labels,ground,counts)
        events=language.language_events(clip,plan,stats)
        if (body.get("fill") and not events and mode in ("raw","hybrid","indexed")
                and any(language._common(clip,b,stats) for b in plan["branches"])):
            extra={t:t for b in plan["branches"] for t in b["targets"]
                   if t in language.TRACKED and t not in ("vehicle","rider")}
            if extra:
                if indexed:
                    scene_indexed.augment(root,clip,extra,ground,counts,mode=="raw",augment)
                else:
                    augment(clip,extra,ground,counts)
                events=language.language_events(clip,plan,stats)
                counts["supplemented_clips"]+=1
        if cascade is not None:
            review=clip_review(clip,plan,cascade,counts)
            if review:
                # A shadow-only result can exist when there is no ordinary event.
                # Recheck the snapshot before the normal "no events" early return.
                with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
                    db.row_factory=sqlite3.Row
                    snapshot=db.execute("""SELECT e.evidence,e.context,e.policy,e.confirmed,d.payload
                        FROM clips c LEFT JOIN detail d ON c.id=d.id LEFT JOIN evidence_records e
                        ON c.id=e.id AND c.src_hash=e.source_hash
                        WHERE c.id=? AND c.project=? AND c.src_hash=? AND c.active=1""",
                        (row["id"],project,row["src_hash"])).fetchone()
                fields=("payload",) if raw else ("evidence","context","policy","confirmed","payload")
                if snapshot and all(snapshot[k]==row[k] for k in fields):
                    review["baseline_hit"]=bool(events)
                    shadow.append(review)
                else:
                    counts["fusion_stale"]+=1
        # Sparse detections support several observed instants, not unobserved frames.
        # Keep existing proposals. Extra grouping is for choosing a review view only.
        if events and labels and mode in ("ground","hybrid","raw","indexed"):
            for event in events:
                b=plan["branches"][event["branch"]]
                if b["rule"] or b["preset"] or b["front"] or len(event["tracks"])!=1:
                    continue
                track=clip["tracks"][event["tracks"][0]]
                if track and "sample_index" in track[0]:
                    event["sampled_review"]=[d["frame"] for d in track if language._is(d,b["targets"][0])]
        counts.update(stats)
        if mode=="vote" and not events and plan["recommended"]=="ground":
            # Fallback is explicitly marked as a proposal, never as a detection.
            frames=[i for i,f in enumerate(clip["frames"]) if f.get("readable") and f.get("source_sha256")]
            for i,b in enumerate(plan["branches"]):
                if (len(frames)>=3 and len(b["targets"])==1 and b["targets"][0] not in language.TRACKED
                        and not b["rule"] and not b["front"] and language._common(clip,b,stats)):
                    event=mining._event(clip,"visual_probe",frames,[],"仅抽帧复核，未定位目标",0,0)
                    events.append(dict(event,branch=i,routes=["visual_probe"]))
                    break
        if not events:
            continue
        best=quality.choose(clip,events,plan,None if raw else weak.get(row["id"]))
        if mode!="vote" and best["code"]=="semantic_probe":
            warnings.add("开放语义场景需要多帧视觉模型复核，仅查已有标签时已跳过无结构锚点片段")
            counts["skipped_unverified_semantic"]+=1
            continue
        if mode=="vote":
            # Environment is already filtered. Keep the precise truck question,
            # including the exclusions for passenger cars and adjacent traffic.
            if __package__:
                from .scene_review import review_event
            else:
                from scene_review import review_event
            semantic_gate=best["code"] in ("visual_probe","semantic_probe") or bool(best.get("semantic"))
            if len({clip["frames"][i].get("source_sha256") for i in best["observed_frames"]}-{None})>=3:
                best=review_event({clip["uid"]:clip},best,judge,plan["query"])
                votes_used+=1
                counts["vote_"+best["vote"]]+=1
                if semantic_gate and best["vote"]!="support":
                    if body.get("queued_mining") and votes_used>=vote_budget:
                        break
                    continue
            else:
                counts["insufficient_vote_frames"]+=1
                if semantic_gate:
                    continue
        # Never accept an event that changed while the user was waiting on the model.
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
            db.row_factory=sqlite3.Row
            fresh=db.execute("""SELECT e.evidence,e.confirmed,e.context FROM evidence_records e JOIN clips c USING(id)
                WHERE c.active=1 AND c.project=? AND c.id=? AND e.source_hash=c.src_hash AND c.src_hash=?""",
                (project,clip["uid"],clip["source_hash"])).fetchone()
            if raw:
                check=db.execute("""SELECT d.payload FROM detail d JOIN clips c USING(id)
                     WHERE c.id=? AND c.src_hash=? AND c.project=? AND c.active=1""",
                     (clip["uid"],clip["source_hash"],project)).fetchone()
                if not check or check["payload"]!=row["payload"]:
                    counts["stale"]+=1
                    continue
                best["raw_ref"]=dict(source=clip["source_hash"],frames=[f["source_sha256"] for f in clip["frames"]])
                if indexed:
                    best["raw_ref"]["asset_clip"]=clip["asset_clip"]
                    best["raw_ref"]["detector_version"]=clip["detector_version"]
            elif not fresh or mining._revision(fresh)!=clip["revision"]:
                counts["stale"]+=1
                continue
        quality.apply_vote(best)
        if (root/"model-feedback.sqlite3").is_file():
            if __package__:
                from .model_feedback import latest
            else:
                from model_feedback import latest
            records=latest(root,clip.get("asset_clip",clip["uid"]),"raw_event" if raw else "event")
            quality.apply_feedback(best,records,label_for(plan))
        counts["quality_"+best["focus"]["grade"]]+=1
        if body.get("fill"):
            best["match_sha"]=clip["frames"][best["focus"].get("frame",best["keyframe"])].get("source_sha256")
        # A single sighting can still open a three-frame human annotation window.
        # Do not extend the trigger or supply interpolated evidence to the judge.
        if best["end"]-best["start"]<2 and len(clip["frames"])>=3:
            start=min(max(0,best["keyframe"]-1),len(clip["frames"])-3)
            best=dict(best,start=start,end=start+2)
        fields=("uid","trigger","keyframe","start","end","difficulty","complete","needs","routes","focus","raw_ref","match_sha",
                "evidence_revision","vote","order_agreement","branch","code","training_eligible")
        result.append({k:best[k] for k in fields if k in best})
        if body.get("queued_mining") and mode=="vote" and (len(result)>=size or votes_used>=vote_budget):
            break
    if last_id and (consumed<len(rows) or has_more):
        next_id=last_id
    if sq8_mode and consumed:
        next_id=sq8_cursors[consumed-1] if (consumed<len(rows) or has_more) else ""
    if country_mode and consumed:next_id=country_next[consumed-1]
    if cascade is not None:
        counts.update({"fusion_"+k:n for k,n in cascade.counts.items()})
    return dict(ok=True,model=model,plan=plan,plan_id=identity,label=label_for(plan),coverage=dict(counts),
                **(dict(fusion_shadow=shadow,fusion_pin=pin) if pin else {}),
                mode=mode,warnings=sorted(warnings),items=result,next=next_id,review_only=True)
