"""Deploy the approved 8010 list/UI change. No database or mirror changes."""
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
module=root/"tools/frame_screen.py"
panel=root/"dashboard"
entry=panel/"v2/index.html"
assets=entry.parent/"assets"
proc=Path("/proc")/str(int(sys.argv[1]))


def put(src,dst):
    staged=dst.with_name("."+dst.name+".switch")
    assert not staged.is_symlink() and not dst.is_symlink()
    shutil.copy2(src,staged)
    os.replace(staged,dst)


def asset(name,ext):
    data=(here/name).read_bytes()
    file="Identity-"+hashlib.sha256(data).hexdigest()[:12]+ext
    (assets/file).write_bytes(data)
    return "/v2/assets/"+file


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


for path in (here,module,panel,assets):
    assert subprocess.check_output(["findmnt","-T",str(path),"-no","FSTYPE"]).strip()==b"ext4"
assert sys.flags.optimize==0 and here==Path.cwd()
previous=here/"previous.html"
if sys.argv[2]=="install":
    assert not previous.exists()
    with urllib.request.urlopen("http://127.0.0.1:8010/api/tasks/summary",timeout=8) as resp:
        tasks=json.load(resp)["unified_tasks"]
        assert tasks and not any(r["state"] in ("running","queued","packing") for r in tasks)
    assert hashlib.sha256(module.read_bytes()).hexdigest()=="9b748a3020dc6e4a7f4be3262bc68588b5c1047ee7ec5a6ae23e2fe2cb5fccb1"
    assert hashlib.sha256(entry.read_bytes()).hexdigest()=="17179fa2cc0c738e705ca4a6e6a15546bef882ea0d7ad1c5472518d871c4d05d"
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
    shutil.copy2(module,here/"before.py")
    shutil.copy2(entry,previous)
    put(here/"live.py",module)
    os.kill(int(proc.name),signal.SIGTERM)
    new=None
    try:
        new=start()
        with urllib.request.urlopen("http://127.0.0.1:8010/api/tasks/summary",timeout=15) as response:
            result=json.load(response)
            assert any(t.get("screen",{}).get("strategy_version") for t in result["unified_tasks"])
        print("ready",new.pid,flush=True)
    except BaseException:
        if new and new.poll() is None:
            new.terminate()
            new.wait(timeout=8)
        put(here/"before.py",module)
        print("rollback",start().pid,flush=True)
        raise
else:
    assert sys.argv[2]=="ui" and entry.read_bytes()==(here/"published.html").read_bytes()
source=previous.read_text()
marker='<script type="importmap">'
a=source.index(marker)+len(marker)
b=source.index("</script>",a)
mapping=json.loads(source[a:b])
for key,name in (("FrameScreen-CkwLh8Xu","frame"),("TaskCenterView-BfQQqxqH","identity")):
    k="/v2/assets/"+key+".js"
    assert k in mapping["imports"]
    mapping["imports"][k]=asset(name+".mjs",".js")
source=source[:a]+json.dumps(mapping)+source[b:]
css=asset("identity.css",".css")
source=source.replace('<link rel="stylesheet" href="/v2/assets/Modules-122ac5721b0f.css">',"").replace("</head>",'<link rel="stylesheet" href="'+css+'">\n</head>')
(here/"published.html").write_text(source)
put(here/"published.html",entry)
print(mapping,css)
