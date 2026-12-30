"""Deploy the approved 8010 TSR surface and verified classification cleanup. No database or mirror changes."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
import sys
import fcntl
import signal
import subprocess
import urllib.request

here=Path(__file__).resolve().parent
root=Path("/opt/ue5_synth")
stage=here/"stage"
panel=root/"dashboard"
entry=panel/"release_versions.json"
proc=Path("/proc")/str(int(sys.argv[1]))


def put(src,dst):
    staged=dst.with_name("."+dst.name+".switch")
    assert not staged.is_symlink() and not dst.is_symlink()
    shutil.copy2(src,staged)
    os.replace(staged,dst)


def start():
    with (panel/"logs/.panel.lock").open("a") as probe:
        for i in range(160):
            try:
                fcntl.flock(probe,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(.1)
        else:
            raise RuntimeError("old panel still owns lock")
    time.sleep(.5)
    with (here/"8010.log").open("ab") as log:
        child=subprocess.Popen(["/usr/bin/python3","-B","server.py","8010"],cwd=panel,
                               env=env,start_new_session=True,stdin=subprocess.DEVNULL,stdout=log,stderr=log)
    for i in range(80):
        if child.poll() is not None:
            raise RuntimeError("panel startup failed")
        try:
            with urllib.request.urlopen("http://127.0.0.1:8010/v2/cleaning",timeout=1) as reply:
                if reply.status==200:
                    return child
        except OSError:
            time.sleep(.2)
    child.terminate()
    child.wait(timeout=10)
    raise RuntimeError("panel timeout")


pins={
"tsr_shape_guard.py":"f3248f2a00f0daf680927270d7e029b722a17c5265990688b26ea79714875fd1",
"tsr_queued_runner.py":"71c6f1c8ff0d3f3fcc95bf1575f68a6de0bf0524efd5bb324bf29128f7910197",
"tsr_sign_render.py":"bd8d34e96d1d03b119697308b148d8e30f0441aa9eca644ae7438d520d20f1bf",
"tsr_quota.py":"6589f892ad97a59190382aaad200403b37d04b0e0aed1f0fc349e7ebd594518d",
"sk_tsr_sim_runner.py":"f892f42153281773492aa2017dc76f864c57d2c8e7c25463db163be31c25e0b4",
"task_delete.py":"c7e9511bd41eb149c05afce27d0bdb342262819cd9bbdb70e17a86d2643b16be",
"batch_walk.py":"19d9dce4d5d76eb08dde761d4e2751e53a87f4557b696eb0f1a696c6abb0bce9"}
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
for path in (here,stage,panel,root/"tools"):
    assert subprocess.check_output(["findmnt","-T",str(path),"-no","FSTYPE"]).strip()==b"ext4"
assert sys.flags.optimize==0 and here==Path.cwd()
assert sha(entry)=="737dbdaa71cb506b5eb200e8332275f177bda4844b4722841fcaa574259c7b89"
order=["tsr32_circle.py","tsr34_noentry.py","tsr35_paint.py","tsr35_surface.py",*pins]
for name in order:
    target=root/"tools"/name
    assert not target.is_symlink()
    assert sha(target)==pins[name] if name in pins else not target.exists()
    compile((stage/name).read_bytes(),name,"exec")
cfg=json.loads(entry.read_bytes())
cfg["versions"]["tsr"]="3.5.3"
cfg["changes"].append(dict(component="tsr",version="3.5.3",date="2026-12-30",
    summary="通用牌面光照、磨损与模糊匹配，按图案识别禁入牌，保留原有几何与质检"))
cfg["tsr_surface"]=dict(version="3.5.3",files={n:sha(stage/n) for n in order if n!="task_delete.py"},
                          rollback="TSR_SURFACE=legacy")
cfg["tsr_sim"]["runner_sha256"]=sha(stage/"sk_tsr_sim_runner.py")
(stage/entry.name).write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+"\n")
if __name__=="__main__":
    with urllib.request.urlopen("http://127.0.0.1:8010/api/tasks/summary",timeout=8) as resp:
        tasks=json.load(resp)["unified_tasks"]
        assert tasks and not any(r["state"] in ("running","queued","packing") for r in tasks)
    assert (here/"test.log").read_text().strip().endswith("PASS")
    assert (proc/"cwd").resolve()==panel and (proc/"fd/3").resolve()==panel/"logs/.panel.lock"
    assert (proc/"cmdline").read_bytes().split(b"\0")[2:4]==[b"server.py",b"8010"]
    env=dict(i.split("=",1) for i in (proc/"environ").read_text().split("\0") if "=" in i)
    for i in range(60):
        import re
        lines=subprocess.check_output(["ss","-Htni","state","established","sport","=",":8010"],text=True).splitlines()
        if len(lines)%2==0 and all(
            row.split()[:2]==["0","0"] and len(ages)==2 and min(ages)>120000
            for row,info in zip(lines[::2],lines[1::2])
            for ages in [[int(x) for x in re.findall(r"last(?:snd|rcv):(\d+)",info)]]):
            break
        time.sleep(.5)
    else: raise RuntimeError("panel busy")
    assert not (proc/"task"/proc.name/"children").read_text().strip()

    archive=here/"backup"
    archive.mkdir()
    for name in pins:shutil.copy2(root/"tools"/name,archive/name)
    shutil.copy2(entry,archive/entry.name)
    new=None
    stopped=False
    try:
        for name in order:put(stage/name,root/"tools"/name)
        put(stage/entry.name,entry)
        os.kill(int(proc.name),signal.SIGTERM)
        stopped=True
        new=start()
        with urllib.request.urlopen("http://127.0.0.1:8010/api/tasks/summary",timeout=12) as res:
            assert len(json.load(res)["unified_tasks"])==len(tasks)
        print("ready",new.pid,len(tasks))
    except BaseException:
        if new and new.poll() is None:
            new.terminate()
            new.wait(timeout=8)
        for name in pins:put(archive/name,root/"tools"/name)
        put(archive/entry.name,entry)
        if stopped:print("rollback",start().pid)
        raise
