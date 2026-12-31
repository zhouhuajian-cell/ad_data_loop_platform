import os,sys,subprocess,json,signal,shutil,tempfile,time,urllib.request
from pathlib import Path

here=Path.cwd()
assert here==Path("/opt/ue5_releases/frame-classify-ux-20261231"),here
P=Path("/opt/ue5_synth/dashboard")
T=P.parent/"tools"


def ext4(p):
    assert p.resolve()==p and subprocess.check_output(["findmnt","-T",str(p),"-no","FSTYPE"]).strip()==b"ext4"


for p in (here,T,P,P/"v2/classification",Path("/data/avsynth/state")):
    ext4(p)

proc=Path("/proc")/str(int(sys.argv[1]))
assert (proc/"cwd").resolve()==P and (proc/"fd/3").resolve()==P/"logs/.panel.lock"
assert (proc/"cmdline").read_bytes().split(b"\0")[:4]==[b"/usr/bin/python3",b"-B",b"server.py",b"8010"]
env=dict(i.split("=",1) for i in (proc/"environ").read_text().split("\0") if "=" in i)


def request(path):
    with urllib.request.urlopen("http://127.0.0.1:8010"+path,timeout=10) as r:
        return r.read()


def snapshot():
    tasks=json.loads(request("/api/tasks/summary"))["unified_tasks"]
    return sorted((str(t.get("job")),t["state"]) for t in tasks)


def idle():
    jobs=snapshot()
    assert all(s not in ("running","queued","packing") for _,s in jobs),jobs
    assert not any(json.loads(p.read_bytes())["state"] in ("running","queued","packing")
                   for p in Path("/data/avsynth/state/frame_screen").glob("*/status.json"))
    for pid in (proc/"task"/proc.name/"children").read_text().split():
        assert (Path("/proc")/pid/"stat").read_text().split()[2]=="Z"
    assert not subprocess.check_output(["ss","-Hant","state","established","sport","=",":8010"]).strip()
    return jobs


def swap(src,dst):
    assert not dst.is_symlink()
    with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as f:
        f.write(src.read_bytes())
        f.flush()
        os.fsync(f.fileno())
    shutil.copymode(src,f.name)
    os.replace(f.name,dst)


def start():
    with open("panel.log","ab") as log:
        p=subprocess.Popen(["/usr/bin/python3","-B","server.py","8010"],cwd=P,env=env,stdin=subprocess.DEVNULL,
                           stdout=log,stderr=log,start_new_session=True)
    for _ in range(120):
        time.sleep(.15)
        if p.poll() is not None:
            raise RuntimeError("panel exit")
        try:
            if request("/v2/"):
                return p
        except OSError:
            pass
    p.terminate()
    p.wait(timeout=10)
    raise RuntimeError("panel start timeout")


server=P/"server.py"
web=P/"v2/classification"
files={
    server:(Path("server.py"),Path("before/server.py")),
    web/"index.html":(Path("index.html"),Path("before/index.html")),
    web/"classification.js":(Path("classification.js"),Path("before/classification.js")),
}
rollback="rollback" in sys.argv
for dst,(after_f,before_f) in files.items():
    expected=after_f if rollback else before_f
    assert expected.read_bytes()==dst.read_bytes(),dst

for s in ("server.py","classification_api.py","classify_common.py","classify_worker.py"):
    compile(Path(s).read_bytes(),s,"exec")

before=idle()
for dst,(after_f,before_f) in files.items():
    expected=after_f if rollback else before_f
    assert expected.read_bytes()==dst.read_bytes(),dst

os.kill(int(proc.name),signal.SIGTERM)
for _ in range(150):
    if not (proc/"cmdline").exists() or not (proc/"cmdline").read_bytes():
        break
    time.sleep(.05)
else:
    raise RuntimeError("old dashboard still active")

new=None
try:
    for dst,(after_f,before_f) in files.items():
        swap(before_f if rollback else after_f,dst)
    new=start()
    assert snapshot()==before
    assert json.loads(request("/api/frame-screen"))["ok"]
    meta=json.loads(request("/api/classification"))
    assert meta["ok"]
    if not rollback:
        assert "sources" in meta
        assert request("/v2/classification/index.html")==Path("index.html").read_bytes()
        assert request("/v2/classification/classification.js")==Path("classification.js").read_bytes()
    print("active",new.pid,"unchanged tasks",len(before),"rollback",rollback,flush=True)
except BaseException:
    if new:
        new.terminate()
        new.wait(timeout=10)
    for dst,(after_f,before_f) in files.items():
        swap(after_f if rollback else before_f,dst)
    print("restored",start().pid,flush=True)
    raise
