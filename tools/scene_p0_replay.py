from pathlib import Path
import time,json,os,sqlite3
from collections import Counter
import scene_search as s,scene_language as l,scene_adapter as a,scene_mining as m,scene_review as v
cfg=json.load(open('/opt/ue5_synth/dashboard/scene_panel.json'))
os.environ.update(SCENE_HUB_REGISTRY=cfg["registry"],SCENE_HUB_SHA256=cfg["pin"])
root=Path('/data/avsynth/state/clip_flow')
if Path.cwd() != l.scene_lidar.local_experiment() or Path("eval").resolve()!=Path.cwd()/"eval":
    raise RuntimeError("Run from the verified local experiment directory")
db=sqlite3.connect((root/'clips.db').as_uri()+'?mode=ro',uri=True)
db.row_factory=sqlite3.Row
uids,videos,held=s.reserved(root)
old=json.load(open('eval/replay_v3_results.json'))
import sys
ranking="rank" in sys.argv
with a.bound_models("ground" if ranking else "vote") as judge:
    if ranking: judge.rank_client=lambda:judge
    for q in ['有人打伞','有人过马路','道路拥堵很多车排队','很多人集中在一起','有人过马路_GT','道路拥堵很多车排队_GT']:
        if ranking and q!='有人打伞':continue
        name=q
        q=q.split('_')[0]
        plan=l.plan_scene(q)
        start=time.monotonic()
        gt=q=='很多人集中在一起' or name.endswith('_GT')
        if gt:
            label={'很多人集中在一起':'gt_crowd','有人过马路':'gt_crossing','道路拥堵很多车排队':'gt_jam'}[q]
            rows=[db.execute("""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
            FROM clips c JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
            JOIN detail d ON c.id=d.id WHERE c.active=1 AND c.id=?""",(uid,)).fetchone() for uid in json.load(open('eval/'+label+'.json'))]
            truth={g["uid"] for g in json.load(open("eval/gt_panel_180.json")) if g[label]}
        else:
            rows=list(s._read(db,'Oversea_东南亚','',old[q]['coverage']['visited']-1))
            truth={h["uid"] for h in old[q]['hits']}
        hits=set()
        counts=Counter()
        warnings=set()
        for i in range(0,len(rows),64):
            batch=rows[i:i+64]
            file=Path("eval/shortlist_%d.json"%i)
            if ranking:
                skip=s.shortlist(batch,plan,judge,held,uids,videos,counts,warnings)
                assert not warnings
                file.write_text(json.dumps(sorted(skip)))
            else:
                skip=s.shortlist(batch,plan,judge,held,uids,videos,counts,warnings) if q=="有人打伞" else set()
                if q=="有人打伞" and skip != set(json.loads(file.read_text())):
                    raise RuntimeError("Cached ranking differs from offline pass")
            counts["dropped_old"]+=len(skip&truth)
            for r in ([] if ranking else batch):
                if r["id"] in skip or (not gt and (r["id"] in uids or s.digest(r["video"]) in videos)):continue
                c=m._record(r)
                if not gt and any(f.get('source_sha256') in held for f in c['frames']):continue
                events=l.language_events(c,plan)
                if not events:continue
                best=s.quality.choose(c,events,plan,None)
                vote=v.review_event({c['uid']:c},best,judge,q)['vote']
                counts[vote]+=1
                if vote=='support':hits.add(c['uid'])
            print(q,i,len(hits),len(hits&truth),dict(counts),warnings,round(time.monotonic()-start,2))
        if not ranking: Path("eval/p0_"+name+".json").write_text(json.dumps(sorted(hits)))
