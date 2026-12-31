import os,sys,subprocess,json,signal,shutil,tempfile,time,urllib.request
from pathlib import Path
here=Path.cwd()
P=Path('/opt/ue5_synth/dashboard')
T=P.parent/'tools'
def ext4(p):
    assert p.resolve()==p and subprocess.check_output(["findmnt","-T",str(p),"-no","FSTYPE"]).strip()==b'ext4'
for p in (here,T,P,P/'v2/assets',Path('/data/avsynth/state')):ext4(p)
proc=Path('/proc')/str(int(sys.argv[1]))
assert (proc/'cwd').resolve()==P and (proc/'fd/3').resolve()==P/'logs/.panel.lock'
assert (proc/'cmdline').read_bytes().split(b'\0')[:4]==[b'/usr/bin/python3',b'-B',b'server.py',b'8010']
env=dict(i.split('=',1) for i in (proc/'environ').read_text().split('\0') if '=' in i)
asset=Path('asset').read_text()
def request(path):
    with urllib.request.urlopen("http://127.0.0.1:8010"+path,timeout=10) as r:return r.read()
def snapshot():
    tasks=json.loads(request("/api/tasks/summary"))['unified_tasks']
    return sorted((str(t.get("job")),t["state"]) for t in tasks if not t.get("visualIndex"))
def idle():
    jobs=snapshot()
    assert all(s not in ("running","queued","packing") for _,s in jobs)
    assert not any(json.loads(p.read_bytes())["state"] in ("running","queued","packing")
                   for p in Path('/data/avsynth/state/frame_screen').glob('*/status.json'))
    for pid in (proc/'task'/proc.name/'children').read_text().split():
        assert (Path('/proc')/pid/'stat').read_text().split()[2]=='Z'
    assert not subprocess.check_output(['ss','-Hant','state','established','sport','=',':8010']).strip()
    return jobs
def swap(src,dst):
    assert not dst.is_symlink()
    with tempfile.NamedTemporaryFile(dir=dst.parent,delete=False) as f:
        f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
    shutil.copymode(src,f.name)
    os.replace(f.name,dst)
def start():
    with open('panel.log','ab') as log:
        p=subprocess.Popen(['/usr/bin/python3','-B','server.py','8010'],cwd=P,env=env,stdin=subprocess.DEVNULL,
                            stdout=log,stderr=log,start_new_session=True)
    for _ in range(120):
        time.sleep(.15)
        if p.poll()!=None:raise RuntimeError("panel exit")
        try:
            if request('/v2/'):return p
        except OSError:pass
    p.terminate();p.wait(timeout=10)
    raise RuntimeError("panel start timeout")
files=[P/"server.py",P/"v2/index.html"]
extras=[P/"eu5_visual_tasks.py",P/"v2/assets"/asset]
rollback="rollback" in sys.argv
for f in files:
    assert (Path(f.name) if rollback else Path("before")/f.name).read_bytes()==f.read_bytes(),f
    if f.name.endswith(".py"):compile(Path(f.name).read_bytes(),f.name,"exec")
for f in extras:
    assert not f.exists() or f.read_bytes()==Path(f.name).read_bytes()
before=idle()
if not rollback:
    for f in extras:swap(Path(f.name),f)
    assert request("/v2/assets/"+asset)==Path(asset).read_bytes()
assert idle()==before
# Restart the dashboard only after every queue is idle. All model services remain live.
os.kill(int(proc.name),signal.SIGTERM)
for _ in range(150):
    if not (proc/'cmdline').exists() or not (proc/'cmdline').read_bytes():break
    time.sleep(.05)
else:raise RuntimeError("old dashboard still active")
new=None
try:
    for f in files:swap((Path("before") if rollback else Path("."))/f.name,f)
    new=start()
    assert snapshot()==before
    if not rollback:assert sum("visualIndex" in t for t in json.loads(request("/api/tasks/summary"))["unified_tasks"])==5
    assert (asset.encode() in request("/v2/"))!=rollback
    assert json.loads(request('/api/frame-screen'))["ok"]
    print("active",new.pid,"unchanged tasks",len(before),"rollback",rollback,flush=True)
except BaseException:
    if new:new.terminate();new.wait(timeout=10)
    for f in files:swap((Path(".") if rollback else Path("before"))/f.name,f)
    print("restored",start().pid,flush=True)
    raise
