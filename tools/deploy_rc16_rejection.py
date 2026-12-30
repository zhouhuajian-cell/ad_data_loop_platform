"""Release the checked semantic layer and mixed-frame filters on the local 8010 host."""
import os, sys, signal, shutil, json, sqlite3, subprocess, time, fcntl, urllib.request
from pathlib import Path

base=Path(__file__).resolve().parent
live=Path("/opt/ue5_synth")
tools=live/"tools"
panel=live/"dashboard"
db="fine35-2.sqlite3"
proc=Path("/proc")/str(int(sys.argv[1]))
job=Path("/data/avsynth/state/frame_screen")/sys.argv[2]
preview=base/"preview"/job.name
before=base/("rollback-"+sys.argv[1])


def put(src,dest):
    temp=dest.with_name("."+dest.name+".reject-staged")
    assert not temp.exists() and not temp.is_symlink() and not dest.is_symlink()
    shutil.copy2(src,temp)
    os.replace(temp,dest)


def start():
    with (panel/"logs/.panel.lock").open("a") as sentinel:
        for _ in range(120):
            try:
                fcntl.flock(sentinel,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except BlockingIOError:
                time.sleep(.1)
        else:
            raise RuntimeError("panel lease not released")
    time.sleep(.5)
    with (base/"8010.log").open("ab") as log:
        p=subprocess.Popen(["/usr/bin/python3","-B","server.py","8010"],cwd=panel,env=env,
                           start_new_session=True,stdin=subprocess.DEVNULL,stdout=log,stderr=log)
    for _ in range(80):
        if p.poll() is not None:
            raise RuntimeError("panel exited")
        try:
            with urllib.request.urlopen("http://127.0.0.1:8010/v2/cleaning",timeout=1) as resp:
                if resp.status==200:
                    return p
        except OSError:
            time.sleep(.25)
    p.terminate()
    p.wait(timeout=10)
    raise RuntimeError("panel startup timeout")


def idle():
    assert not subprocess.check_output(["ss","-Hant","state","established","sport","=",":8010"]).strip()
    for path in job.parent.glob("*/status.json"):
        s=json.loads(path.read_bytes())
        if s["state"] in ("queued","running","packing"):
            raise RuntimeError("active job "+path.parent.name)
        if s["config"].get("tsr_route") and s["created"]>=float(Path("/var/lib/ue5-rc16/since").read_text()) and s["state"]=="review":
            assert (path.parent/db).exists()


assert sys.flags.optimize==0 and base==Path.cwd()
assert proc.joinpath("cwd").resolve()==panel
assert (proc/"cmdline").read_bytes().replace(b"-B\0",b"").split(b"\0")[:3]==[b"/usr/bin/python3",b"server.py",b"8010"]
assert (proc/"fd/3").resolve()==panel/"logs/.panel.lock"
assert "PASS mixed-sign" in (base/"gate.log").read_text() and "PASS protection" in (base/"protection.log").read_text()
assert (base/"original.py").read_bytes()==(tools/"tsr_sem_rc16.py").read_bytes()
assert (base/"original_runner.py").read_bytes()==(tools/"run_fine35_rc16.py").read_bytes()
assert (job/"approved.json").read_text().strip()=="[]" and not (job/"tsr-human.sqlite3").exists()
assert not (job/"excluded.json").exists() and not (job/"face-review.json").exists()
assert job.resolve()==job and job.parent.resolve()==job.parent and preview.is_dir()
for p in ("status.json","rows.json","config.json","approved.json"):
    assert (preview/p).read_bytes()==(job/p).read_bytes()
for d in (base,tools,panel,job,live/"configs"):
    assert subprocess.check_output(["findmnt","-T",str(d),"-no","FSTYPE"]).strip()==b"ext4"
for f in ("frame_results.py","frame_delivery.py"):
    assert (panel/f).read_bytes()==(base/("before-"+f)).read_bytes()
for f in ("rc16_abstain.py","rc16_rocks.npy"):
    assert not (tools/f).exists() or (tools/f).read_bytes()==(base/f).read_bytes()
subprocess.run(["sha256sum","-c","policy.sha256"],check=True)
env=dict(i.split("=",1) for i in (proc/"environ").read_text().split("\0") if "=" in i)
env.update(PYTHONDONTWRITEBYTECODE="1",TMPDIR="/tmp",XDG_CACHE_HOME="/var/lib/ue5-rc16/cache")
idle()
before.mkdir()
config=live/"configs/tsr_sem_live.json"
cfg=json.loads(config.read_bytes())
assert cfg["active_engine"]=="rc16" and cfg["default_mode"]=="lite"
cfg["previous_metrics_v1"]=cfg.pop("verified_metrics")
cfg["verified_metrics"]={"site_biz_pr_lite":"95.11 / 84.42","hold_biz_pr_lite":"84.93 / 61.20","auxiliary_biz_pr_lite":"93.13 / 73.88","fixed_boxes":True}
cfg["rejection"]={"version":"v2","unknown":"Other","keep_boxes":True,"evidence":str(base)}
(base/config.name).write_text(json.dumps(cfg,indent=2))
files=[tools/"rc16_rocks.npy",tools/"rc16_abstain.py",tools/"tsr_sem_rc16.py",tools/"run_fine35_rc16.py",
       config,panel/"frame_results.py",panel/"frame_delivery.py",job/db]
for f in files:
    if f.exists():
        shutil.copy2(f,before/f.name)
for f in files:
    if f.suffix==".py":
        compile((base/f.name).read_bytes(),str(f),"exec")
with (job/"review.lock").open("a") as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    idle()
    assert (job/db).read_bytes()==(before/db).read_bytes()
    subprocess.run(["systemctl","stop","ue5-rc16"],check=True)
    stopped=False
    p=None
    try:
        for f in files:
            put(preview/db if f==job/db else base/f.name,f)
        idle()
        os.kill(int(proc.name),signal.SIGTERM)
        stopped=True
        for _ in range(50):
            if not (proc/"fd/3").exists():break
            time.sleep(.1)
        p=start()
        subprocess.run(["systemctl","start","ue5-rc16"],check=True)
        time.sleep(3)
        subprocess.run(["systemctl","is-active","ue5-rc16"],check=True)
        print("released",p.pid)
    except BaseException:
        if p is not None:
            p.terminate()
            p.wait(timeout=10)
        for f in files:
            if (before/f.name).exists():
                put(before/f.name,f)
        if stopped:
            start()
        subprocess.run(["systemctl","restart","ue5-rc16"],check=True)
        raise
