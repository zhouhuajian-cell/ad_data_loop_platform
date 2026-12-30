from pathlib import Path
import json,os,sqlite3,sys
from collections import Counter
import scene_search as s,scene_language as l,scene_adapter as a,scene_mining as m
cfg=json.load(open('/opt/ue5_synth/dashboard/scene_panel.json'))
os.environ.update(SCENE_HUB_REGISTRY=cfg["registry"],SCENE_HUB_SHA256=cfg["pin"])
root=Path('/data/avsynth/state/clip_flow')
db=sqlite3.connect((root/'clips.db').as_uri()+'?mode=ro',uri=True)
db.row_factory=sqlite3.Row
import scene_pixel as px
assert Path.cwd()==l.scene_lidar.local_experiment()
os.environ["SCENE_DISABLE_LIDAR"]="1"
with a.bound_models("ground") as model:
    if 'roads' in sys.argv:
        f=open('road_check.jsonl','w')
        for q,n in [("有人过马路",79),("道路拥堵很多车排队",18)]:
            plan=l.plan_scene(q)
            for r in s._read(db,'Oversea_东南亚','',n-1):
                c=m._record(r)
                ev=l.language_events(c,plan)
                if ev:
                    e=s.quality.choose(c,ev,plan,None)
                    keep,evidence=px.road_support(c,e,model)
                    print(json.dumps([q,r["id"],keep,evidence],ensure_ascii=False),file=f,flush=True)
            print(q,"complete")
        f.close()
    plan=l.plan_scene("很多人集中在一起")
    with open("tiles.jsonl","w") as f:
        for j,r in enumerate(db.execute("""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
            FROM clips c JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
            JOIN detail d ON c.id=d.id WHERE c.active=1 AND c.project in ('RU_compensate_2026','TH_2M') order by c.id""")):
            c=m._record(r)
            before=bool(l.language_events(c,plan))
            peak=max(Counter(d["frame"] for t in c["tracks"] for d in t if l._is(d,"person")).values(),default=0)
            start=len(c["tracks"])
            if not before and peak>=2:
                try:
                    px.augment(c,model)
                except (ValueError,OSError) as error:
                    del c["tracks"][start:]
                    print("skipped",j,str(error)[:80])
            after=before or (len(c["tracks"])>start and bool(l.language_events(c,plan)))
            print(json.dumps([r["id"],before,after,peak,c["tracks"][start:] if after else []]),file=f,flush=True)
            if j%200==0:print(j)
