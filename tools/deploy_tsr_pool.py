"""Deploy the approved 8010 TSR simulation candidate pool. No database or mirror changes."""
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
entry=panel/"v2/index.html"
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


pins={root/"tools/frame_screen.py":"4e956b2e4282fa5749bda01c6675c57cf74b6fc307be29307874bc0bfd53a021",
      root/"tools/batch_walk.py":"e5e52c8c7ed5d1969b0e20db5cf0835a4e4b70b5ae918d74767f74d8c79e14f9",
      entry:"889ad8694f6d40bb3292fefd7aecee2079c2a6037ee4c19f5d4ac9e0e5d85e1f"}
support=root/"tools/tsr_frame_pool.py"
assert sys.flags.optimize==0 and here==Path.cwd()
for path in (here,stage,panel,entry.parent,entry.parent/"assets",root/"tools",Path("/data/avsynth/state/frame_screen")):
    assert subprocess.check_output(["findmnt","-T",str(path),"-no","FSTYPE"]).strip()==b"ext4"
assert not support.exists()
for path,pin in pins.items():
    assert hashlib.sha256(path.read_bytes()).hexdigest()==pin and not path.is_symlink()
for name in ("frame_screen.py","batch_walk.py",support.name):
    compile((stage/name).read_bytes(),name,"exec")
src=entry.read_text()
a=src.index('<script type="importmap">')+len('<script type="importmap">')
b=src.index('</script>',a)
mapping=json.loads(src[a:b])
for key,name in (("FrameScreen-CdhvJA46","tsr-pool"),):
    raw=(stage/(name+".mjs")).read_bytes()
    dest="TsrPool-"+hashlib.sha256(raw).hexdigest()[:16]+".js"
    file=entry.parent/"assets"/dest
    if not file.exists():
        with file.open('xb') as f:f.write(raw)
    assert file.read_bytes()==raw
    mapping["imports"]["/v2/assets/"+key+".js"]="/v2/assets/"+dest
html=src[:a]+json.dumps(mapping)+src[b:]
sys.path.insert(0,str(root/"tools"))
from check_review_views import verify_views
verify_views(entry,html)
(stage/"index.html").write_text(html)
if __name__=="__main__":
    with urllib.request.urlopen("http://127.0.0.1:8010/api/tasks/summary",timeout=8) as resp:
        tasks=json.load(resp)["unified_tasks"]
        assert tasks
        detached=[]
        for row in tasks:
            if row["state"] not in ("running","queued","packing"):continue
            assert row.get("screen") and row["state"]=="running"
            cfg=Path("/data/avsynth/state/frame_screen")/row["job"]/"status.json"
            pid=json.loads(cfg.read_bytes())["pid"]
            assert os.getsid(pid)==pid and os.getsid(pid)!=int(proc.name)
            detached.append(pid)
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
    for path in pins:shutil.copy2(path,archive/path.name)
    stopped=False
    new=None
    try:
        put(stage/support.name,support)
        for path in pins:
            if path!=entry:put(stage/path.name,path)
        os.kill(int(proc.name),signal.SIGTERM)
        stopped=True
        new=start()
        with urllib.request.urlopen("http://127.0.0.1:8010/api/tasks/summary",timeout=12) as res:
            assert len(json.load(res)["unified_tasks"])==len(tasks)
        for pid in detached:os.kill(pid,0)
        assert entry.read_text()==src
        put(stage/"index.html",entry)
        print("ready",new.pid,len(tasks))
    except BaseException:
        if new and new.poll() is None:
            new.terminate()
            new.wait(timeout=8)
        for path in pins:put(archive/path.name,path)
        if stopped:print("rollback",start().pid)
        raise
