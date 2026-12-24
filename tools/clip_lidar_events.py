"""Fuse temporal vision candidates with timestamp-aligned LiDAR annotations."""
import math
import os
import clip_lidar_evidence
import clip_traffic_rules
import clip_evidence
from clip_ru_event_audit import candidate_events as relative_pass_candidates
import cv2
import numpy as np
from collections import Counter
from lidar_depth_core import load_points

POLICY='lidar-vision-event-fusion-v8'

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
        uv=uv.reshape(-1,2)
        from PIL import Image
        with Image.open(frame['image']) as im:w,h=im.size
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

def analyze(source,detection,summary=None):
    from clip_sensor_manifest import has_native_annotations, raw_manifest
    if not has_native_annotations(source):
        native=raw_manifest(source)
        if len(native["frames"])!=len(detection["frames"]):
            raise ValueError("camera and point cloud frame count mismatch")
        # Raw points provide measured availability and timing. Without a verified
        # extrinsic calibration they cannot identify a semantic object in the image.
        result = dict(policy=POLICY,state="raw_lidar_aligned",events=[],
                      source_frame_count=len(native["frames"]),raw_lidar=native,
                      spatial_association="requires_valid_camera_lidar_calibration")
        try:
            from gnd_clip_world import calibration, read_cloud
            K, D, camera_to_body = calibration(source["sensor_root"])
            body_to_camera = np.linalg.inv(camera_to_body)
            rvec = cv2.Rodrigues(body_to_camera[:3,:3])[0]
            tvec = body_to_camera[:3,3]
        except (ImportError, OSError, ValueError, KeyError) as exc:
            result['calibration_unavailable'] = str(exc)[:200]
            return result
        from PIL import Image
        observations = []
        for sensor, frame in zip(native['frames'], detection['frames']):
            points = read_cloud(sensor['lidar'])
            camera_points = points @ body_to_camera[:3,:3].T + tvec
            valid = np.isfinite(camera_points).all(axis=1) & (camera_points[:,2] > .5)
            visible = points[valid]
            if not len(visible):
                continue
            projected = cv2.projectPoints(visible, rvec, tvec, K, D)[0].reshape(-1,2)
            with Image.open(sensor['image']) as image:
                width, height = image.size
            projected /= [width, height]
            depth = camera_points[valid,2]
            for det in frame.get('objects', []):
                if det.get('visual_rejection') or det.get('score',0) < .5:
                    continue
                x1,y1,x2,y2 = det['box']
                dx,dy = (x2-x1)*.2,(y2-y1)*.2
                inside = ((projected[:,0]>=x1+dx)&(projected[:,0]<=x2-dx)&
                          (projected[:,1]>=y1+dy)&(projected[:,1]<=y2-dy))
                samples = depth[inside]
                if len(samples) < 5:
                    continue
                distance = float(np.median(samples))
                spread = float(np.percentile(samples,75)-np.percentile(samples,25))
                if spread > max(2., .18*distance):
                    continue
                # Coordinate convention of read_cloud: body X forward, Y left.
                # Use the same depth cluster as the range observation.
                cluster = visible[inside][np.abs(samples-distance)<=max(.25,spread)]
                xy = (dict(body_xy_m=np.median(cluster[:,:2],axis=0).round(3).tolist())
                      if len(cluster)>=5 else {})
                observations.append(dict(frame=frame['index'],timestamp=sensor['timestamp'],label=det['label'],box=det['box'],
                                         range_m=round(distance,3),depth_iqr_m=round(spread,3),points=len(samples),**xy))
            stat=os.stat(sensor['lidar'])
            if (stat.st_size,stat.st_mtime_ns)!=(sensor['size'],sensor['mtime_ns']):
                raise ValueError('raw LiDAR source changed during analysis')
        result.update(state='raw_lidar_calibrated',spatial_association='camera_box_and_consistent_lidar_depth',
                      camera_object_ranges=observations)
        return result
    data=clip_lidar_evidence.read_lidar_evidence(source)
    frames=data['frames'];speeds=[]
    for a,b in zip(frames,frames[1:]):
        if a['ego_xyz'] is None or b['ego_xyz'] is None:raise ValueError('ego pose missing')
        dt=b['timestamp']-a['timestamp']
        v=math.dist(a['ego_xyz'][:2],b['ego_xyz'][:2])/dt
        if not math.isfinite(v) or v>70:raise ValueError('invalid ego speed')
        speeds.append(v)
    positions=np.asarray([f["ego_xyz"][:2] for f in frames],dtype=float)
    sample_indices=sorted(set(round(i*(len(frames)-1)/8) for i in range(9)))
    sampled=positions[sample_indices]
    steps=np.diff(sampled,axis=0)
    distances=np.linalg.norm(steps,axis=1)
    duration=frames[-1]["timestamp"]-frames[0]["timestamp"]
    geometry={}
    if len(steps)>=5 and min(distances)>=.5 and sum(distances)>=15:
        angles=np.unwrap(np.arctan2(steps[:,1],steps[:,0]))
        chord=sampled[-1]-sampled[0];chord_length=np.linalg.norm(chord)
        if chord_length>=10:
            residual=max(abs((sampled[:,0]-sampled[0,0])*chord[1]-(sampled[:,1]-sampled[0,1])*chord[0]))/chord_length
            geometry=dict(frames=sample_indices,positions=sampled.tolist(),distance_m=round(float(sum(distances)),3),
                heading_range_deg=round(float(np.degrees(angles.max()-angles.min())),3),
                heading_change_deg=round(float(np.degrees(angles[-1]-angles[0])),3),
                max_lateral_residual_m=round(float(residual),3),duration_s=round(duration,3))
    # Native sensor clips already have measured ego speed. Avoid decoding all
    # camera frames again just to estimate an optical-flow speed proxy.
    counts=[]
    for frame in detection["frames"]:
        front=[d for d in clip_evidence.object_detections(frame)
               if d["label"] in clip_traffic_rules.VEHICLES and
               .20<=(d["box"][0]+d["box"][2])/2<=.80 and d["box"][3]>.30]
        counts.append(len(front))
    aligned_speeds=speeds+[speeds[-1]] if speeds else []
    candidates=[]
    for label,min_vehicles,min_speed,max_speed in (
        ("排队等待",3,0.0,.8),("拥堵缓行",5,.5,3.0)):
        flags=[min_speed<=speed<=max_speed and count>=min_vehicles for speed,count in zip(aligned_speeds,counts)]
        groups=[(a,b) for a,b in clip_traffic_rules.runs(flags)
                if b-a>=3 and frames[b-1]["timestamp"]-frames[a]["timestamp"]>=2.0]
        if groups:
            indices=sorted({i for a,b in groups for i in range(a,b)})
            candidates.append(dict(label=label,status="observed",verified=False,rule="native_ego_speed_and_camera_vehicles",
                proof=dict(frames=indices,segments=[list(g) for g in groups],
                           vehicle_count={str(i):counts[i] for i in indices},min_vehicles=min_vehicles)))
    candidates+=clip_traffic_rules.overtaking(detection,source['frame_timestamps'])
    results=relative_pass_candidates(frames,detection,summary);lidar_support={}
    # A calibrated camera match and actual BIN returns must corroborate a
    # relative pass before the event can become a confirmed label.
    from clip_xml_objects import raw_point_support
    for item in results:
        proof=item.get("proof",{})
        track=proof.get("track",{})
        ids=sorted({m["frame"] for m in proof.get("matched",[])})
        if len(ids)<3:continue
        chosen=sorted({ids[0],ids[len(ids)//2],ids[-1]})
        checks=[]
        for i in chosen:
            objects=[v for v in frames[i]["vehicles"] if v["track_id"]==track.get("track_id")]
            if not objects:continue
            obj=objects[0]
            try:
                pts,_=raw_point_support(frames[i],obj)
            except (OSError,ValueError):continue
            if pts>=5:
                checks.append(dict(frame=i,points=pts,annotation=frames[i]["annotation"],lidar=frames[i]["lidar"]))
        if len(checks)>=3 and proof.get("matched") and len(track.get("frames",[]))>=6:
            proof["raw_point_support"]=checks
            item["verified"]=True;item["status"]="verified"
            item["rule"]="calibrated_relative_pass_and_raw_lidar"

    # Compare stable native track IDs across the same time window and remove
    # the common lateral displacement, so camera/ego steering is not mistaken
    # for other vehicles changing lanes.
    native_tracks={}
    for frame in frames:
        for obj in frame["vehicles"]:
            if not obj["track_id"] or obj["points"]<10:continue
            x,y,z=obj["position"]
            if 3<x<55 and abs(y)<8:
                native_tracks.setdefault(obj["track_id"],[]).append((frame["index"],obj))
    window=[]
    for tid,track in native_tracks.items():
        if len(track)<12 or track[0][0]>len(frames)*.15 or track[-1][0]<len(frames)*.85:continue
        delta=track[-1][1]["position"][1]-track[0][1]["position"][1]
        window.append((tid,track,delta))
    motion_risk=[]
    if len(window)>=3 and geometry and geometry["heading_range_deg"]<=5:
        common=float(np.median([x[2] for x in window]))
        fused={}
        for label,tracks_found in (summary or {}).get("proof",{}).get("objects",{}).items():
            for tr in tracks_found:
                if tr.get("source")!="lidar_camera":continue
                for i,box,iou in zip(tr["frames"],tr["boxes"],tr.get("projection_iou",[])):
                    if iou>=.45:fused[(tr.get("track_id"),i)]=box
        for tid,track,delta in window:
            relative=delta-common
            if abs(relative)<1.4:continue
            first,last=track[0][0],track[-1][0]
            duration=frames[last]["timestamp"]-frames[first]["timestamp"]
            if duration<2.5:continue
            motion_risk.append(dict(track_id=tid,lateral_change_m=round(relative,3)))
            # A lane-change candidate needs a continuous relative lateral
            # motion, camera match of the same ID and raw LiDAR returns.
            sign=1 if relative>0 else -1
            positions=[(obj["position"][1]-track[0][1]["position"][1])-common*(i-first)/max(1,last-first) for i,obj in track]
            monotonic=sum(sign*(b-a)>=-.20 for a,b in zip(positions,positions[1:]))/max(1,len(positions)-1)
            matched=[(i,obj,fused[(tid,i)]) for i,obj in track if (tid,i) in fused]
            # Only promote observable, sustained lateral motion across a lane-sized interval.
            if abs(relative)<1.8 or abs(relative)>4.8 or monotonic<.82 or len(matched)<8:continue
            supporting=[]
            for i,obj,box in (matched[0],matched[len(matched)//2],matched[-1]):
                try:points,_=raw_point_support(frames[i],obj)
                except (OSError,ValueError):continue
                if points>=5:supporting.append(dict(frame=i,points=points,box=box,lidar=frames[i]["lidar"],annotation=frames[i]["annotation"]))
            if len(supporting)==3:
                results.append(dict(label="车辆变道",status="observed",verified=False,rule="native_track_lateral_change_camera_match",
                    proof=dict(track_id=tid,frames=[i for i,_ in track],positions=[obj["position"] for _,obj in track],
                               ego_common_shift_m=round(common,3),lateral_change_m=round(relative,3),raw_point_support=supporting,
                               matched_camera_frames=len(matched),monotonic=round(monotonic,3))))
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
            sample_indices=sorted({indices[round(i*(len(indices)-1)/4)] for i in range(5)})
            support={str(i):supported_vehicles(i) for i in sample_indices if i<len(frames)}
            minimum=proof.get("min_vehicles",3)
            if sum(len(v)>=minimum for v in support.values())<3:continue
            proof['lidar_vehicle_support']=support
            if item["label"]=="排队等待" or "红绿灯" not in (summary or {}).get("confirmed",{}).get("traffic_sign",[]):
                item["verified"]=True;item["status"]="verified"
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
    return dict(policy=POLICY,state='annotated_lidar_assessed',events=results,metadata_candidates=metadata_candidates,metadata_raw=metadata_raw,night_visual=night_visual,
                metadata_sources=[f['annotation'] for f in frames],ego_speed_mps=[round(x,3) for x in speeds],
                timestamps=[f['timestamp'] for f in frames],ego_geometry=geometry,source_frame_count=len(frames),
                motion_risk=motion_risk,native_track_count=len(window),event_assessment=dict(
                  camera_front_vehicle_counts=counts,relative_motion_assessed=bool(len(window)>=3 and geometry and geometry["heading_range_deg"]<=5),
                  native_tracks=len(native_tracks),pose_frames=len(frames)))
