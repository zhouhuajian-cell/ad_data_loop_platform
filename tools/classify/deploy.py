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
assets=[Path(k+'.asset').read_text() for k in ('DataCleaning','TaskCenter')]
def request(path):
    with urllib.request.urlopen("http://127.0.0.1:8010"+path,timeout=10) as r:return r.read()
def snapshot():
    tasks=json.loads(request("/api/tasks/summary"))['unified_tasks']
    return sorted((str(t.get("job")),t["state"]) for t in tasks)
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
index=P/"v2/index.html"
server=P/"server.py"
web=P/"v2/classification"
files={server:Path('server.py'),index:Path('index-panel.html')}
rollback="rollback" in sys.argv
for f,candidate in files.items():
    assert (candidate if rollback else Path("before")/f.name).read_bytes()==f.read_bytes(),f
for s in ("server.py","classification_api.py","classify_common.py","classify_worker.py"):
    compile(Path(s).read_bytes(),s,"exec")
before=idle()
if not rollback:
    web.mkdir(exist_ok=True)
    ext4(web)
    for f in [web/"index.html",web/"classification.js"]+[P/"v2/assets"/k for k in assets]:
        assert not f.exists() or f.read_bytes()==Path(f.name).read_bytes()
        swap(Path(f.name),f)
        assert request("/v2/"+str(f.relative_to(P/"v2")))==Path(f.name).read_bytes()
assert idle()==before
assert all((candidate if rollback else Path('before')/f.name).read_bytes()==f.read_bytes() for f,candidate in files.items())
os.kill(int(proc.name),signal.SIGTERM)
for _ in range(150):
    if not (proc/'cmdline').exists() or not (proc/'cmdline').read_bytes():break
    time.sleep(.05)
else:raise RuntimeError("old dashboard still active")
new=None
try:
    for f,candidate in files.items():swap(Path("before")/f.name if rollback else candidate,f)
    new=start()
    assert snapshot()==before
    assert all((k.encode() in request("/v2/"))!=rollback for k in assets)
    assert json.loads(request('/api/frame-screen'))["ok"]
    if not rollback:assert json.loads(request('/api/classification'))["ok"]
    print("active",new.pid,"unchanged tasks",len(before),"rollback",rollback,flush=True)
except BaseException:
    if new:new.terminate();new.wait(timeout=10)
    for f,candidate in files.items():swap(candidate if rollback else Path("before")/f.name,f)
    print("restored",start().pid,flush=True)
    raise
