"""Time-aligned motion evidence. No labels, model votes or database writes."""
import math
from pathlib import Path
from statistics import median
import numpy as np
import cv2
if __package__:
    from . import scene_ego_flow as flow,scene_lidar as lidar
else:
    import scene_ego_flow as flow,scene_lidar as lidar


def cx(d):
    return sum(d["box"][::2])*.5


def width(d):
    return d["box"][2]-d["box"][0]


def times(c):
    try:
        ts=list(c.get("times") or [float(Path(f["path"]).stem) for f in c["frames"]])
        if len(ts)==len(c["frames"]) and all(.025<=y-x<=.65 for x,y in zip(ts,ts[1:])):
            return ts
    except (ValueError,KeyError,TypeError):
        pass
    return []


def sequences(track,allowed,ts):
    run=[]
    for d in sorted(track,key=lambda x:x["frame"]):
        i=d["frame"]
        if i not in allowed or d.get("score",1)<.4 or width(d)<.006:
            continue
        if run:
            a=run[-1]
            delta=ts[i]-ts[a["frame"]]
            if (not 0<delta<=.65 or i-a["frame"]>2 or
                    abs(cx(d)-cx(a))>max(.04,1.1*width(a),.3*delta) or
                    not .48<width(d)/width(a)<2.1):
                yield run
                run=[]
        run.append(d)
    if run:
        yield run


def span(t,ts):
    return ts[t[-1]["frame"]]-ts[t[0]["frame"]]


def cut_proposal(t,ts):
    if len(t)<6 or span(t,ts)<.65:
        return
    for i,a in enumerate(t[:-5]):
        sign=1 if cx(a)>.5 else -1
        if abs(cx(a)-.5)<.105 or width(a)<.035:
            continue
        for j in range(i+3,len(t)-1):
            b=t[j]
            dt=ts[b["frame"]]-ts[a["frame"]]
            if dt>4:
                break
            if dt<.35 or b["box"][3]<.49 or abs(cx(b)-.5)>.095:
                continue
            if sign*(cx(a)-cx(b))<max(.075,.5*width(b)) or width(b)<.78*width(a):
                continue
            end=next((k for k in range(j+1,len(t)) if ts[t[k]["frame"]]-ts[b["frame"]]>=.38),None)
            if end is None or any(abs(cx(d)-.5)>.11 for d in t[j:end+1]):
                continue
            return t[i:end+1],j-i


def dart_proposal(c,t,ts,vehicles):
    if len(t)<3 or t[0]["frame"]<2:
        return
    a=t[0]
    f=a["frame"]
    x,y,r,b=a["box"]
    if b<.4 or a.get("rider_support"):
        return
    for tid,cars in vehicles:
        if not all(i in cars for i in (f-2,f-1,f)):
            continue
        l,u,z,v=cars[f]["box"]
        if not (v-.18<=b<=v+.045 and u<b and (z-l)*(v-u)>1.7*(r-x)*(b-y)):
            continue
        side=1 if cx(a)>(l+z)/2 else -1
        edge=2 if side==1 else 0
        start=side*(cx(a)-cars[f]["box"][edge])
        if not -width(a)<=start<=max(.012,.65*width(a)):
            continue
        for j,d in enumerate(t[2:],2):
            i=d["frame"]
            dt=ts[i]-ts[f]
            if dt>1.2:
                break
            if i not in cars or dt<.18:
                continue
            gain=side*(cx(d)-cars[i]["box"][edge])-start
            inward=abs(cx(a)-.5)-abs(cx(d)-.5)
            if (gain>=max(.025,.9*width(a)) and inward>=.022 and abs(cx(d)-.5)<.24
                    and side*(cx(d)-cx(a))>=.022 and gain/dt>=.04):
                return t[:j+1],tid,side


def brake_proposal(t,ts):
    if len(t)<5 or span(t,ts)<.55:
        return
    def near(d):
        l,u,r,b=d["box"]
        return abs(cx(d)-.5)<.125 and b>=.49 and b-u>=.072 and r-l>=.065
    best=None
    for i,a in enumerate(t[:-4]):
        if not near(a):
            continue
        for j in range(i+4,len(t)):
            dt=ts[t[j]["frame"]]-ts[a["frame"]]
            if dt>2.5 or not near(t[j]):
                break
            if dt<.55:
                continue
            gain=median(width(d) for d in t[j-1:j+1])/median(width(d) for d in t[i:i+2])
            if gain>=1.10 and (not best or gain>best[0]) and all(near(d) for d in t[i:j]):
                best=(gain,i,j)
    if best:
        return t[best[1]:best[2]+1]


def sample(t,n):
    return [t[i] for i in sorted(set(np.linspace(0,len(t)-1,n).round().astype(int)))]


def read(c,i):
    if not 0<=i<len(c["frames"]):
        return None
    f=c["frames"][i]
    if not f.get("source_sha256") or not f.get("readable"):
        return None
    try:
        return flow.ce.read_matching_frame(f)
    except (ValueError,OSError,cv2.error):
        return None


def lane_limits(im,foot):
    """Estimate both painted lane boundaries at the same scanline as the target."""
    if im is None or not .47<foot<.94:
        return None
    bgr=cv2.resize(im,(640,360),interpolation=cv2.INTER_AREA)
    hue,s,v=cv2.split(cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV))
    paint=((v>160)&((s<76)|((hue>12)&(hue<38)&(s>90)))).astype(np.uint8)*255
    edges=cv2.Canny(paint,50,120)
    edges[:175]=0
    edges[322:]=0
    lines=cv2.HoughLinesP(edges,1,np.pi/180,23,minLineLength=36,maxLineGap=24)
    if lines is None:
        return None
    sides=[[],[]]
    for x,y,r,b in lines.reshape(-1,4):
        if abs(b-y)<23:
            continue
        slope=(r-x)/(b-y)
        if not .38<abs(slope)<3.6:
            continue
        bottom=x+(310-y)*slope
        top=x+(174-y)*slope
        if abs(top-320)>106 or not 75<abs(bottom-320)<318 or (bottom-320)*slope<=0:
            continue
        sides[int(slope>0)].append((float(bottom),float(slope)))
    if not all(sides):
        return None
    pair=[]
    for side in sides:
        # Nearest plausible lane marking with more than one supporting edge.
        candidates=[p for p in side if sum(abs(p[0]-u)<24 and abs(p[1]-v)<.24 for u,v in side)>=2]
        if not candidates:
            return None
        x,slope=min(candidates,key=lambda p:abs(p[0]-320))
        pair.append((x+(foot*360-310)*slope)/640)
    return pair if .035<pair[1]-pair[0]<.86 and pair[0]<.54 and pair[1]>.46 else None


def lane_position(c,d):
    limits=lane_limits(read(c,d["frame"]),d["box"][3])
    if limits:
        return (cx(d)-limits[0])/(limits[1]-limits[0])


def camera_shift(c,i,j):
    a,b=[flow._gray_frame(c["frames"][k]) for k in (i,j)]
    if a is None or b is None:
        return None
    pair=flow._track_shift(a,b,flow._bg_mask(c,i,.15,.52))
    if pair is None:
        return None
    dx=(pair[1][:,0]-pair[0][:,0])/float(flow.W_SMALL)
    if len(dx)<8 or np.median(abs(dx-np.median(dx)))>.025:
        return None
    return float(np.median(dx))


def measured(t):
    return [d for d in t if d.get("lidar_points",0)>=3 and
            all(k in d for k in ("world_xy","ego_yaw","obs_ts","x_m","y_m")) and
            1<d["x_m"]<70 and np.isfinite([*d["world_xy"],d["ego_yaw"],d["obs_ts"],d["y_m"]]).all()]


def world_axis(t):
    yaw=t[0]["ego_yaw"]
    if any(abs(math.remainder(d["ego_yaw"]-yaw,2*math.pi))>.12 for d in t):
        return None
    xy=np.asarray([d["world_xy"] for d in t])
    xy-=xy[0].copy()
    times=np.asarray([d["obs_ts"] for d in t])
    dt=np.diff(times)
    if np.any(dt<.025) or np.any(dt>.65):
        return None
    co,si=math.cos(yaw),math.sin(yaw)
    axis=xy@np.array([[co,-si],[si,co]])
    return times-times[0],axis[:,0],axis[:,1]


def common_shift(c,m,before,after):
    # If neighboring tracks also slide across the camera, the ego car may be changing lanes.
    ids={d["frame"] for d in m}
    neighbors=[]
    for tr in c["tracks"]:
        if not tr or any(d is m[0] for d in tr):
            continue
        if tr[0].get("raw_label",tr[0]["label"]) not in ("car","bus","truck"):
            continue
        peers=[d for d in measured(tr) if d["frame"] in ids and abs(d["y_m"])<4.5 and d["x_m"]<45]
        if len(peers)<max(5,.8*len(m)):
            continue
        neighbors.append(median(d["y_m"] for d in peers[-2:])-median(d["y_m"] for d in peers[:2]))
    return bool(neighbors and median(neighbors)*(after-before)>0 and
                abs(median(neighbors))>=max(1.35,.65*abs(after-before)))


def cut_evidence(c,t,j):
    a=t[0]
    m=measured(t)
    if len(m)>=5:
        axis=world_axis(m)
        if axis is None:
            return None,"转向或测距不连续"
        dt,x,y=axis
        before=median(d["y_m"] for d in m[:2])
        after=median(d["y_m"] for d in m[-2:])
        delta=median(y[-2:])-median(y[:2])
        if x[-1]<2*abs(delta) or common_shift(c,m,before,after):
            return None,"横穿或邻车同步横移"
        if (abs(before)>=1.85 and abs(after)<=1.35 and before*delta<0
                and abs(delta)>=1.25 and abs(delta)<5.5 and x[-1]>1.5
                and abs(delta-(after-before))<.95 and np.max(abs(np.diff(y)))<1.25
                and dt[-1]>=.65 and max(d["x_m"] for d in m[-2:])<=42):
            return dict(method="ego_corridor_3d",lateral_m=round(delta,2),
                        start_y_m=round(before,2),end_y_m=round(after,2)),None
        return None,"未持续进入自车走廊或横向运动来自自车"
    if c.get("sensor_source"):
        return None,"三维轨迹不足"
    # Reject crossing traffic and side views before estimating road markings.
    if any(width(d)>1.65*(d["box"][3]-d["box"][1]) for d in t[-2:]):
        return None,"侧向横穿或侧视"
    idx=sorted({0,1,max(1,j-1),j,len(t)-2,len(t)-1})
    lane=[lane_position(c,t[i]) for i in idx]
    if any(p is None for p in lane):
        return None,"双侧车道边界不足"
    if not (all(p<-.03 for p in lane[:2]) or all(p>1.03 for p in lane[:2])):
        return None,"起点不在相邻车道"
    if not all(.12<p<.88 for p in lane[-2:]):
        return None,"未在本车道保持"
    shift=camera_shift(c,a["frame"],t[-1]["frame"])
    if shift is None or abs(shift)>.07 or (cx(t[-1])-cx(a)-shift)*(.5-cx(a))<=0:
        return None,"自车转向未排除"
    return dict(method="lane_crossing",lane_positions=[round(p,2) for p in lane],background_dx=round(shift,3)),None


def dart_evidence(c,t,tid,side,ts):
    a,b=t[0],t[-1]
    f=a["frame"]
    cars={d["frame"]:d for d in c["tracks"][tid]}
    edge=2 if side==1 else 0
    px=cars[f-1]["box"][edge]
    # Extrapolate the pedestrian one frame backwards relative to the moving occluder.
    dt=span(t,ts)
    gap=side*(cx(a)-cars[f]["box"][edge])
    gap_end=side*(cx(b)-cars[b["frame"]]["box"][edge])
    prior=px+side*(gap-(gap_end-gap)*(ts[f]-ts[f-1])/dt)
    l,top,r,bot=cars[f-1]["box"]
    if not l<=prior<=r or not top<(a["box"][1]+a["box"][3])/2<bot:
        return None,"首现前未被车体遮挡"
    if any(not c["frames"][i].get("source_sha256") for i in (f-2,f-1)):
        return None,"遮挡前帧不足"
    m=measured(t)
    if len(m)>=3:
        axis=world_axis(m)
        if axis is None or axis[0][-1]<.18:
            return None,"无法补偿自车运动"
        dt3,x,y=axis
        speed=abs(y[-1])/dt3[-1]
        if not (1.1<=speed<=6.5 and abs(m[-1]["y_m"])<abs(m[0]["y_m"]) and abs(m[-1]["y_m"])<2.2):
            return None,"横向速度或进入方向不符"
        return dict(method="emergence_3d",speed_mps=round(speed,2),occluder=tid),None
    shift=camera_shift(c,f,b["frame"])
    pos=lane_position(c,b)
    if shift is None or pos is None or not .02<pos<.98:
        return None,"缺少可靠背景运动或车道内落脚点"
    net=side*(cx(b)-cx(a)-shift)
    if net<max(.03,width(a)) or net/dt<.06:
        return None,"背景补偿后未快速横移"
    return dict(method="emergence_2d",occluder=tid,relative_dx=round(net,3)),None


def deceleration(t):
    """Fit forward position in an ego-compensated world frame over >=1.2 seconds."""
    m=measured(t)
    if len(m)<7 or max(abs(d["y_m"]) for d in m)>2.15:
        return None
    axis=world_axis(m)
    if axis is None:
        return None
    dt,x,y=axis
    if dt[-1]<1.2 or dt[-1]>4.5 or np.ptp(y)>1.4:
        return None
    qa,v0,p=np.polyfit(dt,x,2)
    error=np.abs(x-np.polyval([qa,v0,p],dt))
    # Robust independent check using early and late pairwise median velocity.
    def slope(d,r):
        return median((r[j]-r[i])/(d[j]-d[i]) for j in range(1,len(d)) for i in range(j) if d[j]>d[i])
    n=(len(x)+1)//2
    v1=slope(dt[:n],x[:n])
    v2=slope(dt[-n:],x[-n:])
    if (max(error)>.65 or np.mean(error)>.27 or not -10<=2*qa<=-3 or not 3<=v0<=50
            or v0+2*qa*dt[-1]<-1 or v1-v2<2.0 or v2<-.6):
        return None
    return dict(method="world_deceleration",accel_mps2=round(float(2*qa),2),
                speed_before=round(v1,2),speed_after=round(v2,2),samples=len(m))


def onset(scores):
    for i in range(1,len(scores)-1):
        if min(scores[i:i+2])>=.012 and min(scores[i:i+2])-min(scores[:i])>=.008:
            return i
    return None


def proposals(c,mode,targets,is_target,obs,ts):
    vehicles=[(i,{d["frame"]:d for d in tr if d.get("score",1)>=.4})
              for i,tr in enumerate(c["tracks"]) if tr and is_target(tr[0],"vehicle")]
    if mode=="dart" and not vehicles:
        return
    for tid,tr in enumerate(c["tracks"]):
        if not tr or not any(is_target(tr[0],k) for k in targets):
            continue
        if mode=="dart" and not (is_target(tr[0],"person") or is_target(tr[0],"rider")):
            continue
        if mode!="dart" and not (is_target(tr[0],"vehicle") or is_target(tr[0],"motorcycle")):
            continue
        for t in sequences(tr,obs,ts):
            if mode=="cut":
                found=cut_proposal(t,ts)
                if found:
                    yield tid,found[0],found[1]
            elif mode=="dart":
                found=dart_proposal(c,t,ts,vehicles) if t[0] is tr[0] else None
                if found:
                    yield tid,found[0],found[1:]
            else:
                found=brake_proposal(t,ts)
                if found:
                    yield tid,found,t


def collect(c,mode,t,aux,ts,require_lamp):
    # Keep a single repeatable clock for both appearance and physical evidence.
    take=t
    trace={}
    if mode=="brake":
        first,last=t[0]["frame"],t[-1]["frame"]
        seq=sample(t,6)
        if require_lamp:
            scores=[flow.brake_lamp_score(c,d["frame"],d["box"]) for d in seq]
            if scores[0]>=.012:
                prior=[d for d in aux if d["frame"]<first and ts[first]-ts[d["frame"]]<=.45]
                if prior:
                    seq.insert(0,prior[0])
                    scores.insert(0,flow.brake_lamp_score(c,prior[0]["frame"],prior[0]["box"]))
            idx=onset(scores)
            if idx is None:
                return None,"无持续双侧亮灯变化",{}
            trace["lamp_frame"]=seq[idx]["frame"]
            trace["lamp_fraction"]=[round(x,4) for x in scores]
            trace["lamp_samples"]=[d["frame"] for d in seq]
        take=[d for d in aux if first-6<=d["frame"]<=last+6 and
              ts[first]-.75<=ts[d["frame"]]<=ts[last]+.75]
    if c.get("sensor_source"):
        lidar.measure_frames(c,[d["frame"] for d in sample(take,11)],need_pose=True)
    if mode=="cut":
        evidence,reason=cut_evidence(c,t,aux)
    elif mode=="dart":
        evidence,reason=dart_evidence(c,t,*aux,ts)
    else:
        evidence=deceleration(take)
        reason=None if evidence else "亮灯但急减速未证实" if require_lamp else "无法证实前车急减速"
    return evidence,reason,trace


def find_events(c,branch,mode,observed,is_target,require_lamp,stats,mining):
    ts=times(c)
    if not ts:
        stats.add("motion_no_clock")
        return []
    if len(branch["targets"])!=1 or branch.get("relation") or branch.get("rule"):
        stats.add("motion_unsupported_combination")
        return []
    messages={"cut":"核对同一目标由相邻车道进入且保持在本车道",
              "dart":"核对遮挡关系解除和行人快速进入行车路径",
              "brake":"核对世界坐标减速度及灯光变化" if require_lamp else "核对前车世界坐标减速度"}
    events=[]
    for tid,t,aux in proposals(c,mode,branch["targets"],is_target,observed,ts):
        evidence,reason,trace=collect(c,mode,t,aux,ts,require_lamp)
        frames=[d["frame"] for d in t]
        if mode=="dart":
            frames=[frames[0]-2,frames[0]-1]+frames
        summary=dict(action=mode,track=tid,first=frames[0],last=frames[-1],**trace)
        if evidence is None:
            stats.add("motion_unverified_"+mode)
            c.setdefault("_motion_unverified",[]).append(dict(summary,reason=reason))
            continue
        # Earlier occluded frames provide context, never invented pedestrian boxes.
        e=mining._event(c,"custom",[d["frame"] for d in t],[tid],messages[mode],3,3)
        if mode=="dart":
            e["start"]=min(e["start"],frames[0])
            e["frame_hashes"]=[f.get("source_sha256") for f in c["frames"][e["start"]:e["end"]+1]]
            e["motion_context"]=frames[:2]
        if trace.get("lamp_samples") and trace["lamp_samples"][0]<frames[0]:
            e["motion_context"]=[trace["lamp_samples"][0]]
            e["start"]=min(e["start"],e["motion_context"][0])
            e["frame_hashes"]=[f.get("source_sha256") for f in c["frames"][e["start"]:e["end"]+1]]
        if trace.get("lamp_frame") is not None:
            e["keyframe"]=trace["lamp_frame"]
            e["key_sha"]=c["frames"][e["keyframe"]]["source_sha256"]
        e.update(semantic=True,routes=["temporal_motion",evidence["method"]],
                 motion=dict(summary,**evidence),motion_status="physical_candidate")
        events.append(e)
    return events
