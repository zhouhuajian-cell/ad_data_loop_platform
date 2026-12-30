"""Additional independent frames for tile-only crowd proposals."""
from pathlib import Path
import json,os,sqlite3
from concurrent.futures import ThreadPoolExecutor
import scene_project_groups as groups
import scene_pixel as px
import scene_mining as m
import scene_lidar as lidar
import scene_adapter as a

if __name__=="__main__":
    assert Path.cwd()==lidar.local_experiment()
    cfg=json.load(open("/opt/ue5_synth/dashboard/scene_panel.json"))
    os.environ.update(SCENE_HUB_REGISTRY=cfg["registry"],SCENE_HUB_SHA256=cfg["pin"])
    db=sqlite3.connect("file:/data/avsynth/state/clip_flow/clips.db?mode=ro",uri=True)
    db.row_factory=sqlite3.Row
    tasks=[]
    with a.bound_models("ground") as model:
        for uid,old,hit,peak,extra in map(json.loads,open("tiles.jsonl")):
            if old or not hit:
                continue
            row=db.execute("""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
                FROM clips c JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
                JOIN detail d ON c.id=d.id WHERE c.active=1 AND c.id=?""",(uid,)).fetchone()
            c=m._record(row)
            n=len(c["frames"])
            center=round(sum(t[0]["frame"] for t in extra)/len(extra))
            for i in (center-5,center+5):
                if not 0<=i<n:
                    continue
                image=px.ce.read_matching_frame(c["frames"][i])
                seen=[d for track in c["tracks"] for d in track if d["frame"]==i and d.get("raw_label")=="person"]
                for d in sorted(px.pedestrian_tiles(image,model),key=lambda x:-x["score"]):
                    if any(px.ce.overlap(o["box"],d["box"])>.3 for o in seen):
                        continue
                    seen.append(d)
                    extra.append([dict(d,frame=i)])
            tasks.append((row,extra))
    with ThreadPoolExecutor(2) as pool,open("extended.jsonl","x") as f:
        for result in pool.map(groups.project,tasks):
            print(json.dumps(result),file=f,flush=True)
