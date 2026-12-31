import sys,json,time,hashlib,sqlite3
from pathlib import Path

import scene_language as l,scene_mining as m,scene_lidar as lidar
from concurrent.futures import ThreadPoolExecutor
assert Path.cwd()==Path("/opt/ue5_releases/lidar-cache-20261230")
assert sys.argv[1] in ("base","cold","hot")
db=sqlite3.connect("file:/data/avsynth/state/clip_flow/clips.db?mode=ro",uri=True)
db.row_factory=sqlite3.Row
panel=json.load(open("panel.json"))
rows=[db.execute("""SELECT c.id,c.project,c.src_hash,c.video,e.evidence,e.context,e.policy,e.confirmed,d.payload
FROM clips c JOIN evidence_records e ON c.id=e.id AND e.source_hash=c.src_hash
JOIN detail d ON c.id=d.id WHERE c.active=1 AND c.id=?""",(g["uid"],)).fetchone() for g in panel]
assert len(rows)==153 and all(rows)
def run(r):
    clip=m._record(r)
    ev=l.language_events(clip,p)
    data=json.dumps([ev,clip['tracks']],sort_keys=True,ensure_ascii=False,default=str)
    return r['id'],bool(ev),hashlib.sha256(data.encode()).hexdigest()
for q in ['行人20米以内','很多人集中在一起','有人过马路','道路拥堵很多车排队']:
    p=l.plan_scene(q)
    start=time.monotonic()
    with ThreadPoolExecutor(3) as pool:
        out=list(pool.map(run,rows))
    print(q,len(out),sum(x[1] for x in out),round(time.monotonic()-start,2),flush=True)
    f=Path(sys.argv[1]+q+'.json')
    f.write_text(json.dumps(out))
    if sys.argv[1]!='base':
        assert f.read_bytes()==Path('base'+q+'.json').read_bytes()
