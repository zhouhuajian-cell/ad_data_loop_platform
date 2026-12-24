"""Persistent, review-only Clip searches. The browser never owns the worker."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time
import uuid

VERSION="scene-jobs-2"
PAGE=24


@contextmanager
def transaction(root):
    root=Path(root)
    with closing(sqlite3.connect(str(root/"scene-jobs.sqlite3"),timeout=8)) as db:
        db.row_factory=sqlite3.Row
        db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (
              id TEXT PRIMARY KEY, spec TEXT NOT NULL, state TEXT NOT NULL, created REAL NOT NULL,
              updated REAL NOT NULL, total INTEGER NOT NULL, visited INTEGER NOT NULL DEFAULT 0,
              found INTEGER NOT NULL DEFAULT 0, cursor TEXT NOT NULL DEFAULT '',
              details TEXT NOT NULL DEFAULT '{}', error TEXT NOT NULL DEFAULT '',
              pause INTEGER NOT NULL DEFAULT 0, token TEXT NOT NULL DEFAULT '');
            CREATE TABLE IF NOT EXISTS hits (
              job TEXT NOT NULL, uid TEXT NOT NULL, seq INTEGER NOT NULL, item TEXT NOT NULL,
              PRIMARY KEY(job,uid), UNIQUE(job,seq));
        """)
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db


def lookup(db,job):
    row=db.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone()
    if not row:
        raise ValueError("未找到场景挖掘任务")
    return row


def summary(row):
    spec=json.loads(row["spec"])
    details=json.loads(row["details"])
    return dict(id=row["id"],project=spec["project"],query=spec["query"],requested=spec["mode"],
                path=spec.get("path",""),indexing=bool(spec.get("path") and not row["total"]),
                files=spec.get("files",0),indexed=spec.get("indexed",0),skipped_images=spec.get("skipped_images",0),
                continuous=spec["continuous"],created=row["created"],updated=row["updated"],
                state=row["state"],total=row["total"],visited=row["visited"],found=row["found"],
                mode=details.get("mode"),stopping=bool(row["pause"]),error=row["error"],
                review_only=True,version=spec["version"])


def details(db,row,page):
    if type(page)!=int or not 1<=page<=1000000:
        raise ValueError("无效页码")
    results=db.execute("SELECT item FROM hits WHERE job=? ORDER BY seq LIMIT ? OFFSET ?",
                       (row["id"],PAGE,(page-1)*PAGE))
    return dict(ok=True,task=summary(row),page=page,size=PAGE,
                items=[json.loads(x["item"]) for x in results],**json.loads(row["details"]))


def create(db,root,body):
    if __package__:
        from .scene_language import plan_scene
    else:
        from scene_language import plan_scene
    plan=plan_scene(body.get("query"))
    project=body.get("project")
    mode=body.get("mode","auto")
    path=body.get("path","")
    if path:
        from scene_source import normalize
        source=normalize(path)
        path=str(source)
        project="路径索引·"+source.name[:52]
        mode="raw" if body.get("refresh") is True else "indexed"
    continuous=body.get("continuous",False)
    if (not isinstance(project,str) or not project.strip() or len(project)>160 or
            mode not in ("auto","vote","ground","evidence","raw","indexed") or type(continuous)!=bool):
        raise ValueError("无效的项目或挖掘模式")
    total=0
    if not path:
        with closing(sqlite3.connect((Path(root)/"clips.db").resolve().as_uri()+"?mode=ro",uri=True)) as source:
            total=source.execute("SELECT count(*) FROM clips WHERE project=? AND active=1",(project,)).fetchone()[0]
    if not total and not path:
        raise ValueError("所选项目没有可查询的 Clip")
    spec=dict(version=VERSION,project=project,path=path,query=body["query"],mode=mode,continuous=continuous,
              plan_id=plan["plan_id"],pin=os.environ.get("SCENE_HUB_SHA256",""))
    job=uuid.uuid4().hex
    now=time.time()
    db.execute("INSERT INTO jobs (id,spec,state,created,updated,total) VALUES (?,?,?,?,?,?)",
               (job,json.dumps(spec),"paused",now,now,total))
    return job


def save_batch(db,row,data,initial,continuous):
    if not data.get("review_only") or any(e.get("training_eligible") is not False for e in data["items"]):
        raise ValueError("非复核候选禁止入库")
    spec=json.loads(row["spec"])
    previous=json.loads(row["details"])
    if data["plan"]["plan_id"]!=spec["plan_id"] or (previous and previous["plan_id"]!=data["plan_id"]):
        raise ValueError("任务版本或执行条件变更，禁止混用")
    if data["next"] and data["next"]<=row["cursor"]:
        raise ValueError("无效的续查位置")
    count=row["found"]
    for e in data["items"]:
        db.execute("INSERT INTO hits VALUES(?,?,?,?)",(row["id"],e["uid"],count,json.dumps(e)))
        count+=1
    meta={key:data[key] for key in ("mode","model","plan","plan_id","label")}
    meta["warnings"]=list(dict.fromkeys(previous.get("warnings",[])+data["warnings"]))
    meta["coverage"]=previous.get("coverage",{})
    for k,v in data["coverage"].items():
        meta["coverage"][k]=meta["coverage"].get(k,0)+v
    state="done" if not data["next"] else "paused" if (
        row["pause"] or not continuous or count-initial>=100) else "running"
    db.execute("""UPDATE jobs SET found=?,visited=?,details=?,updated=?,cursor=?,state=?,pause=0 WHERE id=?""",
               (count,meta["coverage"]["visited"],json.dumps(meta),time.time(),data["next"],state,row["id"]))
    return state


def fail(root,job,token,error):
    with transaction(root) as db:
        db.execute("""UPDATE jobs SET state='failed',pause=0,updated=?,error=?
                   WHERE id=? AND token=? AND state IN ('queued','running')""",
                   (time.time(),str(error)[:220],job,token))


def run(root,job,token):
    from perception_engine import search_page
    with transaction(root) as db:
        row=lookup(db,job)
        if row["token"]!=token or row["state"]!="queued":
            return
        initial=row["found"]
        db.execute("UPDATE jobs SET state='running',updated=? WHERE id=?",(time.time(),job))
    spec=json.loads(row["spec"])
    if spec["version"]!=VERSION or spec["pin"]!=os.environ.get("SCENE_HUB_SHA256",""):
        raise ValueError("运行版本与任务不一致")
    if not row["total"] and spec.get("path"):
        from scene_source import prepare
        class Interrupted(Exception):
            pass
        last=0.
        def progress(n,total):
            nonlocal last
            if time.monotonic()-last<.6 and (not total or n!=total):return
            last=time.monotonic()
            with transaction(root) as db:
                current=lookup(db,job)
                if current["token"]!=token or current["state"]!="running" or current["pause"]:
                    raise Interrupted()
                spec.update(indexed=n,files=total)
                db.execute("UPDATE jobs SET spec=?,updated=? WHERE id=?",(json.dumps(spec),time.time(),job))
        try:
            project,total,files,skipped=prepare(spec["path"],progress)
        except Interrupted:
            with transaction(root) as db:
                db.execute("UPDATE jobs SET state='paused',pause=0 WHERE id=? AND token=? AND state='running'",(job,token))
            return
        spec.update(project=project,indexed=files,files=files,skipped_images=skipped)
        with transaction(root) as db:
            db.execute("UPDATE jobs SET spec=?,total=?,updated=? WHERE id=? AND token=? AND state='running'",
                       (json.dumps(spec),total,time.time(),job,token))
    while True:
        with transaction(root) as db:
            row=lookup(db,job)
            if row["token"]!=token or row["state"]!="running":
                return
            if row["pause"]:
                db.execute("UPDATE jobs SET state='paused',pause=0,updated=? WHERE id=?",(time.time(),job))
                return
        spec=json.loads(row["spec"])
        if spec["version"]!=VERSION or spec["pin"]!=os.environ.get("SCENE_HUB_SHA256",""):
            raise ValueError("运行版本与任务不一致")
        previous=json.loads(row["details"])
        request=dict(project=spec["project"],query=spec["query"],mode=previous.get("mode",spec["mode"]),
                     cursor=row["cursor"],plan_id=previous.get("plan_id"))
        data=search_page(root,request)
        with transaction(root) as db:
            current=lookup(db,job)
            if current["token"]!=token or current["state"]!="running":
                return
            if save_batch(db,current,data,initial,spec["continuous"])!="running":
                return
        time.sleep(.3)


def raw_vote(root,body):
    """Only explicit human votes. Reopen the exact raw frames before saving."""
    import model_feedback
    import scene_search
    import clip_flow
    uid=clip_flow.ids_checked(body.get("ids"))[0]
    with transaction(root) as db:
        row=lookup(db,body.get("job"))
        item=db.execute("SELECT item FROM hits WHERE job=? AND uid=?",(row["id"],uid)).fetchone()
        if not item:
            raise ValueError("候选不存在")
        hit=json.loads(item[0])
        meta=json.loads(row["details"])
    raw=hit.get("raw_ref")
    if not raw or body.get("label")!=meta["label"] or body.get("evidence_revision")!=hit["evidence_revision"]:
        raise ValueError("任务或版本不一致")
    with closing(sqlite3.connect((Path(root)/"clips.db").resolve().as_uri()+"?mode=ro",uri=True)) as source:
        source.row_factory=sqlite3.Row
        clip=source.execute("""SELECT c.src_hash,c.video,d.payload FROM clips c JOIN detail d USING(id)
            WHERE c.active=1 AND c.id=? AND c.src_hash=? AND c.project=?""",
            (uid,raw["source"],summary(row)["project"])).fetchone()
        if not clip:
            raise ValueError("原片段已变化")
        paths=scene_search.mining._unpack(clip["payload"])["frame_paths"]
    ids,videos,held=scene_search.reserved(Path(root))
    if uid in ids or scene_search.digest(clip["video"]) in videos or held.intersection(raw["frames"]):
        raise ValueError("冻结数据禁止回流")
    if len(raw["frames"])!=len(paths):
        raise ValueError("原始帧数已变化")
    frames=[]
    for i,(path,sha) in enumerate(zip(paths,raw["frames"])):
        if scene_search.ce.Detector.read_versioned(path)[2]!=sha:
            raise ValueError("原始图像已变化，请重新挖掘")
        frames.append(dict(readable=True,index=i,source_sha256=sha))
    owner=raw.get("asset_clip") or uid
    revision=model_feedback.event(root,owner,clip,hit["evidence_revision"],frames,
                                 dict(body,scene_query=summary(row)["query"]),raw=True)
    return dict(ok=True,task=summary(row),revision=revision)


def handle(root,body):
    action=body.get("job_action")
    if action=="raw_vote":
        return raw_vote(root,body)
    job=body.get("job")
    with transaction(root) as db:
        db.execute("""UPDATE jobs SET state='failed',error='工作进程超时，请从已保存进度继续',pause=0
                   WHERE state IN ('running','queued') AND updated<?""",(time.time()-900,))
        if action=="list":
            return dict(ok=True,tasks=[summary(r) for r in db.execute("SELECT * FROM jobs ORDER BY created DESC")])
        if action=="delete":
            targets=body.get("jobs",[job])
            if (not isinstance(targets,list) or not 1<=len(targets)<=100 or
                    any(not isinstance(x,str) or not re.fullmatch("[0-9a-f]{32}",x) for x in targets)):
                raise ValueError("无效的挖掘任务编号")
            for key in set(targets):
                if lookup(db,key)["state"] not in ("paused","done","failed"):
                    raise ValueError("请先暂停正在运行的场景任务，再删除")
            for key in set(targets):
                db.execute("DELETE FROM hits WHERE job=?",(key,))
                db.execute("DELETE FROM jobs WHERE id=?",(key,))
            return dict(ok=True,deleted=list(dict.fromkeys(targets)),tasks=[])
        if action=="start":
            job=create(db,root,body)
        if not isinstance(job,str) or not re.fullmatch("[0-9a-f]{32}",job):
            raise ValueError("无效的挖掘任务编号")
        row=lookup(db,job)
        if action=="pause" and row["state"] in ("queued","running"):
            db.execute("UPDATE jobs SET pause=1 WHERE id=?",(job,))
            row=lookup(db,job)
        if action in ("detail","pause"):
            return details(db,row,body.get("page",1))
        if action not in ("start","resume") or row["state"] not in ("paused","failed"):
            raise ValueError("任务已结束或正在运行")
        if db.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]>=2:
            raise ValueError("有两个场景任务正在执行，请稍后再试")
        spec=json.loads(row["spec"])
        if type(body.get("continuous"))==bool:
            spec["continuous"]=body["continuous"]
        token=uuid.uuid4().hex
        db.execute("""UPDATE jobs SET state='queued',pause=0,updated=?,error='',token=?,spec=? WHERE id=?""",
                   (time.time(),token,json.dumps(spec),job))
    try:
        subprocess.Popen([sys.executable,"-IB",str(Path(__file__).resolve()),str(Path(root).resolve()),job,token],
                         start_new_session=True,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    except OSError as exc:
        fail(root,job,token,exc)
    with transaction(root) as db:
        return details(db,lookup(db,job),body.get("page",1))


if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    root,job,token=sys.argv[1:]
    try:
        run(Path(root),job,token)
    except Exception as exc:
        fail(root,job,token,exc)
