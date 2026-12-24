"""Explicit dense box and temporal annotations. No inference, media or tag mutations."""
from contextlib import closing
import json
import math
from pathlib import Path
import sqlite3
import time

from perception_validation import digest

BOX_LABELS=("叉车","自行车","摩托车","行人","小车","货车","公交车","限速标志","禁令标志",
            "警告标志","指示标志","指路标志","信号灯","人行横道标志")

SCHEMA = """
CREATE TABLE IF NOT EXISTS feedback(
 revision INTEGER PRIMARY KEY, source TEXT NOT NULL, item TEXT NOT NULL,
 kind TEXT NOT NULL, label TEXT NOT NULL, payload TEXT, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS by_item ON feedback(source,item,kind,label,revision);
"""


def write(root, source, item, kind, label, payload, revision):
    if not isinstance(label,str) or not label.strip() or not label.isprintable() or len(label)>80:
        raise ValueError("请注明类别")
    if type(revision) is not int or revision<0:
        raise ValueError("缺少标注版本")
    key=(source,item,kind,label)
    with closing(sqlite3.connect(Path(root)/"model-feedback.sqlite3",timeout=10)) as db, db:
        db.executescript(SCHEMA)
        db.execute("BEGIN IMMEDIATE")
        old=db.execute("SELECT max(revision) FROM feedback WHERE source=? AND item=? AND kind=? AND label=?",key).fetchone()[0]
        if (old or 0)!=revision:
            raise ValueError("标注已变更，请刷新再试")
        data=json.dumps(payload,ensure_ascii=False,allow_nan=False) if payload is not None else None
        return db.execute("INSERT INTO feedback(source,item,kind,label,payload,created) VALUES(?,?,?,?,?,?)",
                          (*key,data,time.time())).lastrowid


def latest(root,source=None,kind=None):
    path=Path(root)/"model-feedback.sqlite3"
    if not path.is_file():
        return []
    where=[];args=[]
    for field,value in (("source",source),("kind",kind)):
        if value is not None:
            where.append(field+"=?")
            args.append(value)
    clause=" WHERE "+" AND ".join(where) if where else ""
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        db.row_factory=sqlite3.Row
        rows=db.execute("""SELECT * FROM feedback WHERE revision IN
            (SELECT max(revision) FROM feedback"""+clause+""" GROUP BY source,item,kind,label)
            ORDER BY revision""",args)
        return [dict(r,payload=json.loads(r["payload"]) if r["payload"] else None) for r in rows]


def boxes(root,job,row,body):
    from perception_validation import _boxes
    if body.get("decision") not in ("save","absent","withdraw"):
        raise ValueError("未知标注操作")
    data=None
    if body.get("decision")!="withdraw":
        regions=body.get("boxes")
        if (body.get("complete") is not True or not _boxes(regions) or len(regions)>256 or
                (body["decision"]=="absent")!=bool(body.get("absent")) or
                not regions and body.get("absent") is not True or regions and body.get("absent")):
            raise ValueError("请标出该类全部实例，或明确确认整帧没有此类目标")
        path=str(row["path"])
        group=path.split("/.ad-ref-v1/")[0] if "/.ad-ref-v1/" in path else str(Path(path).parent)
        data=dict(path=path,sha256=row["sha256"],group=group,boxes=regions)
    return write(root,job,row["sha256"],"box",body["label"],data,body.get("revision"))


def event(root,uid,clip,revision,frames,body,*,raw=False):
    from perception_scenarios import TITLES
    plan=None
    if body.get("label") not in TITLES:
        from scene_language import plan_scene
        from scene_search import label_for,reserved
        plan=plan_scene(body.get("scene_query"))
        if label_for(plan)!=body.get("label"):
            raise ValueError("查询与事件标签不一致")
        ids,videos,held=reserved(Path(root))
        if uid in ids or digest(clip["video"]) in videos or any(f.get("source_sha256") in held for f in frames):
            raise ValueError("冻结验证样本禁止回流")
    data=None
    if body.get("decision")!="withdraw":
        start,end=body.get("start"),body.get("end")
        if (type(start) is not int or type(end) is not int or not 0<=start<end<len(frames)
                or end-start<2 or end-start>=512 or body.get("decision") not in ("yes","no")):
            raise ValueError("请指定同一片段中连续 3 至 512 帧，并明确事件是否发生")
        window=frames[start:end+1]
        if any(f.get("index")!=start+i or not f.get("readable") or not f.get("source_sha256")
               for i,f in enumerate(window)):
            raise ValueError("证据帧不连续或已失效")
        if not clip["video"] or not clip["src_hash"] or len({f["source_sha256"] for f in window})<3:
            raise ValueError("缺失视频来源")
        data=dict(uid=uid,group=clip["video"],source_hash=clip["src_hash"],evidence_revision=revision,
                  start=start,end=end,answer=int(body["decision"]=="yes"),
                  sha256=digest([f["source_sha256"] for f in window]))
        if plan:
            data.update(scene_query=plan["query"],scene_version=plan["version"],plan_id=plan["plan_id"])
    return write(root,uid,clip["src_hash"],"raw_event" if raw else "event",body["label"],data,body.get("revision"))


def visible(root,source,kind):
    result={}
    for r in latest(root,source,kind):
        value=r["payload"] or {}
        result.setdefault(r["item"],{})[r["label"]]=dict(
            revision=r["revision"], **{k:value[k] for k in ("boxes","start","end","answer") if k in value})
    return result


def sequence(frames,context=None):
    """Normalized per-frame track observations, including explicit missingness."""
    from perception_scenarios import _observations
    lidar=(context or {}).get("lidar_events") or {}
    ranges=_observations(context or {})
    speeds=lidar.get("ego_speed_mps") or []
    times=lidar.get("timestamps") or []
    geo=lidar.get("ego_geometry") or {}
    positions=dict(zip(geo.get("frames",[]),geo.get("positions",[])))
    previous_point=heading=None
    result=[]
    for frame in frames:
        if not frame.get("readable"):
            raise ValueError("missing frame")
        values=[frame.get("luma",0)/255,frame.get("sky",0)/255]
        for kind in ("person","bicycle","motorcycle","car","truck","bus","traffic light"):
            matches=[d for d in frame["objects"] if d["label"]==kind and d.get("score",0)>=.35
                     and not d.get("visual_rejection")]
            matches.sort(key=lambda d:(abs(d["box"][0]+d["box"][2]-1),-d["score"]))
            values.append(min(10,len(matches))/10)
            for i in range(2):
                if i>=len(matches):
                    values.extend([0.]*5)
                    if context is not None:
                        values.extend([0.,0.])
                else:
                    x,y,u,v=matches[i]["box"]
                    values.extend([(x+u)/2,v,u-x,v-y,matches[i]["score"]])
                    if context is not None:
                        distance=ranges.get((frame["index"],kind,tuple(matches[i]["box"])))
                        values.extend([float(distance is not None),(distance or 0.)/250])
        if context is not None:
            index=frame["index"]
            speed=speeds[index-1] if 0<index<=len(speeds) else None
            dt=times[index]-times[index-1] if 0<index<len(times) else None
            turn=None
            if index in positions:
                point=positions[index]
                if previous_point is not None:
                    dx,dy=point[0]-previous_point[0],point[1]-previous_point[1]
                    if math.hypot(dx,dy)>.5:
                        angle=math.atan2(dy,dx)
                        if heading is not None:
                            turn=math.remainder(angle-heading,2*math.pi)
                        heading=angle
                previous_point=point
            values.extend([float(speed is not None),(speed or 0.)/70,float(dt is not None),
                           dt or 0.,float(turn is not None),(turn or 0.)/math.pi])
        if not all(math.isfinite(x) for x in values):
            raise ValueError("non-finite frame features")
        result.append(values)
    return result
