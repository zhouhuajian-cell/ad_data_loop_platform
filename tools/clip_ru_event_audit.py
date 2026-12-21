"""Read-only audit of RU negative event labels using native LiDAR tracks."""
import collections,json,sqlite3,zlib,sys,math
from pathlib import Path
import clip_lidar_evidence as lidar

def passing(frames):
    tracks=collections.defaultdict(list)
    for f in frames:
        for v in f['vehicles']:
            if v['track_id'] and v['points']>=10:
                tracks[v['track_id']].append((f['index'],f['timestamp'],v['position']))
    out=[]
    for uid,t in tracks.items():
        if len(t)<6 or t[-1][1]-t[0][1]<2.5:continue
        x=[p[0] for _,_,p in t];y=[p[1] for _,_,p in t]
        if min(abs(v) for v in y)<2 or max(abs(v) for v in y)>7 or min(y)*max(y)<=0:continue
        if not (x[0]<-2 and x[-1]>5):continue
        if sum(b>=a-.5 for a,b in zip(x,x[1:]))<.8*(len(x)-1):continue
        out.append(dict(track_id=uid,frames=[i for i,_,_ in t],positions=[p for _,_,p in t],timestamps=[ts for _,ts,_ in t]))
    return out

def candidate_events(frames,detection,summary=None):
    """Use the same LiDAR ID and calibrated camera detections across a pass."""
    import cv2
    import numpy as np
    import clip_evidence as evidence
    if len(frames)!=len(detection['frames']) or any(f['image']!=d['path'] for f,d in zip(frames,detection['frames'])):
        return []
    out=[]
    fused={}
    for label,tracks_found in (summary or {}).get("proof",{}).get("objects",{}).items():
        for tr in tracks_found:
            if tr.get("source")!="lidar_camera":continue
            for i,box,iou in zip(tr["frames"],tr["boxes"],tr.get("projection_iou",[])):
                if iou>=.45:
                    fused[(tr.get("track_id"),i)]=dict(frame=i,box=box,iou=iou)
    from PIL import Image
    sizes={}
    for t in passing(frames):
        matched=[]
        for i,p in zip(t['frames'],t['positions']):
            if p[0]<3:continue
            joined=fused.get((t["track_id"],i))
            if joined:
                matched.append(joined);continue
            f=frames[i];d=detection['frames'][i];cal=f['calibration']
            if i not in sizes:
                with Image.open(f["image"]) as im:sizes[i]=im.size
            width,height=sizes[i]
            uv=cv2.projectPoints(np.asarray([p],float),np.asarray(cal['rvec']),np.asarray(cal['tvec']),np.asarray(cal['K']).reshape(3,3),np.asarray(cal['distortion']))[0][0,0]
            x,y=uv[0]/width,uv[1]/height
            if not (0<x<1 and 0<y<1):continue
            for box in evidence.object_detections(d):
                if box['label'] not in ('小车','大车','公交车'):continue
                a,b,c,e=box['box']
                if a<=x<=c and b<=y<=e:
                    matched.append(dict(frame=i,box=box['box'],projected=[float(x),float(y)]));break
        if len(matched)>=3 and matched[-1]['frame']-matched[0]['frame']>=2:
            out.append(dict(label='车辆超车',status='observed',verified=False,rule='lidar_relative_pass_camera_match',
                            proof=dict(track=t,matched=matched,frames=t['frames'])))
    return out

def main(out):
    c=sqlite3.connect('file:/data/avsynth/state/clip_flow/clips.db?mode=ro',uri=True)
    result=[];errors=0
    for uid,blob,co in c.execute("select c.id,d.payload,e.confirmed from clips c join detail d using(id) join evidence_records e using(id) where c.project='RU_compensate_2026' and c.active=1"):
        if '无事件' not in json.loads(co).get('events',[]):continue
        try:
            source=json.loads(zlib.decompress(blob));frames=lidar.read_lidar_evidence(source)['frames'];tracks=passing(frames)
            if tracks:result.append(dict(id=uid,tracks=tracks));print(uid[:12],len(tracks),flush=True)
        except Exception as exc:errors+=1;print(uid[:12],repr(exc),flush=True)
    Path(out).write_text(json.dumps(dict(results=result,errors=errors),ensure_ascii=False),encoding='utf8')
    print('candidates',len(result),'errors',errors,flush=True)

if __name__=='__main__':main(sys.argv[1])
