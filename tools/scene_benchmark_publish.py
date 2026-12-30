"""Publish only the isolated review manifest. No access to task writes."""
from pathlib import Path
import json,os,time,sqlite3,urllib.request
import scene_benchmark as bench
from scene_group_link import keep_candidate

WEB=Path("/opt/ue5_synth/dashboard/v2/scene-eval-1230")
def web_local():
    if WEB.resolve()!=WEB or not WEB.is_dir() or WEB.stat().st_uid!=os.geteuid():
        return False
    dev=WEB.stat().st_dev
    with open("/proc/self/mountinfo") as f:
        return any(l.split()[2]=="%d:%d"%(os.major(dev),os.minor(dev))
                   and l.split(" - ")[1].split()[0] in ("ext4","xfs") for l in f)


def publish(db,items):
    if not web_local() or Path.cwd()!=bench.language.scene_lidar.local_experiment():
        raise RuntimeError("non-local destination")
    votes=Path("sea6-votes.json")
    by_id=json.loads(votes.read_bytes()) if votes.exists() else {}
    records=[]
    for x in items:
        info={k:x[k] for k in ("uid","frames","key","group","category")}
        pred=by_id.get(x["key"],{} if x["candidate"] else dict(old=False,new=False,reviewed=False))
        for k in ("old","new","reviewed","score","agree","skipped","zoomed"):
            if k in pred:info[k]=pred[k]
        records.append(info)
    examples=[]
    for uid,frames in map(json.loads,open("extended.jsonl")):
        if keep_candidate(False,True,frames):
            ids=sorted({d["frame"] for f in frames for d in f if d.get("tile")})
            examples.append(dict(uid=uid,frames=ids))
    results={line.split()[0]:line.split()[1] for line in open("newvotes2.log") if len(line.split())==2}
    for x in examples:x["vote"]=results.get(x["uid"][:10],"unknown")
    bench.atomic(WEB/"samples.json",dict(version=bench.VERSION,queries=bench.QUERIES,rows=records,examples=examples))


def idle():
    req=urllib.request.Request("http://127.0.0.1:8010/api/clip-flow",json.dumps(dict(action="mine_scene",job_action="list")).encode(),{"Content-Type":"application/json"})
    result=json.load(urllib.request.urlopen(req,timeout=10))
    return result.get("ok") and result.get("gpu_queue")==[]


if __name__=="__main__":
    import sys
    db=bench.prepare()
    items=bench.freeze(db)
    publish(db,items)
    if "resume" in sys.argv:
        deadline=time.monotonic()+24*3600
        scores=bench.vector_index(db,items)
        while time.monotonic()<deadline:
            try:
                if idle():
                    bench.review_all(db,items,scores,available=idle,update=lambda:publish(db,items))
                    publish(db,items)
                    print("complete",flush=True)
                    break
            except (OSError,bench.adapter.GpuBusy) as e:
                print(str(e)[:90],flush=True)
            time.sleep(60)
