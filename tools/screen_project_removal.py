"""Delete only validated, project-owned task folders. Shared indexes remain in place."""
from contextlib import ExitStack,contextmanager
from pathlib import Path
import hashlib,json,os,re,uuid

_JOB=re.compile(r"[a-f0-9]{32}")
_FILES=set("""config.json status.json search-options.json rows.json approved.json excluded.json worker.log
stop pause review.lock resume.sqlite3 resume.next resume.next-journal road-plan.json
sk_checkpoint.json face-review.json fine35.lock fine35-priority.json""".split())
_FILES.update(n+s for n in ("fine35-2.sqlite3","fine35.sqlite3","sign-faces.sqlite3","tsr-human.sqlite3")
              for s in ("","-wal","-shm","-journal"))
_DIRS={"selections":re.compile(r"[a-f0-9]{32}\.json"),"face-work":re.compile(r"(?:triage|labels)\.json")}

def source_key(project):
    dirs=project.get("directories") or [project.get("directory") or ""]
    identity=[project.get("project") or "",sorted(set(v for v in dirs if v))]
    return hashlib.sha256(json.dumps(identity,ensure_ascii=False).encode()).hexdigest()

def _check(p,root,folder=False):
    if (p.is_symlink() or (not p.is_dir() if folder else not p.is_file()) or
            p.stat().st_dev!=root.stat().st_dev or p.is_mount() or
            (not folder and p.stat().st_nlink!=1)):
        raise ValueError("任务路径异常，未删除项目")

def members(root,key):
    import tempfile
    if root!=Path("/data/avsynth/state/frame_screen") and Path(tempfile.gettempdir()).resolve() not in root.parents:
        raise ValueError("只能清理服务器本地的清洗任务目录")
    if not root.is_absolute() or root.resolve()!=root:
        raise ValueError("任务目录未通过本地路径校验")
    found=[]
    for d in sorted(root.iterdir()):
        if not _JOB.fullmatch(d.name):continue
        _check(d,root,True)
        config=d/"config.json"
        status=d/"status.json"
        if config.is_symlink() or status.is_symlink():raise ValueError("任务记录链接异常")
        if not (config.exists() or status.exists()):continue
        snapshots=[]
        for file in (config,status):
            if not file.exists():continue
            _check(file,root)
            doc=json.loads(file.read_bytes())
            snapshots.append(doc if file==config else doc["config"])
        if not any(c.get("group")==key for c in snapshots):continue
        if (len(snapshots)!=2 or doc.get("id")!=d.name or
                any(c.get("group")!=key or c.get("mode") not in ("image","object") for c in snapshots)):
            raise ValueError("任务 "+d.name[:10]+" 的项目归属不一致，未删除")
        found.append((d,doc))
    return found

def preview(root,project):
    jobs=members(root,project["id"])
    ids=[d.name for d,_ in jobs]
    signature=hashlib.sha256(json.dumps([project,ids],sort_keys=True).encode()).hexdigest()
    return dict(id=project["id"],count=len(ids),confirmation=signature)

@contextmanager
def submission(root):
    import fcntl
    root.mkdir(exist_ok=True,parents=True)
    with (root/"projects.lock").open("a") as guard:
        fcntl.flock(guard,fcntl.LOCK_SH)
        yield

def _inventory(d,root):
    entries=[]
    for p in d.iterdir():
        if p.name in _FILES:
            _check(p,root)
            entries.append(p.relative_to(d))
        elif p.name in _DIRS:
            _check(p,root,True)
            for sub in p.iterdir():
                if not _DIRS[p.name].fullmatch(sub.name):raise ValueError("任务内含未知文件，未删除")
                _check(sub,root)
                entries.append(sub.relative_to(d))
        else:raise ValueError("任务 "+d.name[:10]+" 含未识别产物，未删除")
    return entries

def _lock(d,name,stack):
    import fcntl
    p=d/name
    if p.is_symlink():raise ValueError("锁路径异常")
    if not p.exists() and name!="review.lock":return
    stream=stack.enter_context(p.open("a"))
    try:fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:raise ValueError("任务 "+d.name[:10]+" 正在复核或写入，请稍后再试")

def remove(root,data,key,token,dump):
    """Caller holds projects.lock exclusively. No recursion through source paths."""
    check=preview(root,data[key])
    if token!=check["confirmation"]:
        raise ValueError("项目或任务列表已变化，请刷新后重新确认删除")
    jobs=members(root,key)
    old=data[key]
    if old.get("id")!=key or key=="legacy":raise ValueError("项目身份异常")
    removed=dict(id=key,deleted=True,cache_source=source_key(old),deleted_count=len(jobs),
                 generation=uuid.uuid4().hex)
    with ExitStack() as locks:
        inventories={}
        for d,record in jobs:
            _inventory(d,root)
            for name in ("review.lock","fine35.lock"):_lock(d,name,locks)
            current=json.loads((d/"status.json").read_bytes())
            if (current.get("state") not in {"stopped","empty","review","ready","delivered","failed"}
                    or current.get("id")!=d.name or current["config"].get("group")!=key):
                raise ValueError("请先停止运行、排队、暂停或打包中的任务 "+d.name[:10])
            inventories[d.name]=_inventory(d,root)
        if preview(root,old)!=check:raise ValueError("任务列表已变化，请重新确认")
        staging=root/(".removing-"+uuid.uuid4().hex)
        staging.mkdir(mode=0o700)
        moved=[]
        try:
            for d,_ in jobs:
                os.rename(d,staging/d.name)
                moved.append(d)
            dump(root/"projects.json",dict(data,**{key:removed}))
        except BaseException:
            for d in reversed(moved):os.rename(staging/d.name,d)
            staging.rmdir()
            raise
        data[key]=removed
        for name,files in inventories.items():
            d=staging/name
            for rel in files:(d/rel).unlink()
            for child in _DIRS:
                if (d/child).exists():(d/child).rmdir()
            d.rmdir()
        staging.rmdir()
    return removed
