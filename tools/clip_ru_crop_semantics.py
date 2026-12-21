"""Targeted independent image-crop classification for road, junction and small signs."""
import collections,math
import cv2
import numpy as np
from PIL import Image
import clip_evidence as E
from clip_ru_visual_supplement import original

POLICY="ru-crop-visual-verification-v1"
PROMPTS={
 "road_shape":{
  "直路":"dashcam view of a straight roadway, lane lines and road edges extending straight toward the horizon",
  "弯道":"dashcam view of a winding or curved roadway, lane borders visibly bending to one side",
  "uncertain":"road geometry obscured by nearby traffic, darkness or missing lane and road edges"},
 "junction":{
  "路口":"actual urban road intersection with a joining or crossing side street and intersecting roadways",
  "无路口":"continuous road with parallel roadside boundaries and no visible side street or intersecting roadway",
  "人行横道":"pedestrian crossing painted across a continuous roadway without a joining side street",
  "uncertain":"road obscured or ambiguous, insufficient visible roadway structure"},
 "sign":{
  "限速":"a circular roadside speed limit traffic sign with red border and a number on white face",
  "禁令标志":"a regulatory prohibitory road traffic sign with red circular border and pictogram",
  "警告标志":"a triangular roadside traffic warning sign with red border and warning symbol",
  "指示标志":"a blue directional mandatory traffic sign showing white lane arrows or driving direction",
  "指路标志":"a rectangular road direction or destination guide sign with arrows and road names on a pole or gantry",
  "人行横道类":"a pedestrian crossing traffic sign with pictogram of a pedestrian on a zebra crossing",
  "红绿灯":"a traffic signal light head containing red amber or green circular lamps in dark housing",
  "交通标志背面":"the plain metal back of a mounted roadside traffic sign on a support pole",
  "vehicle":"a vehicle body, car rear, license plate, vehicle sticker or tail light",
  "advertisement":"an advertising billboard, shop logo, commercial banner or building lettering",
  "background":"outdoor road background, tree, building, street lamp, guardrail or pole with no traffic sign",
  "roadmark":"painted road markings or road surface with no mounted traffic sign"}
}


class Classifier:
    def __init__(self, verifier=None):
        self.verifier=verifier or E.ContextVerifier();self.tasks={};torch=self.verifier.torch
        for task,classes in PROMPTS.items():
            descriptions=["A photograph of "+description+"." for description in classes.values()]
            models=[]
            for name,model,proc,_ in self.verifier.models:
                encoded=proc(text=descriptions,padding="max_length",truncation=True,return_tensors="pt")
                with torch.inference_mode():
                    vectors=model.get_text_features(**{k:v.to(self.verifier.device) for k,v in encoded.items()})
                    vectors=torch.nn.functional.normalize(vectors.float(),dim=-1)
                models.append((name,model,proc,vectors))
            self.tasks[task]=models
    def score(self,task,images):
        if not images:return []
        old=self.verifier.models;self.verifier.models=self.tasks[task]
        try:outputs=self.verifier._score_images(images)
        finally:self.verifier.models=old
        labels=list(PROMPTS[task]);result=[]
        for i in range(len(images)):
            votes=[]
            for name,scores in outputs:
                rank=np.argsort(scores[i])[::-1];votes.append(dict(model=name,label=labels[rank[0]],margin=round(float(scores[i][rank[0]]-scores[i][rank[1]]),4)))
            result.append(votes)
        return result


def road_and_junction(classifier,frames,images,confirmed,visual,context):
    result={};observations=visual.get("observations",context.get("geometry",{}).get("observations",[]));n=len(observations)
    if n<5:return result
    visible=sum(o.get("road_pixels",0)>=4500 for o in observations)
    if visible<max(4,math.ceil(n*.65)):return result
    ego=context.get("lidar_events",{}).get("ego_geometry",{})
    curves=sum(bool(o.get("lane_pair")) and abs(o["lane_pair"]["left"])>=20 and abs(o["lane_pair"]["right"])>=20 and o["lane_pair"]["left"]*o["lane_pair"]["right"]>0 for o in observations)
    straight=sum(bool(o.get("straight")) for o in observations);cross=sum(o.get("crosswalk",0)>=100 for o in observations)
    signal=sum(o.get("signal",0)>=35 for o in observations);arms=sum(o.get("junction_arms",0)>=.60 for o in observations)
    rail=sum(o.get("guardrail_fraction",0)>=.005 or o.get("barrier_fraction",0)>=.005 for o in observations)
    boundary=sum(o.get("boundary_left",0)>=.20 and o.get("boundary_right",0)>=.20 for o in observations)
    for dim in ("road_shape","junction"):
        if confirmed.get(dim) or visual.get("geometry",{}).get(dim):continue
        samples=[]
        for i in frames:
            im=images[i];h,w=im.shape[:2]
            if dim=="road_shape":im=im[int(h*.27):int(h*.83)]
            samples.append(Image.fromarray(im[:,:,::-1]))
        scores=classifier.score(dim,samples)
        strong=collections.Counter(x[0]["label"] for x in scores if len(x)==2 and x[0]["label"]==x[1]["label"] and min(a["margin"] for a in x)>=.008)
        counts=collections.Counter(v["label"] for x in scores for v in x if v["margin"]>=.008)
        label=None;method=None
        if dim=="road_shape":
            if curves==0 and strong["直路"]>=3 and (straight>=2 or ego.get("distance_m",0)>=12 and ego.get("heading_range_deg",99)<=3.5 and ego.get("max_lateral_residual_m",99)<=.4):
                label="直路";method="道路区域双视觉模型与实际车道汇聚或低曲率轨迹"
            elif curves==0 and counts["直路"]>=7 and ego.get("distance_m",0)>=15 and ego.get("heading_range_deg",99)<=2.5 and ego.get("max_lateral_residual_m",99)<=.25:
                label="直路";method="道路区域持续直路证据与连续低曲率自车轨迹"
            elif strong["弯道"]>=3 and curves>=2 and cross<=1:
                label="弯道";method="道路区域连续双模型弯道与双侧车道曲率"
        else:
            if strong["路口"]>=3 and (cross>=2 and (signal>=2 or "红绿灯" in confirmed.get("traffic_sign",[])) or arms>=3 and signal>=2):
                label="路口";method="双视觉模型连续可见相交道路及实际交通信号或横道"
            elif strong["无路口"]>=3 and signal<=1 and cross==0 and (boundary>=max(3,n//3) or rail>=max(3,n//3)):
                label="无路口";method="连续双视觉模型及实际道路边界无相交道路"
        if label:result[dim]=dict(label=label,method=method,frames=frames,votes=scores,ego_geometry=ego,straight_frames=straight,curved_pairs=curves,crosswalk_frames=cross,signal_frames=signal,boundary_frames=boundary,rail_frames=rail)
    return result


def vehicle_contains(frame,box):
    x,y,X,Y=box
    for d in frame.get("objects",[]):
        if d["label"] not in ("car","truck","bus") or d["score"]<.55:continue
        a,b,c,e=d["box"]
        if a-.003<=x<X<=c+.003 and b-.003<=y<Y<=e+.003 and (X-x)*(Y-y)<.15*(c-a)*(e-b):return True
    return False


def sign_components(frame,mask,ids):
    h,w=mask.shape;results=[]
    for name in ("traffic sign (front)","traffic sign (back)","traffic light"):
        if name not in ids:continue
        n,_,stats,_=cv2.connectedComponentsWithStats((mask==ids[name]).astype('uint8'))
        for x,y,W,H,area in stats[1:]:
            if area<8 or W<3 or H<3 or W>w*.35 or H>h*.40 or area>h*w*.025 or area/(W*H)<.25:continue
            box=[float(x/w),float(y/h),float((x+W)/w),float((y+H)/h)]
            if box[1]>.78 or vehicle_contains(frame,box):continue
            results.append(dict(label="semantic_sign",box=box,score=float(area),semantic_class=name,pixels=int(area)))
    return sorted(results,key=lambda x:x["pixels"],reverse=True)[:5]


def sign_crops(classifier,segmenter,detection,positions,images):
    frames=detection["frames"];ids={name.lower():int(key) for key,name in segmenter.names.items()};components={}
    for start in range(0,len(positions),6):
        group=positions[start:start+6];masks=segmenter.semantic_masks([images[i] for i in group])
        for i,mask in zip(group,masks):components[i]=sign_components(frames[i],mask,ids)
    tracks=E.tracks(frames,lambda f:components.get(f["index"],[]));tracks=sorted([t for t in tracks if len(t)>=2],key=lambda t:(len(t),max(d["pixels"] for d in t)),reverse=True)[:16]
    crops=[];records=[]
    for ti,track in enumerate(tracks):
        sample=[track[0],track[-1]] if len(track)==2 else [track[0],track[len(track)//2],track[-1]]
        for d in sample:
            im=images[d["frame"]];h,w=im.shape[:2];x,y,X,Y=d["box"];dx=(X-x)*.25;dy=(Y-y)*.25
            crop=im[max(0,int((y-dy)*h)):min(h,int((Y+dy)*h)),max(0,int((x-dx)*w)):min(w,int((X+dx)*w))]
            if min(crop.shape[:2])<12:continue
            crops.append(Image.fromarray(crop[:,:,::-1]));records.append((ti,d))
    scores=classifier.score("sign",crops);checks=collections.defaultdict(list)
    for (ti,d),v in zip(records,scores):checks[ti].append(dict(frame=d["frame"],box=d["box"],semantic_class=d["semantic_class"],pixels=d["pixels"],votes=v))
    positives=set(PROMPTS["sign"])-{"vehicle","advertisement","background","roadmark"};result={};candidates=[]
    for ti,rows in checks.items():
        matches=[r for r in rows if len(r["votes"])==2 and r["votes"][0]["label"]==r["votes"][1]["label"] and r["votes"][0]["label"] in positives and min(v["margin"] for v in r["votes"])>=.008]
        counts=collections.Counter(r["votes"][0]["label"] for r in matches)
        if not counts:continue
        label,count=counts.most_common(1)[0]
        if count<2:continue
        # Lamp classification must agree with actual signal-head semantic evidence.
        if label=="红绿灯" and sum(r["semantic_class"]=="traffic light" for r in matches)<2:continue
        if label!="红绿灯" and sum(r["semantic_class"]!="traffic light" for r in matches)<2:continue
        track=tracks[ti]
        # Confidence represents segmentation/crop verification, not a calibrated detector probability.
        proof=dict(frames=[d["frame"] for d in track],boxes=[d["box"] for d in track],scores=[None for d in track],max_conf=0.0,source="vision_semantic_crop",crop_verification=rows,method="逐帧语义标志区域和双视觉模型原图裁剪分类")
        result.setdefault(label,[]).append(proof)
    return result,dict(components=sum(len(v) for v in components.values()),tested=len(crops),tracks=len(tracks))

