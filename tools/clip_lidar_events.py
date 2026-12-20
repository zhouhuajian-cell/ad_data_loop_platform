"""Fuse temporal vision candidates with timestamp-aligned LiDAR annotations."""
import math
import os
import clip_lidar_evidence
import clip_traffic_rules
import clip_evidence
import cv2
import numpy as np
from collections import Counter
from lidar_depth_core import load_points

POLICY='lidar-vision-event-candidates-v3'

def metadata_support(dim,label,result,context,verified):
    if len(result.get('metadata_sources') or [])<5:return None
    runs=context.get('runs') or []
    votes=[clip_evidence.stable_vote(r,dim) for r in runs]
    if len(votes)==2 and votes==[label,label]:return '连续源标注与双模型候选一致'
    if dim=='time' and label=='夜晚' and result.get('night_visual') and not (
        set(context.get('candidate',{}).get('scene',[])) | set(verified.get('scene',[])) |
        set(context.get('agreed',{}).get('scene',[]))) & {'隧道','地下停车场'}:
        return '连续源标注与画面亮度一致'
    obs=context.get('geometry',{}).get('observations',[])
    if (dim=='scene' and label=='城市道路' and result.get('metadata_raw',{}).get('Area')=='city_cross'
        and '红绿灯' in verified.get('traffic_sign',[]) and
        sum(o.get('signal',0)>=75 and o.get('road',0)>=.08 for o in obs)>=4):
        return '连续城市路口标注与交通灯、道路分割一致'
    return None

def match_track(item,frames,detection):
    proof=item['proof']; matches=[]
    for idx,box in zip(proof.get('frames',[]),proof.get('boxes',[])):
        frame=frames[idx];vehicles=frame['vehicles'];cal=frame['calibration']
        if not vehicles:continue
        points=np.asarray([v['position'] for v in vehicles],dtype=np.float64)
        uv,_=cv2.projectPoints(points,np.asarray(cal['rvec']),np.asarray(cal['tvec']),np.asarray(cal['K']).reshape(3,3),np.asarray(cal['distortion']))
        uv=uv.reshape(-1,2);w=detection['frames'][idx]['width'];h=detection['frames'][idx]['height']
        candidates=[]
        for obj,xy in zip(vehicles,uv):
            x,y=xy[0]/w,xy[1]/h
            if obj['track_id'] and obj['position'][0]>0 and box[0]<=x<=box[2] and box[1]<=y<=box[3]:
                candidates.append((abs(x-(box[0]+box[2])/2)+abs(y-(box[1]+box[3])/2),obj))
        if candidates:
            obj=min(candidates,key=lambda x:x[0])[1]
            matches.append(dict(frame=idx,track_id=obj['track_id'],position=obj['position']))
    if not matches:return []
    ident,count=Counter(x['track_id'] for x in matches).most_common(1)[0]
    track=[x for x in matches if x['track_id']==ident]
    return track if count>=3 else []

def analyze(source,detection):
    data=clip_lidar_evidence.read_lidar_evidence(source)
    frames=data['frames'];speeds=[]
    for a,b in zip(frames,frames[1:]):
        if a['ego_xyz'] is None or b['ego_xyz'] is None:raise ValueError('ego pose missing')
        dt=b['timestamp']-a['timestamp']
        v=math.dist(a['ego_xyz'][:2],b['ego_xyz'][:2])/dt
        if not math.isfinite(v) or v>70:raise ValueError('invalid ego speed')
        speeds.append(v)
    counts,flow,_=clip_traffic_rules.traffic_features(detection)
    candidates=clip_traffic_rules.queue_congestion(detection,counts,flow)
    candidates+=clip_traffic_rules.overtaking(detection,source['frame_timestamps'])
    results=[];lidar_support={}
    def supported_vehicles(index):
        if index in lidar_support:return lidar_support[index]
        frame=frames[index];points=load_points(frame['lidar'])[:,:3]
        points=points[np.isfinite(points).all(axis=1)]
        support=[]
        for obj in frame['vehicles']:
            x,y,z=obj['position']
            if not obj['track_id'] or not 0<x<40 or abs(y)>6 or obj['points']<5:continue
            nearby=((abs(points[:,0]-x)<1.5)&(abs(points[:,1]-y)<1.5)&(abs(points[:,2]-z)<2.0)).sum()
            if nearby>=5:support.append(dict(track_id=obj['track_id'],position=obj['position'],points=int(nearby)))
        lidar_support[index]=support
        return support
    for item in candidates:
        proof=item['proof']
        indices=proof.get('frames') or []
        observed=[speeds[i] for i in indices if i<len(speeds)]
        if item['label'] in ('排队等待','拥堵缓行'):
            if len(observed)<2 or max(observed)>3.0:continue
            support={str(i):supported_vehicles(i) for i in indices if i<len(frames)}
            if sum(len(v)>=3 for v in support.values())<3:continue
            proof['lidar_vehicle_support']=support
        if item['label']=='车辆超车':
            match=match_track(item,frames,detection)
            if not match or match[-1]['position'][0]-match[0]['position'][0]<2:continue
            proof['lidar_track']=match
        proof['ego_speed_mps']=[round(x,3) for x in observed]
        proof['lidar_sources']=[frames[i]['lidar'] for i in indices if i<len(frames)]
        proof['annotation_sources']=[frames[i]['annotation'] for i in indices if i<len(frames)]
        item['policy']=POLICY
        results.append(item)
    mappings={'Weather':('weather',{'sunny':'晴天','rainy':'雨天','cloudy':'阴天','snowy':'雪天','foggy':'雾天'}),
              'Time':('time',{'day':'白天','night':'夜晚'}),
              'Area':('scene',{'city_road':'城市道路','city_cross':'城市道路','highway':'高速公路','rural_road':'乡村道路','country':'乡村道路'})}
    metadata_candidates={};metadata_raw={}
    for key,(dim,values) in mappings.items():
        seen=[f['environment'].get(key,'') for f in frames]
        if len(set(seen))==1 and seen[0] in values:
            metadata_candidates[dim]=[values[seen[0]]]
            metadata_raw[key]=seen[0]
    for frame in frames:
        for key in ('lidar','annotation'):
            stat=os.stat(frame[key])
            if [stat.st_size,stat.st_mtime_ns]!=frame[key+'_revision']:
                raise ValueError('sensor source changed during analysis')
    lumas=[f.get('luma') for f in detection.get('frames',[])]
    valid_lumas=[float(x) for x in lumas if isinstance(x,(int,float)) and math.isfinite(x)]
    night_visual=len(valid_lumas)>=5 and sum(x<85 for x in valid_lumas)>=math.ceil(len(valid_lumas)*.8)
    return dict(policy=POLICY,events=results,metadata_candidates=metadata_candidates,metadata_raw=metadata_raw,night_visual=night_visual,
                metadata_sources=[f['annotation'] for f in frames],ego_speed_mps=[round(x,3) for x in speeds],
                timestamps=[f['timestamp'] for f in frames])
