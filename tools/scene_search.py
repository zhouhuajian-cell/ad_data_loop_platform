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
    from . import scene_language as language, scene_mining as mining, clip_evidence as ce
    from .clip_calibration import FROZEN, digest, cohort
else:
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
    for i in mining.sampling_indices(clip,5,.5):
        frame=frames[i]
        if not frame.get("readable") or not frame.get("source_sha256"):
            continue
        im=Image.fromarray(ce.read_matching_frame(frame)[:,:,::-1])
        w,h=im.size
        hits[i]=[]
        for d in ground(im,labels):
            l,t,r,b=d["box"]
            if d["label"] not in labels or not (0<=l<r<=w and 0<=t<b<=h and 0<=d["score"]<=1):
                raise ValueError("开放词汇模型返回无效结果")
            hits[i].append(dict(d,box=[l/w,t/h,r/w,b/h],raw_label=d["label"]))
        counts["grounded_frames"]+=1
    clip["tracks"].extend(ce.tracks(frames,lambda f:hits.get(f["index"],[])))


def _read(db,project,cursor,size):
    sql="""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
      FROM clips c LEFT JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
      LEFT JOIN detail d ON c.id=d.id
      WHERE c.active=1 AND c.project=? AND c.id>? ORDER BY c.id LIMIT ?"""
    return db.execute(sql,(project,cursor,size+1))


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
            if mode!="evidence" and not (ground or judge or os.getenv("SCENE_HUB_REGISTRY")):
                deferred="未绑定感知模型服务，本轮只查询已有证据"
                mode="evidence"
            body=dict(body,mode=mode)
        if mode in ("ground","vote") and ground is None and judge is None:
            if __package__:
                from .scene_adapter import bound_models,GpuBusy
            else:
                from scene_adapter import bound_models,GpuBusy
            try:
                with bound_models(mode) as adapter:
                    return _page(Path(root),body,adapter if mode=="ground" else None,
                                 adapter if mode=="vote" else None)
            except GpuBusy as exc:
                if not auto or body.get("cursor"):
                    raise
                deferred=str(exc)+"，本轮只查询已有证据"
                body=dict(body,mode="evidence")
        result=_page(Path(root),body,ground,judge)
        if deferred:
            result["warnings"].append(deferred)
        return result
    finally:
        _slots.release()


def _page(root,body,ground,judge):
    if not isinstance(body,dict) or set(body)-{"query","project","size","cursor","plan_id","mode"}:
        raise ValueError("未知查询参数")
    plan=language.plan_scene(body.get("query"))
    project=body.get("project")
    mode=body.get("mode","evidence")
    cursor=body.get("cursor","")
    if not isinstance(project,str) or not project.strip() or len(project)>160:
        raise ValueError("请选择项目")
    if mode not in ("evidence","ground","vote"):
        raise ValueError("未知挖掘模式")
    size=body.get("size",100 if mode=="evidence" else 2)
    if type(size)!=int or not 1<=size<=(200 if mode=="evidence" else 4):
        raise ValueError("批量超出限制")
    model=getattr(ground or judge,"identity",None)
    identity=digest([plan["plan_id"],project,mode,model])
    if not isinstance(cursor,str) or len(cursor)>160 or (cursor and body.get("plan_id")!=identity):
        raise ValueError("条件已变更，请重新开始")
    if (mode=="ground" and ground is None) or (mode=="vote" and judge is None):
        raise RuntimeError("当前环境未绑定对应的统一感知服务")
    uids,videos,held=reserved(root)
    counts=Counter()
    result=[]
    warnings=set()
    labels={t:t for b in plan["branches"] for t in b["targets"] if t not in ("vehicle","rider")}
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
    if mode=="ground":
        warnings.add("开放词汇按约 0.5 秒抽帧，无时间戳每 5 帧抽一帧，不代表全帧覆盖")
    next_id=""
    source=(root/"clips.db").resolve()
    with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
        db.row_factory=sqlite3.Row
        # Bound the DB snapshot lifetime; never wait on GPU inside a read transaction.
        rows=list(_read(db,project,cursor,size))
    if len(rows)>size:
        rows.pop()
        next_id=rows[-1]["id"]
    for row in rows:
        counts["visited"]+=1
        if row["id"] in uids or digest(row["video"]) in videos:
            counts["reserved"]+=1
            continue
        if not row["payload"] or not row["evidence"] or not row["confirmed"]:
            counts["missing_evidence"]+=1
            continue
        try:
            clip=mining._record(row)
        except (ValueError,KeyError,IndexError,TypeError,zlib.error):
            counts["invalid_evidence"]+=1
            continue
        if any(f.get("source_sha256") in held for f in clip["frames"]):
            counts["reserved"]+=1
            continue
        counts["examined"]+=1
        counts["frames"]+=len(clip["frames"])
        stats=set()
        if mode=="ground" and any(language._common(clip,b,stats) for b in plan["branches"]):
            if len(clip["frames"])>512:
                raise ValueError("请先将超长视频切分为 Clip")
            augment(clip,labels,ground,counts)
        events=language.language_events(clip,plan,stats)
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
        best=mining.select_events(events,1)[0]
        if mode=="vote":
            # Environment is already filtered. Keep the precise truck question,
            # including the exclusions for passenger cars and adjacent traffic.
            if __package__:
                from .scene_review import review_event
            else:
                from scene_review import review_event
            if len({clip["frames"][i].get("source_sha256") for i in best["observed_frames"]}-{None})>=3:
                best=review_event({clip["uid"]:clip},best,judge,plan["query"])
                counts["vote_"+best["vote"]]+=1
                if best["code"]=="visual_probe" and best["vote"]!="support":
                    continue
            else:
                counts["insufficient_vote_frames"]+=1
                if best["code"]=="visual_probe":
                    continue
        # Never accept an event that changed while the user was waiting on the model.
        with closing(sqlite3.connect(source.as_uri()+"?mode=ro",uri=True,timeout=2)) as db:
            db.row_factory=sqlite3.Row
            fresh=db.execute("""SELECT e.evidence,e.confirmed,e.context FROM evidence_records e JOIN clips c USING(id)
                WHERE c.active=1 AND c.project=? AND c.id=? AND e.source_hash=c.src_hash AND c.src_hash=?""",
                (project,clip["uid"],clip["source_hash"])).fetchone()
            if not fresh or mining._revision(fresh)!=clip["revision"]:
                counts["stale"]+=1
                continue
        # A single sighting can still open a three-frame human annotation window.
        # Do not extend the trigger or supply interpolated evidence to the judge.
        if best["end"]-best["start"]<2 and len(clip["frames"])>=3:
            start=min(max(0,best["keyframe"]-1),len(clip["frames"])-3)
            best=dict(best,start=start,end=start+2)
        fields=("uid","trigger","keyframe","start","end","difficulty","complete","needs","routes",
                "evidence_revision","vote","order_agreement","branch","code","training_eligible")
        result.append({k:best[k] for k in fields if k in best})
    return dict(ok=True,model=model,plan=plan,plan_id=identity,label=label_for(plan),coverage=dict(counts),
                mode=mode,warnings=sorted(warnings),items=result,next=next_id,review_only=True)
