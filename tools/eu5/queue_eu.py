"""Resumable serial feeder for the existing visual-country SQ8 encoder."""
import os,sys,json,time,hashlib,sqlite3,contextlib,subprocess
from pathlib import Path
ROOT=Path("/data/avsynth/state/visual-country-v1")
sys.path.insert(0,str(ROOT/"code"))
import shared as v
import visual_sq8 as sq

BASE=ROOT/"eu5-20261231"
SOURCE=Path("/mnt/logs_new/018_LYNK01-001/overseas/Europe")
ORDER=["AT","CZ","BG","DE","ES"]
IMAGE={".jpg",".jpeg",".png",".webp"}
def save(p,obj):
    tmp=p.with_suffix(".next")
    with tmp.open("w") as f:
        json.dump(obj,f,ensure_ascii=False,indent=1)
        f.flush();os.fsync(f.fileno())
    os.replace(tmp,p)


def verify():
    v.guard()
    assert BASE.resolve()==BASE and v.ROOT==ROOT and Path.cwd()==BASE
    assert subprocess.check_output(["findmnt","-T",str(SOURCE),"-no","SOURCE"],text=True).strip()=="//192.168.20.206/logs_new"
    assert "ro" in subprocess.check_output(["findmnt","-T",str(SOURCE),"-no","OPTIONS"],text=True).strip().split(",")
    assert not (ROOT/"switch-sq8").exists()


def cameras(cc):
    todo=[SOURCE/cc]
    while todo:
        parent=todo.pop()
        if parent.is_symlink() or parent.resolve()!=parent:continue
        if parent.name.lower()=="cam_st_x2f_front":
            if "2m" in str(parent).lower():yield parent
            continue
        with os.scandir(parent) as it:
            children=sorted((Path(e.path) for e in it if e.is_dir(follow_symlinks=False)
                      and "8m" not in e.name.lower() and not e.name.startswith(".")),reverse=True)
        todo.extend(children)


def segments(cam):
    def entries(p):
        with os.scandir(p) as it:
            return [(Path(e.path),e.is_dir(follow_symlinks=False)) for e in it if not e.is_symlink()]
    def walk(folder):
        items=entries(folder)
        photos=[str(p) for p,d in items if not d and p.suffix.lower() in IMAGE]
        if photos:
            def key(f):
                stem=Path(f).stem.split("_")
                return (int(stem[1]) if len(stem)>1 and stem[1].isdigit() else 0,f)
            yield str(folder),sorted(photos,key=key)
        dirs={p.name for p,d in items if d}
        for p,d in sorted(items):
            if d:
                yield from walk(p)
            elif not photos and p.suffix.lower() in (".vin",".avi",".mp4") and p.stem not in dirs:
                if p.stem.startswith("split_") and p.stem[6:] in dirs:continue
                reader=v.sf.reader()
                path=str(p)
                try:cap=reader.capture(path)
                except (OSError,ValueError) as exc:
                    if not p.stem.startswith("split_"):raise
                    with (BASE/"split-errors.log").open("a") as f:print(path,str(exc),file=f)
                    continue
                try:
                    import cv2
                    count=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                    if count<1:raise ValueError("no frames")
                    stamp=reader.version(path);prefix=reader.source_id(path)
                    yield str(p.with_suffix("")),[reader.video_ref(path,stamp,i,f"{prefix}_{i:010d}.jpg") for i in range(count)]
                finally:cap.release()
    yield from walk(cam)


def writer(db,job,seg,paths):
    assert paths
    for p in paths:v.checkpath(p)
    old=dict(db.execute("select path,stamp from frames where segment=? and vector is not null",(seg,)))
    stale=[]
    for p in paths:
        if p in old and old[p]!=v.stamp(p):stale.append((p,old[p]))
    v.add(db,job,[(p,seg,i,"uncertain") for i,p in enumerate(paths)])
    if stale:
        with db:db.executemany("update frames set sha=null,stamp=null,vector=null,attempts=0,retry=0,error=null where path=? and stamp=?",stale)
    return len(old.keys() & set(paths))-len(stale)


def foreground():
    # Do not continually reset the interactive 7B model's idle window.
    path=ROOT.parent/"clip_flow"/"scene-jobs.sqlite3"
    if path.is_file():
        with contextlib.closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True,timeout=2)) as app:
            if app.execute("select 1 from jobs where state in ('queued','running') limit 1").fetchone():
                return True
    for p in (ROOT.parent/"frame_screen").glob("*/status.json"):
        try:
            st=json.loads(p.read_bytes())
            if st.get("state") not in ("queued","running"):continue
            cfg=st.get("config",{})
            if cfg.get("review7b") and p.parent.name.encode() in Path("/proc/%d/cmdline"%st["pid"]).read_bytes():
                return True
        except (FileNotFoundError,ProcessLookupError,ValueError,KeyError):continue
    return False


def run():
    verify()
    lock=(BASE/"eu5.lock").open("a")
    v.fcntl.flock(lock,v.fcntl.LOCK_EX|v.fcntl.LOCK_NB)
    file=BASE/"queue.json"
    queue=json.load(file.open()) if file.exists() else [
      dict(country=cc,position=i+1,status="queued",job=hashlib.sha256(("full-2m-eu5-20261231/"+cc).encode()).hexdigest()[:32],
           segments=0,registered=0,reused=0,errors=0) for i,cc in enumerate(ORDER)]
    assert [r["country"] for r in queue]==ORDER
    def publish():
        row["updated"]=time.strftime("%F %T");save(file,queue)
    for row in queue:
        cc=row["country"]
        if row["status"] in ("done","done_with_errors"):continue
        row.update(status="scanning",baseline=row.get("baseline"),started=row.get("started",time.strftime("%F %T")))
        publish()
        with contextlib.closing(v.connect(cc,True)) as db:
            assert sq.get(db) and db.execute("select v from meta where k='model'").fetchone()==(v.VER,)
            if row["baseline"] is None:
                row["baseline"]=db.execute("select count(*) from frames where vector is not null").fetchone()[0]
            def pending():
                return db.execute("select count(*) from frames where vector is null and retry=0").fetchone()[0]
            def wait(limit):
                while True:
                    verify()
                    left=pending()
                    busy=foreground()
                    row.update(waiting_vectors=left,reason="user pause" if (BASE/"pause").exists() else
                               "foreground task" if busy else "encoding" if left>limit else "")
                    if left<=limit and not busy and not (BASE/"pause").exists():return
                    publish();time.sleep(20)
            completed=set()
            progress=BASE/(cc+".segments")
            if progress.exists():completed=set(progress.read_text().splitlines())
            for camera in cameras(cc):
                row["camera"]=str(camera)
                for seg,paths in segments(camera):
                    if seg in completed:continue
                    verify()
                    wait(2000)
                    n=writer(db,row["job"],seg,paths)
                    with progress.open("a") as f:
                        f.write(seg+"\n");f.flush();os.fsync(f.fileno())
                    completed.add(seg)
                    row.update(segments=len(completed),registered=row["registered"]+len(paths),
                               reused=row["reused"]+n,waiting_vectors=pending())
                    publish()
                    print(cc,row["segments"],row["registered"],n,row["waiting_vectors"],flush=True)
            if not completed:raise RuntimeError(cc+" has no 2M sources")
            row["status"]="encoding";publish()
            wait(0)
            n,bad=db.execute("select count(*),count(*)-count(vector) from frames join origins on frames.id=origins.frame where origins.job=?",(row["job"],)).fetchone()
            row.update(status="done_with_errors" if bad else "done",registered=n,errors=bad,finished=time.strftime("%F %T"))
            publish()
if __name__=="__main__":run()
