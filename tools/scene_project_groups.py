"""Offline projection of candidate detections only. No truth fields."""
import json,sqlite3
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import scene_lidar as lidar, scene_mining as mining, scene_language as language


def project(task):
    row,extra=task
    c=mining._record(row)
    c["tracks"]=[track for track in c["tracks"] if language._is(track[0],"person")]
    for track in extra:
        for d in track:
            d["tile"]=True
    c["tracks"].extend(extra)
    n=len(c["frames"])
    count=Counter(d["frame"] for t in c["tracks"] for d in t)
    mid=max(range(1,n-1),key=lambda i:(sum(count[k] for k in range(i-1,i+2)),-abs(i-n//2)))
    selected=set(range(mid-1,mid+2))|{round((n-1)*k/4) for k in range(5)}
    selected.update(d["frame"] for t in extra for d in t)
    lidar.measure_frames(c,sorted(selected),need_pose=True)
    frames=[[d for t in c["tracks"] for d in t if d["frame"]==i] for i in sorted(selected)]
    return c["uid"],frames


if __name__=="__main__":
    assert Path.cwd()==lidar.local_experiment() and lidar.enabled()
    db=sqlite3.connect("file:/data/avsynth/state/clip_flow/clips.db?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    tasks=[]
    for uid,old,hit,peak,extra in map(json.loads,open("tiles.jsonl")):
        if not hit:
            continue
        row=db.execute("""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
            FROM clips c JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
            JOIN detail d ON c.id=d.id WHERE c.active=1 AND c.id=?""",(uid,)).fetchone()
        tasks.append((row,extra))
    with ThreadPoolExecutor(3) as pool,open("projected.jsonl","x") as f:
        for result in pool.map(project,tasks):
            print(json.dumps(result),file=f,flush=True)
