"""Identify road-shape review candidates using measured ego positions."""
import json,sqlite3,zlib,math,sys
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np

def propose(source, confirmed, context):
    paths=source.get('frame_paths') or []
    root=Path(source['sensor_root'])/'label_lidar_hs_pandar128_topmiddle'
    if len(paths)<9 or '路口' in confirmed.get('junction',[]):return None
    indices=sorted(set(round(i*(len(paths)-1)/8) for i in range(9)))
    xyz=[];ts=[]
    for i in indices:
        p=Path(paths[i]);xml=root/(p.stem+'.xml')
        node=ET.parse(xml).getroot().find('./CaptureInfo/EgoPoseParam')
        if node is None or node.get('validFlag')!='1':return None
        xyz.append([float(node.findtext(k)) for k in ('wx','wy')]);ts.append(float(p.stem))
    xy=np.asarray(xyz);step=np.diff(xy,axis=0);length=np.linalg.norm(step,axis=1)
    if not np.isfinite(xy).all() or min(length)<.5 or max(length/np.diff(ts))>50 or sum(length)<15:return None
    direction=np.unwrap(np.arctan2(step[:,1],step[:,0]));delta=float(direction.max()-direction.min())
    chord=xy[-1]-xy[0];norm=np.linalg.norm(chord)
    if norm<10:return None
    residual=max(abs((xy[:,0]-xy[0,0])*chord[1]-(xy[:,1]-xy[0,1])*chord[0]))/norm
    obs=context.get('geometry',{}).get('observations',[])
    if sum(o.get('road_pixels',0)>=6000 for o in obs)<3:return None
    if delta<=math.radians(3) and residual<=.25 and '弯道' not in context.get('candidate',{}).get('road_shape',[]):
        return dict(label='直路',method='自车位姿连续低曲率及可见道路',frames=indices,positions=xyz,timestamps=ts,
                    heading_range_deg=round(math.degrees(delta),2),max_lateral_residual_m=round(float(residual),3))
    return None

if __name__=='__main__':
    c=sqlite3.connect('file:/data/avsynth/state/clip_flow/clips.db?mode=ro',uri=True);results=[];errors=0
    for uid,p,co,x in c.execute("select c.id,d.payload,e.confirmed,e.context from clips c join detail d using(id) join evidence_records e using(id) where c.project='RU_compensate_2026'"):
        confirmed=json.loads(co)
        if confirmed.get('road_shape'):continue
        try:
            proof=propose(json.loads(zlib.decompress(p)),confirmed,json.loads(zlib.decompress(x)))
            if proof:results.append(dict(id=uid,proof={'road_shape':proof}))
        except Exception as ex:errors+=1;print(uid[:10],repr(ex),flush=True)
    Path(sys.argv[1]).write_text(json.dumps(results,ensure_ascii=False),encoding='utf8')
    print('candidates',len(results),'errors',errors,flush=True)
