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
q="有人打伞"
plan=l.plan_scene(q)
rows=list(s._read(db,'Oversea_东南亚','',516))
truth={h["uid"] for h in old[q]["hits"]}
counts=Counter()
drop=set()
for i in range(0,len(rows),64):
    skip=s.shortlist(rows[i:i+64],plan,object(),held,uids,videos,counts,set())
    drop.update(skip)
assert len(rows)==517 and len(drop)==89 and Path.cwd()==l.scene_lidar.local_experiment()
import cv2,random
from concurrent.futures import ThreadPoolExecutor
out=Path("umbrella517")
out.mkdir()
cv2.setNumThreads(1)
fixed=set()
for i in range(0,len(rows),64):
    fixed.update(json.load(open("eval/shortlist_%d.json"%i)))
def prepare(r):
    uid=r["id"]
    c=m._record(r)
    held_out=uid in uids or s.digest(r["video"]) in videos or any(f.get('source_sha256') in held for f in c['frames'])
    ev=l.language_events(c,plan)
    ids=set(round((len(c['frames'])-1)*i/4) for i in range(5))
    if ev:
        e=s.quality.choose(c,ev,plan,None)
        ids.update(v.keyframes(e))
    if held_out:
        return None
    paths=[]
    for j in sorted(ids):
        im=s.ce.read_matching_frame(c["frames"][j])
        name=uid+"_"+str(j)+".jpg"
        assert cv2.imwrite(str(out/name),im,[cv2.IMWRITE_JPEG_QUALITY,86])
        paths.append(name)
    return dict(id=uid,frames=paths,old=uid in truth,fixed=uid in truth-fixed,adaptive=uid in truth-drop,eligible=bool(ev),passed=bool(ev) and uid not in drop)
with ThreadPoolExecutor(5) as pool:
    records=[x for x in pool.map(prepare,rows) if x]
random.Random(20261230).shuffle(records)
(out/"data.js").write_text("const records="+json.dumps(records)+";")
print(len(records),sum(len(x["frames"]) for x in records),sum(x["eligible"] for x in records),sum(x["passed"] for x in records))
