"""Deploy the approved 8010 project removal and creation controls. No database or mirror changes."""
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


pins={root/"tools/frame_screen.py":"cfeb16455b2d38ecb7ed13533f30d428f6d3c878eebca85a98fd9b9a7dae1206",
      panel/"bump_review_dispatch.py":"b50964acea41e6d18bc1133fac81322548ee7e3b9ddea241e90a88625c56be9b",
      entry:"1a876961e8c4c3da153de831d33aa91a02a3c32ceac990096adac53ec83ddb02"}
support=root/"tools/screen_project_removal.py"
assert sys.flags.optimize==0 and here==Path.cwd()
for path in (here,stage,panel,entry.parent,entry.parent/"assets",root/"tools",Path("/data/avsynth/state/frame_screen")):
    assert subprocess.check_output(["findmnt","-T",str(path),"-no","FSTYPE"]).strip()==b"ext4"
assert not support.exists()
for path,pin in pins.items():
    assert hashlib.sha256(path.read_bytes()).hexdigest()==pin and not path.is_symlink()
for name in ("frame_screen.py","bump_review_dispatch.py",support.name):
    compile((stage/name).read_bytes(),name,"exec")
src=entry.read_text()
a=src.index('<script type="importmap">')+len('<script type="importmap">')
b=src.index('</script>',a)
mapping=json.loads(src[a:b])
for key,name in (("FrameScreen-CdhvJA46","project"),("MiningControls-Drvf2Jh1","controls")):
    raw=(stage/(name+".mjs")).read_bytes()
    dest="Project-"+hashlib.sha256(raw).hexdigest()[:16]+".js"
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
