import sqlite3,json,time
from pathlib import Path
import scene_mining as m,scene_language as l
if Path.cwd() != l.scene_lidar.local_experiment() or Path("eval").resolve()!=Path.cwd()/"eval":
    raise RuntimeError("Run from the verified local experiment directory")
db=sqlite3.connect("file:/data/avsynth/state/clip_flow/clips.db?mode=ro",uri=True)
db.row_factory=sqlite3.Row
panel=json.load(open("eval/gt_panel_180.json"))
assert len(panel)==153 and len({g["uid"] for g in panel})==153
rows=[db.execute("""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
FROM clips c JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
JOIN detail d ON c.id=d.id WHERE c.active=1 AND c.id=?""",(g["uid"],)).fetchone() for g in panel]
print(len(rows),sum(bool(r) for r in rows))
for q,k in [("很多人集中在一起","gt_crowd"),("行人20米以内","gt_ped20m"),("行人20米以内","gt_ped20m"),("有人过马路","gt_crossing"),("道路拥堵很多车排队","gt_jam")]:
    plan=l.plan_scene(q)
    start=time.monotonic()
    hits=set()
    cache=0
    for r in rows:
        c=m._record(r)
        if l.language_events(c,plan):hits.add(r["id"])
        cache+=int(c.get("_range_cache_hit",False))
    truth={g["uid"] for g in panel if g[k]}
    print(q,len(hits),len(hits&truth),len(hits-truth),len(truth-hits),cache,round(time.monotonic()-start,2),flush=True)
    Path("eval/"+k+".json").write_text(json.dumps(sorted(hits)))
