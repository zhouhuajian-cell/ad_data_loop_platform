"""Evidence-backed expansion of RU events using camera observations and calibrated native trajectories."""
from collections import defaultdict, Counter
import math
import numpy as np
import cv2
import clip_evidence as E
from clip_lidar_evidence import read_lidar_evidence
from clip_xml_objects import raw_point_support
from clip_traffic_rules import runs

POLICY="ru-camera-trajectory-events-v3"


def pose_coordinates(frames):
    xy=np.array([f["ego_xyz"][:2] for f in frames],dtype=float)
    yaw=np.array([f["ego_yaw"] for f in frames],dtype=float)
    if not np.isfinite(yaw).all():return None
    yaw=np.unwrap(yaw)
    delta=xy[-1]-xy[0]
    distance=float(np.linalg.norm(delta))
    if distance>=3:
        course=math.atan2(delta[1],delta[0]);raw=float(np.mean(yaw))
        difference=math.atan2(math.sin(course-raw),math.cos(course-raw))
        offset=math.pi if abs(difference)>math.pi/2 else 0
        direction=raw+offset
        alignment=abs(math.atan2(math.sin(course-direction),math.cos(course-direction)))
        if alignment>.32:return None
    elif distance<.7:
        offset=0
    else:return None
    angles=yaw+offset
    origin=angles[0];c,s=math.cos(origin),math.sin(origin)
    transform=np.array([[c,s],[-s,c]])
    local=(xy-xy[0])@transform.T
    return local,angles-origin,distance,float(np.degrees(np.ptp(angles)))


def projected_matches(frames,detection,summary):
    from PIL import Image
    with Image.open(frames[0]["image"]) as im:width,height=im.size
    fused={}
    for tracks in summary.get("proof",{}).get("objects",{}).values():
        for track in tracks:
            if track.get("source")!="lidar_camera":continue
            for idx,box,score in zip(track["frames"],track["boxes"],track.get("projection_iou",[])):
                if score>=.4:fused[(idx,track.get("track_id"))]=box
    all_tracks=defaultdict(list);coverage=[]
    for fr,det in zip(frames,detection["frames"]):
        i=fr["index"];visual=E.object_detections(det)
        relevant=[d for d in visual if d["label"] in ("小车","大车","公交车","行人","两轮车") and d["box"][3]>.37 and
                  (d["box"][2]-d["box"][0])*(d["box"][3]-d["box"][1])>=.0005 and .04<E.center(d["box"])[0]<.96]
        objects=[o for o in fr["vehicles"]+fr["vulnerable"] if o["track_id"] and o["points"]>=5 and abs(o["position"][1])<12 and -8<o["position"][0]<65]
        visible=[o for o in objects if o["position"][0]>1]
        matched={};used=set();possibilities=[]
        if visible:
            cal=fr["calibration"];xy=np.array([o["position"] for o in visible],float)
            uv=cv2.projectPoints(xy,np.array(cal["rvec"]),np.array(cal["tvec"]),np.array(cal["K"]).reshape(3,3),np.array(cal["distortion"]))[0].reshape(-1,2)/[width,height]
            for j,(obj,point) in enumerate(zip(visible,uv)):
                if not np.isfinite(point).all() or not (0<point[0]<1 and 0<point[1]<1):continue
                pred=fused.get((i,obj["track_id"]))
                for k,d in enumerate(relevant):
                    label=d["label"]
                    if obj["group"]=="Vehicle" and label not in ("小车","大车","公交车") or obj["group"]=="Pedestrian" and label!="行人" or obj["group"]=="Rider" and label!="两轮车":continue
                    x,y,X,Y=d["box"]
                    if not x<=point[0]<=X or not y<=point[1]<=Y:continue
                    dx,dy=E.center(d["box"]);distance=math.hypot((point[0]-dx)/max(X-x,.01),(point[1]-dy)/max(Y-y,.01))
                    score=1-distance+(E.overlap(pred,d["box"]) if pred else 0)
                    possibilities.append((score,j,k))
            for score,j,k in sorted(possibilities,reverse=True):
                if j in matched or k in used:continue
                matched[j]=relevant[k]["box"];used.add(k)
        id_matches={id(visible[j]):box for j,box in matched.items()}
        for obj in objects:
            all_tracks[(obj["group"],obj["track_id"])].append(dict(i=i,obj=obj,box=id_matches.get(id(obj))))
        unknown_critical=sum(k not in used and d["label"] in ("行人","两轮车") and .25<E.center(d["box"])[0]<.75 and d["box"][3]>.52 for k,d in enumerate(relevant))
        coverage.append(dict(frame=i,visual=len(relevant),matched=len(used),unmatched_vru=unknown_critical))
    return all_tracks,coverage


def analyze(source,detection,summary,context):
    frames=read_lidar_evidence(source,include_vulnerable=True)["frames"]
    timestamps=np.array([f["timestamp"] for f in frames]);pose=pose_coordinates(frames)
    if pose is None:return dict(policy=POLICY,state="uncertain_pose",events=[],negative=False)
    translation,angles,distance,heading_range=pose
    tracks,coverage=projected_matches(frames,detection,summary)
    old=context.get("lidar_events",{});speeds=np.array(old.get("ego_speed_mps",[]),float)
    if len(speeds)!=len(frames)-1:return dict(policy=POLICY,state="invalid_speed",events=[],negative=False)
    speeds=np.r_[speeds,speeds[-1]]
    confirmed=set(summary.get("confirmed",{}).get("events",[]));confirmed.update(e["label"] for e in old.get("events",[]) if e.get("verified"))
    road=context.get("verified",{}).get("road_shape",[])
    observations=context.get("geometry",{}).get("observations",[])
    road_visible=sum(o.get("road_pixels",0)>=4500 for o in observations)
    intersection=context.get("verified",{}).get("junction",[])
    raw_cache={};events=[];risks=[];assessed=[];queue_by_frame=defaultdict(list)
    def raw_support(entries):
        supported=[]
        for x in entries:
            i=x["i"]
            try:count,cloud=raw_point_support(frames[i],x["obj"],raw_cache.get(i));raw_cache[i]=cloud
            except (OSError,ValueError):continue
            if count>=5:supported.append(dict(frame=i,points=count,box=x["box"],pointcloud=frames[i]["lidar"]))
        return supported
    def positive(label,key,track,positions,rule):
        matched=[x for x in track if x["box"] is not None]
        if len(matched)<5 or timestamps[matched[-1]["i"]]-timestamps[matched[0]["i"]]<.4:return
        chosen=[matched[j] for j in sorted({0,len(matched)//2,len(matched)-1})]
        checks=raw_support(chosen)
        if len(checks)!=3:return
        events.append(dict(label=label,verified=True,rule=rule,proof=dict(track_id=key[1],group=key[0],frames=[e["i"] for e in track],
            positions=np.round(positions,3).tolist(),camera_frames=[e["i"] for e in matched],camera_boxes=[e["box"] for e in matched],raw_point_support=checks)))
    for key,track in tracks.items():
        matched=[e for e in track if e["box"] is not None]
        if len(track)<6 or len(matched)<3:continue
        indices=np.array([e["i"] for e in track]);duration=timestamps[indices[-1]]-timestamps[indices[0]]
        if duration<.6:continue
        local=np.array([e["obj"]["position"][:2] for e in track],float)
        c,s=np.cos(angles[indices]),np.sin(angles[indices]);world=np.column_stack((local[:,0]*c-local[:,1]*s,local[:,0]*s+local[:,1]*c))+translation[indices]
        # Use robust end windows to avoid a single noisy 3D point deciding an event.
        width=min(4,len(track)//3);a=np.median(world[:width],axis=0);b=np.median(world[-width:],axis=0);dx,dy=b-a
        lateral=float(dy);longitudinal=float(dx);matched_ratio=len(matched)/len(track)
        if len(matched)>=5 and duration>=1 and matched_ratio>=.25:assessed.append(dict(id=key[1],group=key[0],camera_frames=len(matched),span=round(float(duration),2),lateral=round(lateral,2)))
        if key[0]=="Vehicle":
            for k,e in enumerate(track):
                x,y=local[k]
                if e["box"] is not None and 2<x<40 and abs(y)<4.5 and abs(longitudinal)/duration<=4.5 and abs(lateral)<1.5:
                    queue_by_frame[e["i"]].append(e)
            if duration>=1.4 and abs(lateral)>=1.25 and np.min(abs(local[:,1]))<=5.2 and np.any((local[:,0]>2)&(local[:,0]<40)):
                risks.append(dict(group=key[0],id=key[1],type="lateral",change=round(lateral,2)))
            monotone=sum(np.sign(lateral)*(v-u)>=-.20 for u,v in zip(world[:,1],world[1:,1]))/max(1,len(world)-1)
            if heading_range<=4 and "直路" in road and "路口" not in intersection and duration>=2 and 2.1<=abs(lateral)<=4.8 and monotone>=.80 and longitudinal>4 and abs(lateral)<abs(longitudinal)*.65 and len(matched)>=10:
                positive("车辆变道",key,track,world,"world_trajectory_lateral_change_on_visible_straight_road")
            side=local[:,1];front=local[:,0];same_side=np.all(side>1.7) or np.all(side< -1.7)
            if duration>=1.2 and same_side and np.max(abs(side))<=7 and np.min(front)<4 and np.max(front)>5 and np.ptp(front)>=5:
                risks.append(dict(group=key[0],id=key[1],type="partial_relative_pass",relative_range=round(float(np.ptp(front)),2)))
            if duration>=2 and heading_range<=6 and same_side and np.max(abs(side))<=7 and longitudinal>=4 and ((front[0]<=-1.5 and front[-1]>=4) or (front[0]>=4 and front[-1]<=-1.5)):
                positive("车辆超车",key,track,world,"same_direction_relative_pass_and_camera_track")
            # A genuine oncoming meeting must pass the ego vehicle on a nearby
            # opposing lane, with a measured opposite longitudinal trajectory.
            if duration>=1.4 and heading_range<=7 and same_side and np.max(abs(side))<=5.0 and np.min(abs(side))>=1.7 and longitudinal<=-5 and front[0]>=8 and front[-1]<=1.5 and len(matched)>=6 and "高速公路" not in context.get("verified",{}).get("scene",[]):
                positive("对向会车",key,track,world,"opposite_direction_vehicle_meeting_camera_and_points")
            if duration>=2.7 and len(matched)>=12 and heading_range<=5 and np.all(abs(side)<=2.0) and np.min(front)>3 and np.max(front)<35 and longitudinal>3:
                k=max(5,len(track)//4);start_speed=(world[k-1,0]-world[0,0])/max(.1,timestamps[indices[k-1]]-timestamps[indices[0]])
                end_speed=(world[-1,0]-world[-k,0])/max(.1,timestamps[indices[-1]]-timestamps[indices[-k]])
                own_start=float(np.median(speeds[indices[:k]]));own_end=float(np.median(speeds[indices[-k:]]))
                if start_speed>=3.5 and end_speed>=0.5 and start_speed-end_speed>=2.5 and own_start-own_end>=2.5 and abs(float(front[-1]-front[0]))<=6:
                    positive("跟车减速",key,track,world,"measured_lead_vehicle_and_ego_decelerate_together")
        else:
            near=(local[:,0]>2)&(local[:,0]<35)&(abs(local[:,1])<5)
            if near.any() and duration>=.8 and abs(lateral)>=.75:
                risks.append(dict(group=key[0],id=key[1],type="vru_motion",change=round(lateral,2)))
            # Physical passage from one side of the ego lane to the opposite half.
            first_y=float(np.median(local[:width,1]));last_y=float(np.median(local[-width:,1]))
            if heading_range<=5 and duration>=1.2 and near.sum()>=6 and abs(lateral)>=2 and abs(lateral)>abs(longitudinal)*.8 and ((first_y>=1.8 and last_y<=-.6) or (first_y<=-1.8 and last_y>=.6)) and len(matched)>=6:
                positive("行人横穿" if key[0]=="Pedestrian" else "非机动车横穿",key,track,world,"visible_vru_crosses_ego_lane_with_world_trajectory")
    # Queue evidence uses the camera-associated vehicles and actual 3D positions,
    # including the ego vehicle as the third participant in a visible queue.
    for label,minimum,low,high in (("排队等待",2,0,.9),("拥堵缓行",3,.5,3.2)):
        flags=[]
        for i,speed in enumerate(speeds):
            objs=queue_by_frame[i];own=sum(abs(x["obj"]["position"][1])<1.8 for x in objs)
            flags.append(low<=speed<=high and len(objs)>=minimum and own>=1)
        groups=[(a,b) for a,b in runs(flags) if b-a>=12 and timestamps[b-1]-timestamps[a]>=1.8]
        if not groups:continue
        a,b=max(groups,key=lambda x:x[1]-x[0]);idx=sorted({a,(a+b)//2,b-1});checks=[]
        for i in idx:
            supported=raw_support(queue_by_frame[i])
            if len(supported)>=minimum:checks.append(dict(frame=i,vehicles=supported))
        if len(checks)==3 and (label!="拥堵缓行" or "红绿灯" not in summary.get("confirmed",{}).get("traffic_sign",[])):
            events.append(dict(label=label,verified=True,rule="camera_associated_slow_vehicle_queue",proof=dict(frames=list(range(a,b)),ego_speed_mps=np.round(speeds[a:b],3).tolist(),raw_point_support=checks)))
    # A no-event label is a positive assessment of the visible time window.
    # Require dense camera association, no unresolved motion, and no unexplained near VRU.
    visual=sum(x["visual"] for x in coverage);matched=sum(x["matched"] for x in coverage)
    coverage_ratio=matched/max(1,visual)
    good_frames=sum(x["visual"]==0 or x["matched"]/x["visual"]>=.65 for x in coverage)
    unresolved_vru=sum(x["unmatched_vru"]>0 for x in coverage)
    old_positive=any(e.get("label")!="无事件" for e in old.get("events",[]))
    camera=assess_camera_tracks(detection,frames)
    queue_risk=float(np.median(speeds))<=3 and sum(len(q)>=2 for q in queue_by_frame.values())>=len(frames)*.35
    camera_complete=camera["coverage"]>=.90 and camera["near_short_tracks"]==0 and not camera["risks"] and heading_range<=5
    native_complete=visual==0 or coverage_ratio>=.78 and good_frames>=len(frames)*.80 and len(assessed)>=1
    negative=not events and not risks and not camera["risks"] and not queue_risk and not old_positive and not (confirmed-{"无事件"}) and road_visible>=4 and heading_range<=8 and (distance>=3 or distance<.7) and unresolved_vru<=1 and (native_complete or camera_complete) and float(np.max(speeds)-np.min(speeds))<=5.0
    events.extend(ego_motion_events(detection,timestamps,speeds,road_visible))
    if events:negative=False
    return dict(policy=POLICY,state="assessed",events=events,negative=bool(negative),risks=risks,assessment=dict(camera_tracks=camera,queue_risk=bool(queue_risk),camera_visible=visual,camera_matched=matched,coverage=round(coverage_ratio,3),good_frames=good_frames,unmatched_near_vru_frames=unresolved_vru,assessed_tracks=assessed,frame_count=len(frames),ego_distance_m=round(distance,2),heading_range=round(heading_range,2),speed_range=round(float(np.max(speeds)-np.min(speeds)),2)),source_frames=[f["annotation"] for f in frames])


def assess_camera_tracks(detection,frames):
    """Review independent appearance-based visual tracks across the complete Clip."""
    def relevant(frame):
        return [d for d in E.object_detections(frame) if d["label"] in ("小车","大车","公交车","行人","两轮车") and d["box"][3]>.37 and
                (d["box"][2]-d["box"][0])*(d["box"][3]-d["box"][1])>=.0005 and .04<E.center(d["box"])[0]<.96]
    tracks=E.tracks(detection["frames"],relevant);total=0;assessed=0;risks=[];near_short=0
    for t in tracks:
        total+=len(t);label=E.track_label(t);boxes=[d["box"] for d in t];positions=[E.center(b) for b in boxes]
        heights=[b[3]-b[1] for b in boxes];bottoms=[b[3] for b in boxes]
        if len(t)<5:
            if max(bottoms,default=0)>.66 and max(heights,default=0)>.11:near_short+=1
            continue
        assessed+=len(t)
        dx=positions[-1][0]-positions[0][0];side=min(positions[0][0],positions[-1][0])<.32 or max(positions[0][0],positions[-1][0])>.68
        if label in ("行人","两轮车") and abs(dx)>=.045 and max(bottoms)>.48 and any(.20<p[0]<.80 for p in positions):
            risks.append(dict(label=label,reason="visible_near_vru_lateral_motion",frames=[x["frame"] for x in t]))
        if label in ("小车","大车","公交车") and max(bottoms)>.58 and (abs(dx)>.09 or side and max(heights)/max(min(heights),.005)>2.0):
            risks.append(dict(label=label,reason="visible_close_lateral_or_passing_motion",frames=[x["frame"] for x in t]))
    return dict(coverage=round(assessed/max(1,total),3) if total else 1.0,observations=total,assessed=assessed,near_short_tracks=near_short,risks=risks)


def flow_measure(a,b):
    """Use static image feature movement after excluding vehicle and hood pixels."""
    im1=E.read_matching_frame(a);im2=E.read_matching_frame(b)
    g1=cv2.cvtColor(cv2.resize(im1,(640,360)),cv2.COLOR_BGR2GRAY);g2=cv2.cvtColor(cv2.resize(im2,(640,360)),cv2.COLOR_BGR2GRAY)
    mask=np.zeros_like(g1);mask[90:280,25:615]=255
    for det in E.object_detections(a):
        x,y,X,Y=[int(v*(640 if i%2==0 else 360)) for i,v in enumerate(det["box"])];mask[max(0,y-4):min(360,Y+4),max(0,x-4):min(640,X+4)]=0
    points=cv2.goodFeaturesToTrack(g1,maxCorners=160,qualityLevel=.025,minDistance=8,mask=mask)
    if points is None or len(points)<16:return None
    new,status,_=cv2.calcOpticalFlowPyrLK(g1,g2,points,None,winSize=(21,21),maxLevel=3)
    if new is None or status is None:return None
    valid=status.reshape(-1)==1
    if valid.sum()<12:return None
    return dict(pixels=round(float(np.median(np.linalg.norm((new-points).reshape(-1,2)[valid],axis=1))),2),features=int(valid.sum()))


def ego_motion_events(detection,timestamps,speeds,road_visible):
    if road_visible<4 or len(speeds)<30:return []
    n=len(speeds);window=max(5,n//7);start=float(np.median(speeds[:window]));end=float(np.median(speeds[-window:]));label=None
    if start<=.7 and end>=2.8 and end-start>=2.5:label="自车起步"
    elif end<=.7 and start>=2.8 and start-end>=2.5:label="自车停车"
    if not label:return []
    frames=detection["frames"];a=flow_measure(frames[0],frames[min(5,window-1)]);b=flow_measure(frames[n-window],frames[min(n-1,n-window+5)])
    if not a or not b:return []
    high=b if label=="自车起步" else a;low=a if label=="自车起步" else b
    if high["pixels"]<2 or high["pixels"]<max(.8,low["pixels"])*1.7:return []
    return [dict(label=label,verified=True,rule="measured_ego_speed_change_and_static_camera_optical_flow",proof=dict(frames=[0,min(5,window-1),n-window,min(n-1,n-window+5)],
        start_speed_mps=round(start,2),end_speed_mps=round(end,2),first_flow=a,last_flow=b,ego_speed_mps=np.round(speeds,3).tolist()))]
