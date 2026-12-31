"""Offline only. Derive a separate five-frame benchmark from annotated 3D pedestrians."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import sqlite3, json, zlib, math
import xml.etree.ElementTree as ET
import scene_lidar

def label(row):
    uid,project,payload=row
    src=json.loads(zlib.decompress(payload))
    frames=src["frame_paths"]
    root=Path(src["sensor_root"])/"label_lidar_hs_pandar128_topmiddle"
    votes=[]
    for i in sorted({round((len(frames)-1)*k/4) for k in range(5)}):
        try:
            tree=ET.parse(root/(Path(frames[i]).stem+".xml"))
        except (OSError,ET.ParseError):
            continue
        if tree.find("./LabelInfo") is None:
            continue
        points=[]
        for obj in tree.findall("./LabelInfo/Pedestrian/Object"):
            if obj.findtext("delete")=="1":
                continue
            try:
                x,y=[float(obj.findtext(k)) for k in ("objWx","objWy")]
            except (ValueError,TypeError):
                continue
            if 0<x<=70 and abs(y)<.8*x:
                points.append((x,y))
        n=max([sum(math.hypot(a-x,b-y)<=6.8 for a,b in points) for x,y in points] or [0])
        votes.append((n,any(math.hypot(x,y)<=20 for x,y in points)))
    return dict(uid=uid,project=project,valid=len(votes),crowd=sum(n>=4 for n,_ in votes),
                near=sum(v for _,v in votes),peak=max([n for n,_ in votes] or [0]))

if __name__=="__main__":
    assert Path.cwd()==scene_lidar.local_experiment()
    db=sqlite3.connect("file:/data/avsynth/state/clip_flow/clips.db?mode=ro",uri=True)
    rows=db.execute("""select c.id,c.project,d.payload from clips c join detail d using(id)
        where c.active=1 and c.project in ('RU_compensate_2026','TH_2M') order by c.id""").fetchall()
    with ThreadPoolExecutor(5) as pool, open("expanded.jsonl","x") as f:
        for i,item in enumerate(pool.map(label,rows)):
            print(json.dumps(item),file=f,flush=True)
            if i%100==0:print(i)
