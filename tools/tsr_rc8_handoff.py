"""One-shot lease over the idle post-RC5 waiter. Never signal a trainer, inference service or scan."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from tsr_rc3_local import local_root
from tsr_country import digest
from tsr_rc5_detector import write

PARENT = "tsr45-chain1"
SUCCESSOR = "tsr67-chain1"
RC5_QUEUE = "b165e243faa14c032470f7e08e39c2897257c26bb82fa914370f942c1329c529"
SUCCESSOR_QUEUE = "e437a10c037e9a8e096e7277f033aff73e996623ab9a1f1018d863daba73d559"


def unit_value(name,key):
    return subprocess.check_output(["systemctl","show",name,"-p",key,"--value"],
                                   timeout=12,text=True).strip()


def process(pid):
    p=Path("/proc")/str(pid)
    fields=(p/"stat").read_text().rsplit(")",1)[1].split()
    return dict(pid=pid,start=fields[19],boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
                state=fields[0],cwd=str((p/"cwd").resolve(strict=True)),
                cmd=(p/"cmdline").read_bytes().decode().strip("\0").split("\0"),
                children=(p/"task"/str(pid)/"children").read_text().strip(),
                threads=len(list((p/"task").iterdir())))


def matches(old,now):
    return old["pid"]>1 and all(old[k]==now[k] for k in ("pid","start","boot","cmd","cwd"))


def idle(p, root, data):
    args=p["cmd"]
    return (p["state"] in ("S","R") and not p["children"] and p["threads"]==1 and p["cwd"]==str(root)
            and len(args)==8 and args[:3]==[sys.executable,"-Bu","tsr_rc67_chain.py"]
            and args[6:]==["--unit",PARENT]
            and data.get("stage")=="waiting_rc5" and data.get("finished")==[])


def waiter(parent, successor):
    if (digest(parent/"queue.json")!=RC5_QUEUE or digest(successor/"queue.json")!=SUCCESSOR_QUEUE
            or unit_value(PARENT,"ActiveState")!="active"):
        raise RuntimeError("unverified RC5 stage")
    pid=int(unit_value(SUCCESSOR,"MainPID"))
    if pid<=1:
        raise RuntimeError("missing waiting process")
    rec=process(pid)
    if not idle(rec,successor,json.loads((successor/"status.json").read_bytes())) or rec["cmd"][5]!=str(parent):
        raise RuntimeError("not the isolated waiting stage")
    return rec


def handoff(job, parent, successor, expected):
    if (job/"held.json").exists():
        raise ValueError("duplicate handoff")
    rec=waiter(parent,successor)
    if not matches(expected,rec):
        raise RuntimeError("different downstream job")
    pid=rec["pid"]
    write(job/"held.json",dict(identity=rec,unit=SUCCESSOR,created=time.time()))
    current=process(pid)
    if (unit_value(PARENT,"ActiveState")!="active" or not matches(rec,current)
            or not idle(current,successor,json.loads((successor/"status.json").read_bytes()))):
        raise RuntimeError("waiter moved before handoff")
    os.kill(pid,signal.SIGSTOP)
    for _ in range(100):
        p=process(pid)
        if p["state"]=="T":
            if (not matches(rec,p) or p["children"] or p["threads"]!=1
                    or json.loads((successor/"status.json").read_bytes())["stage"]!="waiting_rc5"):
                raise RuntimeError("unexpected stage transition")
            return
        time.sleep(.02)
    raise TimeoutError("waiter suspension not confirmed")


def held(job):
    lock=json.loads((job/"held.json").read_bytes())
    rec=lock["identity"]
    p=process(rec["pid"])
    return (lock["unit"]==SUCCESSOR and not (job/"released.json").exists() and matches(rec,p)
            and p["state"]=="T" and not p["children"] and p["threads"]==1
            and int(unit_value(SUCCESSOR,"MainPID"))==rec["pid"])


def release(job):
    # Called in a finally block and by ExecStopPost even when the supervisor is killed.
    f=job/"held.json"
    if not f.exists() or (job/"released.json").exists():
        return
    state=json.loads(f.read_bytes())
    rec=state["identity"]
    pid=rec["pid"]
    if (state["unit"]!=SUCCESSOR or pid<=1 or len(rec["cmd"])!=8
            or rec["cmd"][:3]!=[sys.executable,"-Bu","tsr_rc67_chain.py"]
            or rec["cmd"][6:]!=["--unit",PARENT]):
        raise ValueError("invalid waiter identity")
    try:
        p=process(pid)
    except (FileNotFoundError,ProcessLookupError):
        write(job/"released.json",dict(at=time.time(),result="exited"))
        return
    if not matches(rec,p):
        raise RuntimeError("PID changed, refusing to signal")
    if p["state"]=="T":
        os.kill(pid,signal.SIGCONT)
        for _ in range(100):
            try:
                if process(pid)["state"]!="T":
                    break
            except (FileNotFoundError,ProcessLookupError):
                break
            time.sleep(.02)
        else:
            raise RuntimeError("continuation not confirmed")
    write(job/"released.json",dict(at=time.time(),result="running",pid=pid))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("job",type=Path)
    a=p.parse_args()
    release(local_root(a.job))
