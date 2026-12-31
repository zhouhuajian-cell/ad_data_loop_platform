"""Read-only projection of the five-country feeder into the task registry."""
from pathlib import Path
import time,sqlite3,json,contextlib,threading
ROOT=Path('/data/avsynth/state/visual-country-v1')
QUEUE=ROOT/'eu5-20261231'/'queue.json'
NAMES={'AT':'奥地利','CZ':'捷克','BG':'保加利亚','DE':'德国','ES':'西班牙'}
lock=threading.Lock()
cache=[]
until=0

def task_rows():
    global until,cache
    with lock:
        if time.monotonic()<until:return cache
        jobs=json.loads(QUEUE.read_bytes())
        assert [j['country'] for j in jobs]==list(NAMES)
        now=time.time()
        submitted=time.mktime(time.strptime(jobs[0]['started'],'%Y-%m-%d %H:%M:%S'))
        out=[]
        for j in jobs:
            cc=j["country"]
            queued=j["status"]=="queued"
            completed=j["status"].startswith("done")
            state="queued" if queued else "done" if completed else "running"
            n=j["registered"]
            pending=failed=0
            if n:
                with contextlib.closing(sqlite3.connect((ROOT/'db'/(cc+'.sqlite')).as_uri()+'?mode=ro',uri=True,timeout=.5)) as db:
                    pending,failed=db.execute("""select count(*),count(error) from frames indexed by backlog
                        where vector is null and exists(select 1 from origins where job=? and frame=frames.id)""",(j['job'],)).fetchone()
            if not queued and not completed and now-time.mktime(time.strptime(j['updated'],'%Y-%m-%d %H:%M:%S'))>240:
                state='paused'
            done=max(0,n-pending)
            info=dict(j,ready=done,pending=pending,retry=failed)
            out.append(dict(job=j['job'],module="INDEX",displayName="统一视觉索引构建 · "+NAMES[cc]+" "+cc,
                country=cc,source="/mnt/logs_new/018_LYNK01-001/overseas/Europe/"+cc,
                state=state,created=submitted,done=done,frames=n if completed else 0,n=done,visualIndex=info,
                version="SQ8 v2",training_eligible=False,error=""))
        cache=out
        until=time.monotonic()+5
        return out
