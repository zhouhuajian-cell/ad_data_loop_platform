"""Project immutable scene hits onto the existing Clip browser. Never relabel detections."""
from contextlib import closing
from pathlib import Path
import json
import sqlite3

if __package__:
    from . import scene_jobs,scene_mining as mining
    from . import mining_order as ordering
else:
    import mining_order as ordering
    import scene_jobs
    import scene_mining as mining

VERSION="clip-scene-view-2"
FILTERS={"q","tag_filters","scope","quality","dim","status","job","page"}


def truck_focus(clip):
    """Prefer a visible truck in the forward image corridor, keeping all proposals."""
    tagged=bool({"大车","货车","卡车","重型货车"} & set(clip["tags"].get("objects") or []))
    options=[]
    for track in clip["tracks"]:
        direct=[]
        for d in track:
            if (d.get("raw_label",d["label"])!="truck" or
                    not clip["frames"][d["frame"]].get("readable")):
                continue
            l,t,r,b=d["box"]
            score=d.get("score",0)
            cx=abs((l+r)/2-.5)
            if not (0<=l<r<=1 and 0<=t<b<=1):
                continue
            if "x_m" in d and "y_m" in d:
                ahead=0<d["x_m"]<=120 and abs(d["y_m"])<=2
                method="标定位置"
            else:
                ahead=cx<=.14 and l<=.56 and r>=.44
                method="画面中心估计"
            strength=score*.35+min(.35,b-t)+min(.25,r-l)-cx
            if ahead and b>=.38 and b-t>=.14 and r-l>=.055 and score>=.6:
                direct.append(dict(d,rank=strength,method=method))
            options.append((0,strength,d,[d["frame"],d["frame"]],"仅有检测框"))
        for run in mining._runs(direct):
            if len(run)<3:
                continue
            best=max(run,key=lambda x:x["rank"])
            options.append((1,best["rank"]+min(20,len(run))*.01,best,
                            [run[0]["frame"],run[-1]["frame"]],best["method"]))
    if not options:
        return dict(tagged=tagged,priority=False,reason="未找到货车轨迹",rank=-10)
    sustained,rank,d,span,method=max(options,key=lambda x:x[:2])
    return dict(tagged=tagged,priority=bool(tagged and sustained),reason=method,rank=rank+sustained,
                frame=d["frame"],box=d["box"],score=d["score"],span=span)


def load_scope(root,job,body):
    if __package__:
        from . import clip_flow
    else:
        import clip_flow
    q=body.get("params",{})
    tier=body.get("tier","auto")
    if not isinstance(q,dict) or set(q)-FILTERS or tier not in ("auto","priority","standard","uncertain","tagged","all"):
        raise ValueError("无效的任务筛选")
    with closing(sqlite3.connect((Path(root)/"scene-jobs.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        db.execute("BEGIN")
        row=scene_jobs.lookup(db,job)
        task=scene_jobs.summary(row)
        meta=json.loads(row["details"])
        hits=[json.loads(r[0]) for r in db.execute("SELECT item FROM hits WHERE job=? ORDER BY seq",(job,))]
    truck=any(b.get("preset")=="back_truck" for b in meta.get("plan",{}).get("branches",[]))
    if tier=="auto":
        tier="priority" if truck and task["version"]=="scene-jobs-1" else "all"
    scope=dict(task=task,meta=meta,truck=truck,hits=hits,tier=tier,
               sort=ordering.validate(body.get("sort","priority")))
    return clip_flow._browse_uncached(dict(q,project=task["project"]),scope)


def bind(c,scope):
    """Temporary membership table, private to the current Clip browser connection."""
    c.execute("CREATE TEMP TABLE scene_members(uid TEXT PRIMARY KEY,position INTEGER)")
    counts=dict(priority=0,standard=0,uncertain=0,tagged=0,all=0,stale=0)
    lookup={}
    ordered=[]
    order=scope.get("sort","priority")
    for i,e in enumerate(scope.pop("hits")):
        focus=e.get("focus") or e.get("truck_focus")
        raw=e.get("raw_ref")
        if raw:
            active=c.execute("SELECT src_hash FROM clips WHERE active=1 AND id=? AND project=?",
                             (e["uid"],scope["task"]["project"])).fetchone()
            if not active or active[0]!=raw["source"]:
                counts["stale"]+=1
                continue
        elif focus and "evidence_revision" in e:
            rev=c.execute("""SELECT e.evidence,e.context,e.confirmed FROM clips c JOIN evidence_records e USING(id)
                WHERE c.active=1 AND c.id=? AND c.project=? AND e.source_hash=c.src_hash""",
                (e["uid"],scope["task"]["project"])).fetchone()
            if not rev or mining._revision(rev)!=e["evidence_revision"]:
                counts["stale"]+=1
                continue
        elif focus is None:
            row=c.execute("""SELECT c.id,c.src_hash,c.project,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
                FROM clips c JOIN evidence_records e USING(id) JOIN detail d USING(id)
                WHERE c.id=? AND c.active=1 AND c.project=? AND c.src_hash=e.source_hash""",
                (e["uid"],scope["task"]["project"])).fetchone()
            if not row or mining._revision(row)!=e["evidence_revision"]:
                counts["stale"]+=1
                continue
            if __package__:
                from . import scene_quality,scene_language
            else:
                import scene_quality,scene_language
            clip=mining._record(row)
            plan=scope["meta"]["plan"]
            candidates=scene_language.language_events(clip,plan)
            if candidates:
                review=scene_quality.choose(clip,candidates,plan)
                review["vote"]=e.get("vote")
                focus=scene_quality.apply_vote(review)["focus"]
        focus=focus or {}
        priority=bool(focus.get("priority"))
        tagged=bool(focus.get("tagged"))
        grade=focus.get("grade","priority" if priority else "standard" if tagged else "uncertain")
        counts[grade]+=1
        counts["tagged"]+=tagged
        counts["all"]+=1
        if scope["tier"] not in ("all",grade) and not (scope["tier"]=="tagged" and tagged):
            continue
        lookup[e["uid"]]=dict(e,focus=focus,grade=grade,display_frame=focus.get("frame",e["keyframe"]))
        uid=e["uid"]
        rank=ordering.number(focus.get("rank"))
        lookup[uid]["display_score"]=rank if rank is not None else ordering.number(focus.get("score"))
        if order=="priority":
            ordered.append(((not priority,grade=="uncertain",-(rank or 0),i),uid))
        elif order.startswith("score"):
            ordered.append((ordering.score_key(lookup[uid]["display_score"],order,0,uid),uid))
    if order.startswith("time"):
        clock=ordering.Timeline()
        entries=[]
        for uid in lookup:
            video,start=c.execute("SELECT video,start FROM clips WHERE id=?",(uid,)).fetchone()
            ref=ordering.source_ref(video)
            if str(video).lower().endswith(".vin"):
                detail=c.execute("SELECT payload FROM detail WHERE id=?",(uid,)).fetchone()
                paths=mining._unpack(detail[0]).get("frame_paths") if detail else None
                if paths:ref=ordering.source_ref(paths[0])
            entries.append((uid,ref,start))
        clock.preload(ref for _,ref,_ in entries)
        for uid,ref,start in entries:
            key,lookup[uid]["capture_time"]=clock.key(ref,uid,start=start)
            ordered.append((key,uid))
    ordered.sort(reverse=order=="time_desc")
    c.executemany("INSERT INTO scene_members VALUES(?,?)",((uid,n) for n,(_,uid) in enumerate(ordered)))
    scope["counts"]=counts
    return lookup
