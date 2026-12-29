"""Install only the five reviewed files, with compare-before-write rollback."""
from pathlib import Path
import fcntl
import hashlib
import os
import shutil
import sys
import tempfile
import urllib.request

R = Path("/opt/ue5_releases/qc3-dual-20261229-01")
ROOT = Path("/opt/ue5_synth")
UI = "dashboard/static/tsr-loop/index.html"
ENTRY = "tools/render_selected.py"
ORDER = ["tools/tsr_qc3_cpu.py","tools/tsr_square_defects.py","tools/tsr_square_qc.py",ENTRY,UI]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok,reason):
    if not ok:
        raise RuntimeError(reason)


def manifest(name):
    return {p:h for h,p in (line.split() for line in (R/name).read_text().splitlines())}


def swap(src, target, digest):
    with tempfile.NamedTemporaryFile(dir=str(target.parent), delete=False) as out:
        tmp = Path(out.name)
        with src.open("rb") as f:
            shutil.copyfileobj(f,out)
        os.fchmod(out.fileno(),0o644)
        out.flush()
        os.fsync(out.fileno())
    require(sha(tmp)==digest,"stage changed")
    os.replace(tmp,target)


def http(expected):
    with urllib.request.urlopen("http://127.0.0.1:8010/static/tsr-loop/index.html",timeout=8) as r:
        require(hashlib.sha256(r.read()).hexdigest()==expected,"HTTP drift")


def apply(rollback):
    old,new = manifest("before.sha256"),manifest("stage.sha256")
    require(set(new)==set(ORDER) and set(old)=={ENTRY,UI},"invalid file list")
    for name in ORDER:
        dst=ROOT/name
        require(dst.resolve()==dst,"symlink")
        require(sha(R/"stage"/name)==new[name],"candidate drift")
        if name in old:
            require(sha(R/"before"/name)==old[name],"backup drift")
            require(sha(dst)==(new if rollback else old)[name],"live drift: "+name)
        elif dst.exists():
            require(sha(dst)==new[name],"dependency drift")
    if not rollback:
        require(sha(R/"qc3.pt")=="5361405b54d2d0026fc24a72c344a93d120d1f0aeab819ac5c65f25103099bc9","weights changed")
        require(sha(Path("/opt/ad_mining/tsr_sign.pt"))=="4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd","baseline changed")
        http(old[UI])
    for folder in Path("/proc").glob("[0-9]*"):
        try:
            args=(folder/"cmdline").read_bytes().split(b"\0")
        except (FileNotFoundError,ProcessLookupError,PermissionError):
            continue
        require(not any(s.split(b"/")[-1]==b"render_selected.py" for s in args),"active renderer")
    if rollback:
        for name in (ENTRY,UI):
            swap(R/"before"/name,ROOT/name,old[name])
        http(old[UI])
        print("restored original entry and UI")
        return
    changed=[]
    try:
        for name in ORDER:
            swap(R/"stage"/name,ROOT/name,new[name])
            changed.append(name)
        for name in ORDER:
            require(sha(ROOT/name)==new[name],"installed file mismatch")
        http(new[UI])
    except BaseException:
        for name in changed:
            if name in old and sha(ROOT/name)==new[name]:
                swap(R/"before"/name,ROOT/name,old[name])
        raise
    print("installed and verified",new[UI])


if __name__=="__main__":
    require(sys.argv[1:] in (["install"],["rollback"]),"expected install or rollback")
    with (R/"deploy.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        apply(sys.argv[1]=="rollback")
