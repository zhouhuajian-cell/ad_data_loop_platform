"""RU visual recovery: denser road geometry and original-resolution sign crops."""
import hashlib,math,collections
import cv2
import numpy as np
import clip_evidence as E

POLICY="ru-dense-visual-recovery-v2"


def original(frame):
    path=frame["path"]
    if "/.ad-ref-v1/" in str(path):
        verified=E.read_matching_frame(frame)
        import frame_reader
        image=frame_reader.bgr(path)
        if image is None or E.frame_version(path)!=frame["source_version"]:
            raise ValueError("virtual frame revision changed")
        if not np.array_equal(E.Detector.prepare(image),verified):
            raise ValueError("virtual frame digest changed")
        return image
    version=E.frame_version(path)
    if version!=frame["source_version"]:raise ValueError("frame revision changed")
    with open(path,"rb") as f:raw=f.read()
    if hashlib.sha256(raw).hexdigest()!=frame["source_sha256"] or E.frame_version(path)!=version:raise ValueError("frame digest changed")
    image=cv2.imdecode(np.frombuffer(raw,dtype=np.uint8),cv2.IMREAD_COLOR)
    if image is None:raise ValueError("cannot decode original frame")
    return image


def rankings(context,dim,labels):
    result=[]
    for run in context.get("runs",[]):
        rows=run.get("scores",{}).get(dim,[])
        if rows:result.append(sum(next((v["label"] for v in row.get("top",[]) if v["label"]!="unknown"),None) in labels for row in rows)/len(rows))
    return result


def geometry_labels(context,confirmed,observations):
    n=len(observations);count=lambda p:sum(bool(p(o)) for o in observations)
    output={};ego=context.get("lidar_events",{}).get("ego_geometry",{});visible=count(lambda o:o.get("road_pixels",0)>=4500)
    if visible<max(5,math.ceil(n*.7)):return output
    pairs=[o["lane_pair"] for o in observations if o.get("lane_pair")]
    straight_pairs=sum(abs(p["left"])<20 and abs(p["right"])<20 for p in pairs)
    curved=[p for p in pairs if abs(p["left"])>=20 and abs(p["right"])>=20 and p["left"]*p["right"]>0]
    straight=count(lambda o:o.get("straight"));crosswalk=count(lambda o:o.get("crosswalk",0)>=100);signal=count(lambda o:o.get("signal",0)>=50)
    arms=count(lambda o:o.get("junction_arms",0)>=.65)
    ranks=rankings(context,"road_shape",{"直路"});curve_ranks=rankings(context,"road_shape",{"弯道","直弯组合"})
    def add(dim,label,method,extra):output[dim]=dict(label=label,method=method,frames=[o["frame"] for o in observations],**extra)
    if not confirmed.get("road_shape"):
        if not curved and (straight_pairs>=3 and straight>=3 or straight>=max(4,math.ceil(n*.45)) and len(ranks)==2 and min(ranks)>=.625):
            add("road_shape","直路","多帧实际直车道汇聚与双侧边界或双视觉模型",dict(straight_frames=straight,straight_pairs=straight_pairs,visual_votes=ranks))
        elif not curved and ego.get("distance_m",0)>=15 and ego.get("heading_range_deg",99)<=2.8 and ego.get("max_lateral_residual_m",99)<=.35 and (straight>=2 or max(ranks,default=0)>=.625) and crosswalk<max(3,n//3):
            add("road_shape","直路","实际连续低曲率自车轨迹与车道画面",dict(straight_frames=straight,straight_pairs=straight_pairs,ego_geometry=ego,visual_votes=ranks))
        elif len(curved)>=3 and max(sum(p["left"]>0 for p in curved),sum(p["left"]<0 for p in curved))>=len(curved)*.8 and crosswalk<=1:
            add("road_shape","直弯组合" if straight_pairs>=2 else "弯道","多帧两侧车道边界同向曲率",dict(curved_pairs=curved,straight_pairs=straight_pairs,visual_votes=curve_ranks))
        elif len(curved)>=2 and ego.get("distance_m",0)>=18 and ego.get("heading_range_deg",0)>=8 and abs(ego.get("heading_change_deg",0))>=7 and crosswalk<=1 and arms<max(3,n//3):
            add("road_shape","直弯组合" if straight_pairs>=2 else "弯道","实际自车转向和双侧车道曲率一致",dict(curved_pairs=curved,ego_geometry=ego,visual_votes=curve_ranks))
    if not confirmed.get("junction"):
        positives=rankings(context,"junction",{"路口","十字路口","T型路口","环岛"});negatives=rankings(context,"junction",{"无路口"});signal_track="红绿灯" in confirmed.get("traffic_sign",[])
        rail=count(lambda o:o.get("guardrail_fraction",0)>=.005 or o.get("barrier_fraction",0)>=.005)
        boundaries=count(lambda o:o.get("boundary_left",0)>=.20 and o.get("boundary_right",0)>=.20)
        if (signal_track or signal>=3) and crosswalk>=3 and (arms>=2 or max(positives,default=0)>=.65):
            add("junction","路口","相机多帧交通信号、交叉道路与实际横道",dict(signal_frames=signal,crosswalk_frames=crosswalk,arms_frames=arms,visual_votes=positives))
        elif signal_track and signal>=4 and arms>=max(3,n//3) and len(positives)==2 and min(positives)>=.625:
            add("junction","路口","持续交通信号与双模型支持的分支道路",dict(signal_frames=signal,crosswalk_frames=crosswalk,arms_frames=arms,visual_votes=positives))
        elif not signal_track and signal<=1 and crosswalk==0 and (
            "高速公路" in confirmed.get("scene",[]) and rail>=max(4,math.ceil(n*.40)) or
            boundaries>=max(5,math.ceil(n*.50)) and max(negatives,default=0)>=.75 and count(lambda o:o.get("junction_arms",0)>=.8)<=1):
            add("junction","无路口","连续实际护栏或道路双侧边界，未见相交道路及交通信号",dict(signal_frames=signal,crosswalk_frames=crosswalk,boundary_frames=boundaries,rail_frames=rail,visual_votes=negatives))
    return output


def sign_tiles(model,frames,positions,images):
    from ultralytics.utils import DEFAULT_CFG_DICT
    work=[]
    for i in positions:
        im=images[i];h,w=im.shape[:2]
        for x,X in ((0,int(w*.62)),(int(w*.38),w)):
            Y=int(h*.84);work.append((i,x,0,X,Y,im[:Y,x:X]))
    tiles=collections.defaultdict(list)
    precision={"quantize":16} if "quantize" in DEFAULT_CFG_DICT else {"half":True}
    for start in range(0,len(work),8):
        group=work[start:start+8];results=model.predict([x[-1] for x in group],conf=.34,imgsz=960,device=0,batch=len(group),verbose=False,**precision)
        for (i,x,y,X,Y,crop),r in zip(group,results):
            h,w=images[i].shape[:2]
            for a,b,c,d,score,cls in r.boxes.data.cpu().tolist():
                if min(c-a,d-b)<10:continue
                label=r.names[int(cls)]
                if label not in E.RAW_SIGN_LABEL and label!="signal":continue
                box=[(x+a)/w,(y+b)/h,(x+c)/w,(y+d)/h];box=[max(0,min(1,float(v))) for v in box]
                item=dict(label=label,score=round(score,3),box=box,tiled=True)
                if label=="signal":item["lamp"]=E.Detector.signal_color(images[i],box)
                if not any(E.overlap(box,q["box"])>=.55 and q["score"]>=score for q in tiles[i]):
                    tiles[i]=[q for q in tiles[i] if E.overlap(box,q["box"])<.55];tiles[i].append(item)
    return tiles


def sign_recovery(detection,tiles,masks,ids):
    frames=[]
    tiles={i:[d for d in hits if E.sign_decision(d)=="front"] for i,hits in tiles.items()}
    for f in detection["frames"]:
        additions=tiles.get(f["index"],[])
        signs=[d for d in f["signs"] if E.sign_decision(d)=="front"]
        for d in additions:
            if any(E.overlap(d["box"],v["box"])>=.5 and v["score"]>=d["score"] for v in signs):continue
            signs=[v for v in signs if E.overlap(d["box"],v["box"])<.5];signs.append(d)
        frames.append(dict(f,signs=signs))
    _,tracks=E.sign_evidence(frames);out={}
    for label,values in tracks.items():
        for track in values:
            hits=[];support=[]
            for i,box,score in zip(track["frames"],track["boxes"],track["scores"]):
                if any(E.overlap(box,d["box"])>=.45 for d in tiles.get(i,[])):hits.append(i)
                if i in masks:
                    m=masks[i];h,w=m.shape;x,y,X,Y=[int(v*(w if j%2==0 else h)) for j,v in enumerate(box)]
                    region=m[max(0,y):min(h,Y),max(0,x):min(w,X)]
                    name="traffic light" if label=="红绿灯" else "traffic sign (front)"
                    if name in ids and region.size and int((region==ids[name]).sum())>=max(5,region.size*.10):support.append(i)
            if len(hits)<2:continue
            mean=sum(track["scores"])/len(track["scores"])
            if len(hits)>=3 and track["max_conf"]>=.68 and mean>=.53 or len(hits)>=2 and support and track["max_conf"]>=.75 and mean>=.6:
                out.setdefault(label,[]).append(dict(track,source="vision_tiled",tiled_frames=hits,semantic_support=support))
    return out


def analyze(segmenter,model,detection,summary,context,confirmed,sign_predict=None):
    frames=detection["frames"];n=len(frames);ids={name.lower():int(key) for key,name in segmenter.names.items()}
    old={o["frame"]:o for o in context.get("geometry",{}).get("observations",[])}
    # Additional independent observations between the original five samples.
    geometry_positions=sorted(set(round(i*(n-1)/10) for i in range(11))-set(old)) if not confirmed.get("road_shape") or not confirmed.get("junction") else []
    sign_positions=[]
    if not confirmed.get("traffic_sign"):
        for center in (1,round((n-1)/3),round(2*(n-1)/3),n-2):sign_positions.extend(range(max(0,center-1),min(n,center+2)))
        sign_positions=sorted(set(sign_positions))
    segmentation=sorted(set(geometry_positions+sign_positions))
    # Reuse the decoded original for both tiled signs and geometry if they share a frame.
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as pool:
        images=dict(zip(segmentation,pool.map(original,[frames[i] for i in segmentation])))
    masks={}
    for start in range(0,len(segmentation),9):
        group=segmentation[start:start+9];batch=segmenter.semantic_masks([images[i] for i in group]);masks.update(zip(group,batch))
    for i in geometry_positions:
        old[i]=dict(frame=i,**E.road_observation(cv2.resize(images[i],(640,360),interpolation=cv2.INTER_AREA),masks[i],ids))
    observations=[old[i] for i in sorted(old)]
    geometry=geometry_labels(context,confirmed,observations)
    tiles={}
    if sign_positions:
        tiles=(sign_predict or sign_tiles)(model,frames,sign_positions,images)
    signs=sign_recovery(detection,tiles,masks,ids) if sign_positions else {}
    review=E.sign_review_candidates([dict(index=i, signs=hits) for i,hits in tiles.items()])
    sign_presence=[]
    for i in sign_positions:
        m=masks[i];pixels=sum(int((m==ids[name]).sum()) for name in ("traffic sign (front)","traffic sign (back)","traffic light") if name in ids)
        sign_presence.append(dict(frame=i,semantic_pixels=pixels,tile_candidates=len(tiles.get(i,[]))))
    # A negative needs both a full original detection pass and dense independent sign pixels.
    native_plausible=sum(v.get("score",0)>=.4 for f in frames for v in E.sign_detections(f))
    sign_negative=bool(sign_positions and not signs and not review and not E.sign_review_candidates(frames)
        and len(sign_presence)>=10 and native_plausible==0 and
        all(x["semantic_pixels"]<6 and x["tile_candidates"]==0 for x in sign_presence) and
        sum(o.get("road_pixels",0)>=4500 for o in observations)>=4)
    return dict(policy=POLICY,geometry=geometry,observations=observations,sign_tracks=signs,sign_review=review,sign_frames=sign_positions,visual_geometry_frames=geometry_positions,
                sign_presence=sign_presence,sign_negative=sign_negative,native_plausible_sign=native_plausible)

