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

if __name__=="__main__":
    sys.path.insert(0,str(Path(__file__).resolve().parent))
if __package__:
    from . import mining_queue, scene_diversity as diversity
else:
    import mining_queue, scene_diversity as diversity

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
            CREATE TABLE IF NOT EXISTS goal_keys(job TEXT,content TEXT,PRIMARY KEY(job,content));
        """)
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db


def lookup(db,job):
    row=db.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone()
    if not row:
        raise ValueError("未找到场景挖掘任务")
    return row


def summary(row,positions=None):
    spec=json.loads(row["spec"])
    details=json.loads(row["details"])
    goal=spec.get("goal",0)
    counted=details.get(spec.get("basis","candidates"),row["found"])
    return dict(id=row["id"],project=spec["project"],query=spec["query"],requested=spec["mode"],
                goal=goal,basis=spec.get("basis","candidates"),counted=counted,
                confirmed=details.get("confirmed",0),rejected=details.get("rejected",0),
                waiting_gpu=bool(row["state"]=="running" and details.get("waiting_gpu")),
                remaining=max(0,goal-counted),reason=details.get("reason",""),
                goal_met=bool(goal and counted>=goal),dense=spec.get("dense",False),
                sampling=spec.get("sampling"),
                queue_position=(positions or {}).get(row["id"]),
                paths=spec.get("path","").splitlines(),
                path=spec.get("path",""),indexing=bool(spec.get("path") and not row["total"]),
                files=spec.get("files",0),indexed=spec.get("indexed",0),skipped_images=spec.get("skipped_images",0),
                continuous=spec["continuous"],created=row["created"],updated=row["updated"],
                state=row["state"],total=row["total"],visited=row["visited"],found=row["found"],
                mode=details.get("mode"),stopping=bool(row["pause"]),error=row["error"],
                review_only=True,version=spec["version"])


def positions(queue):
    return {r["job"][6:]:r.get("position") for r in queue if r["kind"]=="Clip"}


def details(db,row,page):
    if type(page)!=int or not 1<=page<=1000000:
        raise ValueError("无效页码")
    results=db.execute("SELECT item FROM hits WHERE job=? ORDER BY seq LIMIT ? OFFSET ?",
                       (row["id"],PAGE,(page-1)*PAGE))
    order={}
    if row["state"]=="queued":
        root=Path(db.execute("PRAGMA database_list").fetchone()[2]).parent
        order=positions(mining_queue.snapshot(root,db))
    return dict(ok=True,task=summary(row,order),page=page,size=PAGE,
                items=[json.loads(x["item"]) for x in results],**json.loads(row["details"]))


def goal_query(body):
    query=body.get("query")
    goal=body.get("goal",0)
    basis=body.get("basis","candidates")
    if type(goal)!=int or not 0<=goal<=1000000 or basis not in ("candidates","confirmed"):
        raise ValueError("目标数量需为 1 到 100 万的整数，留空表示遍历全部")
    if isinstance(query,str):
        m=re.fullmatch(r"\s*(?:(?:请|帮我|给我|我要|我想|找出|寻找|查找|找|搜索|挖掘|收集)\s*)*([1-9][0-9]{0,6})\s*(?:段|条|个)\s*(.+?)\s*",query)
        if m and (not re.search(r"\d+\s*个",query) or m[2].endswith(("场景","片段","视频","样本"))
                  or int(m[1])>9):
            if int(m[1])>1000000 or goal and int(m[1])!=goal:
                raise ValueError("描述中的目标数量与设置不一致或超出范围")
            goal=int(m[1])
            query=re.sub(r"(?:的)?(?:视频|样本|片段)$","",m[2])
    return query,goal,basis


def create(db,root,body):
    if __package__:
        from .scene_language import plan_scene
    else:
        from scene_language import plan_scene
    query,goal,basis=goal_query(body)
    plan=plan_scene(query)
    project=body.get("project")
    mode=body.get("mode","auto")
    path=body.get("paths",body.get("path",""))
    sampling=None
    if path:
        from scene_source import normalize_paths
        from scene_assets import sampling_spec
        sampling=sampling_spec(body.get("sampling"))
        sources=normalize_paths(path)
        path="\n".join(map(str,sources))
        project="路径索引·"+sources[0].name[:52]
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
    dense=sampling==dict(unit="frames",value=1)
    spec=dict(version=VERSION,project=project,path=path,query=query,mode=mode,continuous=continuous,
              goal=goal,basis=basis,dense=dense,sampling=sampling,
              vote=mode=="vote" or (mode=="auto" and plan.get("recommended")=="vote"),
              plan_id=plan["plan_id"],pin=os.environ.get("SCENE_HUB_SHA256",""))
    if path and mode=="indexed" and all(str(p).startswith("/mnt/logs_new/") for p in sources):
        spec["country_index"]=1

    if __package__:
        from .perception_fusion import contract
    else:
        from perception_fusion import contract
    policy=contract()
    if policy and mode not in ("evidence","vote"):
        spec["shared_fusion"]=policy
    job=uuid.uuid4().hex
    now=time.time()
    db.execute("INSERT INTO jobs (id,spec,state,created,updated,total) VALUES (?,?,?,?,?,?)",
               (job,json.dumps(spec),"paused",now,now,total))
    return job


def credit(hit):
    human=hit.get("decision",hit.get("focus",{}).get("human"))
    eligible=human is True or (human is None and hit.get("vote") not in ("reject","unclear")
                              and hit.get("focus",{}).get("grade")!="uncertain")
    return dict(candidates=int(eligible),confirmed=int(human is True),rejected=int(human is False))


def save_batch(db,row,data,initial,continuous):
    if not data.get("review_only") or any(e.get("training_eligible") is not False for e in data["items"]):
        raise ValueError("非复核候选禁止入库")
    spec=json.loads(row["spec"])
    previous=json.loads(row["details"])
    if data["plan"]["plan_id"]!=spec["plan_id"] or ("plan_id" in previous and previous["plan_id"]!=data["plan_id"]):
        raise ValueError("任务版本或执行条件变更，禁止混用")
    if data["next"] and data["next"]<=row["cursor"]:
        raise ValueError("无效的续查位置")
    if data.get("fusion_shadow"):
        if not spec.get("shared_fusion") or data.get("fusion_pin")!=spec["shared_fusion"]:
            raise ValueError("影子融合版本不匹配")
        db.execute("CREATE TABLE IF NOT EXISTS fusion_shadow(job TEXT,uid TEXT,item TEXT NOT NULL,PRIMARY KEY(job,uid))")
        for event in data["fusion_shadow"]:
            if (event.get("training_eligible") is not False or event.get("review_only") is not True
                    or event.get("version")!=spec["shared_fusion"]["version"]):
                raise ValueError("融合候选不得自动计入训练或交付")
            db.execute("INSERT OR REPLACE INTO fusion_shadow VALUES(?,?,?)",(row["id"],event["uid"],json.dumps(event)))
    count=row["found"]
    goal=spec.get("goal",0)
    amounts={k:previous.get(k,0) for k in ("candidates","confirmed","rejected","duplicates","diverse_skipped")}
    max_per_src=diversity.max_per_source(goal,spec)
    src_counts={}
    item_groups={}
    if max_per_src>0 and data["items"]:
        db_list=db.execute("PRAGMA database_list").fetchone()
        job_root=Path(db_list[2]).parent if (db_list and db_list[2]) else None
        if job_root is not None:
            src_counts=diversity.count_existing_groups(db,job_root,row["id"])
            item_groups=diversity.lookup_clip_groups_batch(job_root,[e["uid"] for e in data["items"]])
    for e in data["items"]:
        if goal:
            key=e.get("match_sha") or e["uid"]
            if not db.execute("INSERT OR IGNORE INTO goal_keys VALUES(?,?)",(row["id"],key)).rowcount:
                amounts["duplicates"]+=1
                continue
            if max_per_src>0 and item_groups:
                grp=item_groups.get(e["uid"],e["uid"])
                if src_counts.get(grp,0)>=max_per_src:
                    amounts["diverse_skipped"]+=1
                    continue
                src_counts[grp]=src_counts.get(grp,0)+1
        for name,value in credit(e).items():
            amounts[name]+=value
        db.execute("INSERT INTO hits VALUES(?,?,?,?)",(row["id"],e["uid"],count,json.dumps(e)))
        count+=1
    meta={key:data[key] for key in ("mode","model","plan","plan_id","label")}
    meta.update(amounts)
    meta["warnings"]=list(dict.fromkeys(previous.get("warnings",[])+data["warnings"]))
    meta["coverage"]=previous.get("coverage",{})
    for k,v in data["coverage"].items():
        meta["coverage"][k]=meta["coverage"].get(k,0)+v
    met=bool(goal and amounts[spec["basis"]]>=goal)
    state="done" if met or not data["next"] else "paused" if (
        row["pause"] or (not goal and (not continuous or count-initial>=100))) else "running"
    meta["reason"]="goal" if met else "exhausted" if not data["next"] else "paused" if state=="paused" else ""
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
    from scene_adapter import GpuBusy
    with transaction(root) as db:
        row=lookup(db,job)
        if row["token"]!=token or row["state"]!="queued":
            return
        initial=row["found"]
        db.execute("UPDATE jobs SET state='running',updated=? WHERE id=?",(time.time(),job))
    spec=json.loads(row["spec"])
    if spec["version"]!=VERSION or spec["pin"]!=os.environ.get("SCENE_HUB_SHA256",""):
        raise ValueError("运行版本与任务不一致")
    if spec.get("shared_fusion"):
        if __package__:
            from .perception_fusion import validate
        else:
            from perception_fusion import validate
        validate(spec["shared_fusion"])
    # A changed query compiler or specialist must fail before indexing or GPU work.
    from perception_engine import plan_scene
    if plan_scene(spec["query"])["plan_id"]!=spec["plan_id"]:
        raise ValueError("场景算法版本已变化，请保留原任务并重新创建")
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
            project,total,files,skipped=prepare(spec["path"],progress,dense=spec.get("dense",False),
                                                sampling=spec.get("sampling"))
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
        request=dict(queued_mining=True,project=spec["project"],query=spec["query"],mode=previous.get("mode",spec["mode"]),
                     cursor=row["cursor"],plan_id=previous.get("plan_id"))
        if spec.get("country_index"):request["country_index"]=1
        if spec.get("tile_crowds"):request["tile_crowds"]=True

        if spec.get("shared_fusion"):
            request["fusion_pin"]=spec["shared_fusion"]
        if spec.get("goal"):
            remaining=spec["goal"]-previous.get(spec["basis"],0)
            request["size"]=min(100 if request["mode"]=="evidence" else 2,max(1,remaining))
            request["fill"]=True
        try:
            hub_pin=os.environ.get("SCENE_HUB_SHA256","")
            if hub_pin and request["mode"] in ("auto","vote"):
                if __package__:
                    from . import scene_lidar as lidar, scene_two_pass as two_pass
                else:
                    import scene_lidar as lidar, scene_two_pass as two_pass
                c_base=lidar.local_experiment()
                if c_base is not None:
                    req_plan=plan_scene(spec["query"])
                    if req_plan.get("recommended")=="vote":
                        two_pass.stage_window(Path(root),c_base,hub_pin,spec["project"],req_plan,
                                              row["cursor"],window=32,tile_crowds=bool(spec.get("tile_crowds")))
            data=search_page(root,request)
        except GpuBusy:
            with transaction(root) as db:
                current=lookup(db,job)
                if current["token"]!=token or current["state"]!="running":return
                waiting=dict(json.loads(current["details"]),waiting_gpu=True)
                db.execute("UPDATE jobs SET updated=?,details=? WHERE id=?",(time.time(),json.dumps(waiting),job))
            time.sleep(5)
            continue
        with transaction(root) as db:
            current=lookup(db,job)
            if current["token"]!=token or current["state"]!="running":
                return
            if spec.get("goal") and json.loads(current["details"]).get(spec["basis"],0)!=previous.get(spec["basis"],0):
                continue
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
    record_review(root,job=row["id"],uid=uid,body=body,revision=revision)
    return dict(ok=True,task=summary(row),revision=revision)


def record_review(root,job,uid,body,revision):
    """Keep quotas aligned with explicit human revisions without touching other jobs."""
    again=False
    with transaction(root) as db:
        row=db.execute("SELECT * FROM jobs WHERE id=?",(job,)).fetchone()
        if not row:return
        spec=json.loads(row["spec"])
        meta=json.loads(row["details"])
        if not spec.get("goal") or body.get("label")!=meta.get("label"):return
        item=db.execute("SELECT item FROM hits WHERE job=? AND uid=?",(job,uid)).fetchone()
        if not item:return
        hit=json.loads(item[0])
        if hit["evidence_revision"]!=body.get("evidence_revision") or hit.get("credit_revision",0)>=revision:return
        before=credit(hit)
        hit.update(decision={"yes":True,"no":False,"withdraw":None}[body["decision"]],credit_revision=revision)
        db.execute("UPDATE hits SET item=? WHERE job=? AND uid=?",(json.dumps(hit),job,uid))
        for k,v in credit(hit).items():
            meta[k]+=v-before[k]
        state=row["state"]
        if meta[spec["basis"]]>=spec["goal"]:
            state,meta["reason"]="done","goal"
        elif state=="done":
            if row["cursor"]:
                state,meta["reason"],again="paused","refill",True
            else:
                meta["reason"]="exhausted"
        db.execute("UPDATE jobs SET state=?,details=?,updated=? WHERE id=?",
                   (state,json.dumps(meta),time.time(),job))
    if again:
        try:
            handle(root,dict(job_action="resume",job=job))
        except ValueError:
            # A user may have resumed or removed the job after the vote committed.
            pass


def handle(root,body):
    action=body.get("job_action")
    if action=="raw_vote":
        return raw_vote(root,body)
    job=body.get("job")
    with transaction(root) as db:
        if action in ("list","detail") and db.execute(
                "SELECT 1 FROM jobs WHERE state IN ('running','queued') AND updated<? LIMIT 1",
                (time.time()-60,)).fetchone():
            wake(root,db)
        if action=="list":
            queue=mining_queue.snapshot(Path(root),db)
            order=positions(queue)
            return dict(ok=True,gpu_queue=queue,tasks=[summary(r,order) for r in db.execute("SELECT * FROM jobs ORDER BY created DESC")])
        if action=="delete":
            targets=body.get("jobs",[job])
            if (not isinstance(targets,list) or not 1<=len(targets)<=100 or
                    any(not isinstance(x,str) or not re.fullmatch("[0-9a-f]{32}",x) for x in targets)):
                raise ValueError("无效的挖掘任务编号")
            for key in set(targets):
                db.execute("DELETE FROM goal_keys WHERE job=?",(key,))
                if lookup(db,key)["state"] not in ("paused","done","failed","queued"):
                    raise ValueError("请先暂停正在运行的场景任务，再删除")
            for key in set(targets):
                if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='fusion_shadow'").fetchone():
                    db.execute("DELETE FROM fusion_shadow WHERE job=?",(key,))
                db.execute("DELETE FROM hits WHERE job=?",(key,))
                db.execute("DELETE FROM jobs WHERE id=?",(key,))
            return dict(ok=True,deleted=list(dict.fromkeys(targets)),tasks=[])
        if action=="start":
            job=create(db,root,body)
        if not isinstance(job,str) or not re.fullmatch("[0-9a-f]{32}",job):
            raise ValueError("无效的挖掘任务编号")
        row=lookup(db,job)
        if action=="pause" and row["state"] in ("queued","running"):
            if row["state"]=="queued":
                db.execute("UPDATE jobs SET state='paused',token='',updated=? WHERE id=?",(time.time(),job))
            else:
                db.execute("UPDATE jobs SET pause=1 WHERE id=?",(job,))
            row=lookup(db,job)
        if action in ("detail","pause"):
            return details(db,row,body.get("page",1))
        if action not in ("start","resume") or row["state"] not in ("paused","failed"):
            raise ValueError("任务已结束或正在运行")
        spec=json.loads(row["spec"])
        if type(body.get("continuous"))==bool:
            spec["continuous"]=body["continuous"]
        spec["queued_at"]=time.time()
        token=uuid.uuid4().hex
        db.execute("""UPDATE jobs SET state='queued',pause=0,updated=?,error='',token=?,spec=? WHERE id=?""",
                   (time.time(),token,json.dumps(spec),job))
        wake(root,db)
        return details(db,lookup(db,job),body.get("page",1))


def wake(root,db):
    import fcntl
    root=Path(root)
    # Old dispatchers have an exclusive fence. Never recover their active task.
    with (root/".scene-dispatch.lock").open("a") as fence:
        try:
            fcntl.flock(fence,fcntl.LOCK_SH|fcntl.LOCK_NB)
        except BlockingIOError:
            return
        owners=mining_queue.active_keys(root)
        for row in db.execute("SELECT id FROM jobs WHERE state='running'").fetchall():
            if "scene:"+row["id"] not in owners:
                db.execute("""UPDATE jobs SET state=CASE WHEN pause THEN 'paused' ELSE 'queued' END,
                           pause=0 WHERE id=? AND state='running'""",(row["id"],))
        needed=db.execute("SELECT count(*) FROM jobs WHERE state='queued'").fetchone()[0]
        for number in range(mining_queue.LIMIT):
            if not needed:
                return
            with (root/(".scene-worker-%d"%number)).open("a") as lock:
                try:
                    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                except BlockingIOError:
                    continue
                fd=lock.fileno()
                try:
                    subprocess.Popen([sys.executable,"-IB",str(Path(__file__).resolve()),
                                      str(root.resolve()),str(fd)],pass_fds=(fd,fence.fileno()),
                                     start_new_session=True,stdin=subprocess.DEVNULL,
                                     stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    needed-=1
                except OSError as exc:
                    raise ValueError("无法启动挖掘队列，请稍后重试") from exc


def drain(root,lock):
    with lock:
        while True:
            with transaction(root) as db:
                row=db.execute("SELECT id,token FROM jobs WHERE state='queued' ORDER BY coalesce(json_extract(spec,'$.queued_at'),updated),rowid LIMIT 1").fetchone()
                if not row:
                    lock.close()
                    return
                job,token=row
            try:
                with mining_queue.permit(root,"scene:"+job) as lease:
                    if lease is not None:
                        run(root,job,token)
                        continue
                time.sleep(2)
            except Exception as exc:
                fail(root,job,token,exc)


if __name__=="__main__":
    root,fd=sys.argv[1:]
    drain(Path(root),os.fdopen(int(fd),"a"))
