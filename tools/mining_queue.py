#!/usr/bin/python3
"""One process lease for platform object and Clip mining. Workers retain their own GPU lock."""
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from contextlib import closing, contextmanager

VERSION = "mining-queue-1"
PYTHON = "/opt/ad_mining/venv/bin/python"


def snapshot(root, db=None):
    root = Path(root)
    file = root/"scene-jobs.sqlite3"
    if db is None and file.exists():
        with closing(sqlite3.connect(file.resolve().as_uri()+"?mode=ro", uri=True)) as conn:
            conn.row_factory = sqlite3.Row
            return snapshot(root, conn)
    rows = []
    if db is not None and db.execute("SELECT 1 FROM sqlite_master WHERE name='jobs'").fetchone():
        for r in db.execute("SELECT rowid,* FROM jobs WHERE state IN ('running','queued') ORDER BY rowid"):
            spec = json.loads(r["spec"])
            indexing = bool(spec.get("path") and not r["total"])
            rows.append(dict(job="scene:"+r["id"], kind="Clip", name=spec["query"],
                             state=r["state"], at=spec.get("queued_at",r["updated"]),
                             vote=spec.get("vote",spec["mode"]=="vote"), unit="文件" if indexing else "段",
                             done=spec.get("indexed",0) if indexing else r["visited"],
                             total=spec.get("files",0) if indexing else r["total"],
                             reason="等待 GPU" if json.loads(r["details"]).get("waiting_gpu") else ""))
    for path in (root.parent/"frame_screen").glob("*/status.json"):
        try:
            s = json.loads(path.read_bytes())
            if s["state"] not in ("running","queued") or s["config"]["mode"]!="object":
                continue
            if path.parent.name.encode() not in Path("/proc/%d/cmdline"%s["pid"]).read_bytes():
                continue
        except (FileNotFoundError,ProcessLookupError):
            continue
        cfg = s["config"]
        rows.append(dict(job=path.parent.name,kind="指定物体",state=s["state"],
                         name=cfg.get("task_name") or cfg.get("target") or "、".join(cfg["labels"]),
                         at=s.get("queued_at",s["created"]),unit="帧",done=s["scanned"],
                         total=s.get("planned") or 0,reason=""))
    rows.sort(key=lambda r:(r["state"]!="running",r["at"]))
    waiting = 0
    for item in rows:
        if item["state"]=="queued":
            waiting += 1
            item["position"] = waiting
    if rows and rows[0]["state"]=="queued":
        try:
            note=json.loads((root/".mining-wait").read_bytes())
            if note["job"]==rows[0]["job"] and time.time()-note["time"]<10:
                rows[0]["reason"]=note["reason"]
        except FileNotFoundError:
            pass
    return rows


def memory_wait(vote):
    # The hub caps its standard allocator at 54%. Count its existing allocation
    # only once. The exclusive vote worker replaces the standard model cache.
    def query(arg):
        return subprocess.check_output(["nvidia-smi","-i","0","--query-"+arg,
            "--format=csv,noheader,nounits"],timeout=3,text=True).strip()
    try:
        total,free=map(int,query("gpu=memory.total,memory.free").split(","))
        used=0
        for line in query("compute-apps=pid,used_memory").splitlines():
            pid,mib=map(int,line.split(","))
            try:
                cmd=Path("/proc/%d/cmdline"%pid).read_bytes().split(b"\0")
            except FileNotFoundError:
                continue
            if any(p.endswith(b"/perception_hub.py") for p in cmd):
                used+=mib
        required=max(2048,int(total*(.78 if vote else .54))+1536-used)
        return "" if free>=required else "等待显存 · 可用 %d / 需 %d MiB"%(free,required)
    except (OSError,ValueError,subprocess.SubprocessError):
        return "显存监测不可用，暂缓启动"


@contextmanager
def permit(root,key):
    root=Path(root)
    root.mkdir(parents=True,exist_ok=True)
    with (root/".mining.lock").open("a") as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            yield None
            return
        rows=snapshot(root)
        if not rows or rows[0]["job"]!=key:
            yield None
            return
        reason=memory_wait(rows[0].get("vote",False))
        note=root/".mining-wait"
        if reason:
            temp=note.with_suffix(".tmp")
            temp.write_text(json.dumps(dict(job=key,time=time.time(),reason=reason)))
            os.replace(temp,note)
            yield None
            return
        note.unlink(missing_ok=True)
        yield lock


def launch():
    worker,key,action=sys.argv[1:]
    folder=Path.cwd()
    if folder.name!=key or Path(worker).name!="frame_screen.py":
        raise ValueError("invalid frame worker")
    args=[PYTHON,worker,key,action]
    if action!="search" or json.loads((folder/"config.json").read_bytes())["mode"]!="object":
        os.execv(PYTHON,args)
    root=folder.parent.parent/"clip_flow"
    while True:
        if (folder/"stop").exists():
            os.execv(PYTHON,args)  # native worker finalizes cancellation before GPU access
        with permit(root,key) as lock:
            if lock is not None:
                os.set_inheritable(lock.fileno(),True)
                os.execv(PYTHON,args)  # preserve PID, pinned interpreter and original worker
        time.sleep(2)


if __name__=="__main__":
    launch()
