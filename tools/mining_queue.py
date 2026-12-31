#!/usr/bin/python3
"""Two GPU-aware process leases for platform object and Clip mining. Workers retain their own GPU lock."""
import fcntl
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from contextlib import closing, contextmanager, ExitStack

VERSION = "mining-queue-1.3"
MONITOR_DOWN = "显存监测不可用，暂缓启动"
ALERT_SECONDS = 30
PYTHON = "/opt/ad_mining/venv/bin/python"


def wait_note(root, key, now):
    try:
        data=json.loads((root/".mining-wait").read_bytes())
        if (data["job"]==key and isinstance(data["reason"],str)
                and 0<=now-data["time"]<20):
            if data["reason"]==MONITOR_DOWN:
                if not (0<=data["since"]<=data["time"]<=data["retry_at"]<=data["time"]+10
                        and type(data["failures"]) is int and data["failures"]>=1):
                    return {}
            return data
    except (FileNotFoundError,ValueError,KeyError,TypeError):
        pass
    return {}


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
            cfg=s["config"]
            at=float(s.get("queued_at",s["created"]))
            if not 0<=at<1e12:
                continue
            rows.append(dict(job=path.parent.name,kind="指定物体",state=s["state"],
                             name=cfg.get("task_name") or cfg.get("target") or "、".join(cfg["labels"]),
                             at=at,unit="帧",done=int(s["scanned"]),
                             total=int(s.get("planned") or 0),reason=""))
        except (FileNotFoundError,ProcessLookupError,ValueError,KeyError,TypeError,OverflowError):
            # A partial status record must not invalidate other rows. The active
            # worker's kernel lease stays authoritative even when it is omitted.
            continue
    rows.sort(key=lambda r:(r["state"]!="running",r["at"]))
    waiting = 0
    for item in rows:
        if item["state"]=="queued":
            waiting += 1
            item["position"] = waiting
    rows_waiting=[r for r in rows if r["state"]=="queued"]
    if rows_waiting:
        now=time.time()
        note=wait_note(root,rows_waiting[0]["job"],now)
        if note:
            rows_waiting[0]["reason"]=note["reason"]
            if note["reason"]==MONITOR_DOWN:
                elapsed=int(now-note["since"])
                rows_waiting[0].update(monitor_seconds=elapsed,monitor_alert=elapsed>=ALERT_SECONDS)
    return rows


def hub_fraction(pid):
    # Read the service's limit, not the submitting panel's environment.
    env = Path("/proc/%d/environ" % pid).read_bytes().split(b"\0")
    value = next((item.split(b"=",1)[1] for item in env
                  if item.startswith(b"PERCEPTION_GPU_FRACTION=")), b".78")
    fraction = float(value)
    if not 0 < fraction <= 1:
        raise ValueError("invalid GPU memory budget")
    return fraction


def hub_residency(rows):
    """Charge one shared model budget for a hub and its exclusive vote worker."""
    hub = child = None
    seen = set()
    for line in rows.splitlines():
        pid, mib = map(int, line.split(","))
        if pid <= 0 or mib < 0 or pid in seen:
            raise ValueError("invalid GPU process record")
        seen.add(pid)
        try:
            argv = Path("/proc/%d/cmdline" % pid).read_bytes().split(b"\0")
        except FileNotFoundError:
            continue  # Process exited; its memory is not credited.
        scripts = [i for i, arg in enumerate(argv) if arg.endswith(b"/perception_hub.py")]
        if not scripts:
            continue
        if len(scripts) != 1:
            raise ValueError("ambiguous hub invocation")
        i = scripts[0]
        if argv[i+1:i+2] == [b"--vote"]:
            if child is not None:
                raise ValueError("multiple vote workers")
            child = (pid, argv[i], mib)
        else:
            if hub is not None:
                raise ValueError("multiple independent hubs")
            hub = (pid, argv[i], mib)

    if child is None:
        return (hub_fraction(hub[0]), hub[2]) if hub else (None, 0)
    if hub is None or hub[1] != child[1]:
        raise ValueError("unmatched vote worker")
    status = Path("/proc/%d/status" % child[0]).read_bytes()
    parents = [int(s[5:]) for s in status.splitlines() if s.startswith(b"PPid:")]
    if parents != [hub[0]]:
        raise ValueError("vote worker does not belong to hub")
    # The hub serializes inference and closes the vote worker before switching
    # to normal models. Both allocations are already excluded from free VRAM.
    return hub_fraction(hub[0]), hub[2] + child[2]


def memory_wait(vote):
    # Reserve the cold-start budget before a Hub PID appears in nvidia-smi.
    # Votes evict the normal models and need their own independent floor.
    def query(arg):
        return subprocess.check_output(["nvidia-smi","-i","0","--query-"+arg,
            "--format=csv,noheader,nounits"],timeout=3,text=True).strip()
    try:
        total,free=map(int,query("gpu=memory.total,memory.free").split(","))
        if total <= 0 or not 0 <= free <= total:
            return MONITOR_DOWN
        fraction,used=hub_residency(query("compute-apps=pid,used_memory"))
        if used > total:
            return MONITOR_DOWN
        budget=max(fraction or .78, .78 if vote else 0)
        required=max(2048,int(total*budget)+1536-used)
        return "" if free>=required else "等待显存 · 可用 %d / 需 %d MiB"%(free,required)
    except (OSError,ValueError,subprocess.SubprocessError):
        return MONITOR_DOWN


LIMIT = 2


def slots(root, stack):
    # A live kernel lock, not a PID or a stale status file, owns a slot.
    owners = set()
    free = []
    for number in range(LIMIT):
        slot = stack.enter_context((root / (".mining-slot-%d" % number)).open("a+"))
        try:
            fcntl.flock(slot, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            slot.seek(0)
            owners.add(slot.read().strip())
        else:
            free.append(slot)
    return owners, free


def active_keys(root):
    with ExitStack() as stack:
        return slots(Path(root), stack)[0]


def claim(root, key, stack):
    # Shared compatibility fence waits for any pre-upgrade worker to exit.
    fence = stack.enter_context((root / ".mining.lock").open("a"))
    with (root / ".mining-admit").open("a") as gate:
        try:
            fcntl.flock(fence, fcntl.LOCK_SH | fcntl.LOCK_NB)
            fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return None
        owners, free = slots(root, stack)
        if not free or key in owners:
            return None
        rows = snapshot(root)
        waiting = [r for r in rows if r.get("state","queued")=="queued" and r["job"] not in owners]
        if not waiting or waiting[0]["job"] != key:
            return None
        rows = waiting
        previous=wait_note(root,key,time.time())
        if previous.get("reason")==MONITOR_DOWN and time.time()<previous["retry_at"]:
            return None
        reason=memory_wait(rows[0].get("vote",False))
        note=root/".mining-wait"
        if reason:
            temp=note.with_suffix(".tmp")
            now=time.time()
            data=dict(job=key,time=now,reason=reason)
            if reason==MONITOR_DOWN:
                if previous.get("reason")!=MONITOR_DOWN:
                    previous={}
                since=previous.get("since",now)
                failures=previous.get("failures",0)+1
                delay=min(10,2**min(failures,4))
                elapsed=int(now-since)
                if elapsed<ALERT_SECONDS:
                    delay=min(delay,ALERT_SECONDS-elapsed)
                data.update(since=since,failures=failures,retry_at=now+delay,
                            monitor_seconds=elapsed,monitor_alert=elapsed>=ALERT_SECONDS)
            temp.write_text(json.dumps(data))
            os.replace(temp,note)
            return None
        note.unlink(missing_ok=True)
        slot = free.pop(0)
        for unused in free:
            unused.close()
        slot.seek(0)
        slot.truncate()
        slot.write(key)
        slot.flush()
        # launch() carries both locks through exec; scene workers keep them in-process.
        slot.fence = fence
        return slot


@contextmanager
def permit(root, key):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    with ExitStack() as stack:
        slot = claim(root, key, stack)
        if slot is None:
            yield None
            return
        os.environ["ADLOOP_MINING_SLOT"] = str(slot.fileno())
        try:
            yield slot
        finally:
            os.environ.pop("ADLOOP_MINING_SLOT", None)


def launch():
    worker,key,action=sys.argv[1:]
    folder=Path.cwd()
    if folder.name!=key or Path(worker).name!="frame_screen.py":
        raise ValueError("invalid frame worker")
    args=[PYTHON,worker,key,action]
    cfg=json.loads((folder/"config.json").read_bytes()) if action=="search" else {}
    if cfg.get("mode")!="object":
        os.execv(PYTHON,args)
    if cfg.get("road_sampling"):
        args.insert(1,str(Path(__file__).resolve().with_name("road_sampling.py")))
    # Both wrappers own the worker entry point. Road sampling uses its pinned worker.
    elif os.getenv("FRAME_INFERENCE_CACHE","1")!="0":
        args.insert(1,str(Path(__file__).resolve().with_name("frame_cached_worker.py")))
    root=folder.parent.parent/"clip_flow"
    while True:
        if (folder/"stop").exists():
            os.execv(PYTHON,args)  # native worker finalizes cancellation before GPU access
        with permit(root,key) as lock:
            if lock is not None:
                os.set_inheritable(lock.fileno(),True)
                os.set_inheritable(lock.fence.fileno(),True)
                os.execv(PYTHON,args)  # preserve PID, pinned interpreter and original worker
        time.sleep(2)


if __name__=="__main__":
    launch()
