from pathlib import Path
import time,json,os,sqlite3
from collections import Counter
import scene_search as s,scene_language as l,scene_adapter as a,scene_mining as m,scene_review as v
cfg=json.load(open('/opt/ue5_synth/dashboard/scene_panel.json'))
os.environ.update(SCENE_HUB_REGISTRY=cfg["registry"],SCENE_HUB_SHA256=cfg["pin"])
root=Path('/data/avsynth/state/clip_flow')
db=sqlite3.connect((root/'clips.db').as_uri()+'?mode=ro',uri=True)
db.row_factory=sqlite3.Row
uids,videos,held=s.reserved(root)
old=json.load(open('eval/replay_v3_results.json'))
import scene_group_link as link
assert Path.cwd()==l.scene_lidar.local_experiment()
os.environ["SCENE_DISABLE_LIDAR"]="1"
passed={u for u,frames in map(json.loads,open('extended.jsonl')) if link.keep_candidate(False,True,frames)}
q="很多人集中在一起"
plan=l.plan_scene(q)
with a.bound_models("vote") as judge:
    for uid,b,hit,peak,extra in map(json.loads,open("tiles.jsonl")):
        if uid not in passed:continue
        r=db.execute("""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
            FROM clips c JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
            JOIN detail d ON c.id=d.id WHERE c.active=1 AND c.id=?""",(uid,)).fetchone()
        c=m._record(r)
        c["tracks"].extend(extra)
        ev=l.language_events(c,plan)
        e=s.quality.choose(c,ev,plan,None)
        result=v.review_event({uid:c},e,judge,q)
        print(uid[:10],result["vote"],flush=True)
