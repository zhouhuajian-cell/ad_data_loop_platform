"""Recover visible mounted sign panels using independent visual evidence."""
import collections
import math

import cv2
import numpy as np
from PIL import Image

import clip_evidence as E
import clip_ru_crop_semantics as crops
from clip_ru_visual_supplement import original

POLICY = "mounted-sign-panel-fusion-v1"
if __package__:
    from . import perception_pipeline as core
else:
    import perception_pipeline as core

WEIGHT = core.WORLD
PROMPTS = ["overhead road lane direction sign", "blue traffic direction sign", "green highway destination sign",
           "blue roadside service sign", "road sign", "traffic light", "blue fuel station service sign", "blue restaurant service sign"]
CROP_PROMPTS = {
    "指示标志":"blue rectangular traffic lane direction sign with white arrows indicating permitted vehicle direction, mounted on gantry or roadside",
    "指路标志":"green or blue highway destination guide sign with place name, route directions or region text",
    "服务设施标志":"blue traffic service sign with a white square containing a fuel pump, restaurant utensils, parking or hospital pictogram and optional distance",
    "限速":"round red bordered speed limit sign with numbers",
    "禁令标志":"red bordered circular regulatory road prohibition sign",
    "警告标志":"triangular road hazard warning sign",
    "红绿灯":"traffic signal head with red green or amber round lamps",
    "advertisement":"advertising billboard or shop sign, inscription on a building",
    "vehicle":"vehicle body, bus windows, truck or vehicle sticker",
    "background":"sky, building facade, metal gantry, trees or pole",
    "roadmark":"road pavement painted lane markings",
}
FAMILY = {"指示标志", "指路标志", "服务设施标志"}
crops.PROMPTS["road_panel"] = CROP_PROMPTS


def color_support(image, box):
    h, w = image.shape[:2]
    x,y,X,Y = [round(v*(w if j%2==0 else h)) for j,v in enumerate(box)]
    roi = image[max(0,y):min(h,Y),max(0,x):min(w,X)]
    if roi.size == 0 or min(roi.shape[:2]) < 10:
        return None
    hue,sat,val = cv2.split(cv2.cvtColor(roi,cv2.COLOR_BGR2HSV))
    blue = ((hue>=95)&(hue<=145)&(sat>=35)&(val<220)).mean()
    green = ((hue>=35)&(hue<=95)&(sat>=45)).mean()
    white = ((sat<80)&(val>=110)).mean()
    if max(blue,green)<.24 or white<.045:
        return None
    return dict(color="blue" if blue>=green else "green",blue=round(float(blue),3),green=round(float(green),3),white=round(float(white),3))


class Detector:
    def __init__(self):
        import torch
        from clip_static_obstacle_worker import load_static_model
        self.model,_=load_static_model(PROMPTS)
        self.device=0 if torch.cuda.is_available() else "cpu"

    def detect(self, frames):
        result={}
        for start in range(0,len(frames),6):
            group=frames[start:start+6]
            images={f["index"]:original(f) for f in group}
            jobs=[]
            for f in group:
                im=images[f["index"]];h,w=im.shape[:2]
                for x,X,Y in ((0,w,h),(0,int(w*.66),int(h*.8)),(int(w*.34),w,int(h*.8))):
                    jobs.append((f,x,X,Y,im[:Y,x:X]))
            for offset in range(0,len(jobs),6):
                chunk=jobs[offset:offset+6]
                predictions=self.model.predict([j[-1] for j in chunk],conf=.13,imgsz=960,device=self.device,verbose=False,agnostic_nms=True,batch=len(chunk))
                for (frame,x,X,Y,crop),prediction in zip(chunk,predictions):
                    index=frame["index"];im=images[index];h,w=im.shape[:2]
                    for a,b,c,d,score,cls in prediction.boxes.data.cpu().tolist():
                        name=prediction.names[int(cls)]
                        if name=="traffic light" or min(c-a,d-b)<10 or (x and a<3) or (X<w and c>crop.shape[1]-3) or (Y<h and d>Y-3):
                            continue
                        box=[max(0.,min(1.,v)) for v in ((x+a)/w,b/h,(x+c)/w,d/h)]
                        if box[1]<.025 or box[3]>.78 or (box[2]-box[0])*(box[3]-box[1])>.15 or crops.vehicle_contains(frame,box):
                            continue
                        support=color_support(im,box)
                        if not support:
                            continue
                        result.setdefault(index,[]).append(dict(label="panel",track_group=support["color"],mounted_panel=True,score=float(score),box=box,prompt=name,**support))
            for f in group:
                index=f["index"];kept=[]
                for item in sorted(result.get(index,[]),key=lambda d:d["score"],reverse=True):
                    if not any(E.overlap(item["box"],other["box"])>=.45 for other in kept):
                        kept.append(item)
                result[index]=kept[:20]
        return result


def recover(classifier, detector, detection):
    frames=E.distinct_frames(detection["frames"])
    proposals=detector.detect(frames)
    tracks=E.tracks(frames,lambda f:proposals.get(f["index"],[]))
    tracks=[t for t in tracks if len(t)>=2 and max(d["score"] for d in t)>=.25]
    samples=[];records=[];frame_by_index={f["index"]:f for f in frames}
    for ti,track in enumerate(tracks):
        positions=sorted(set(round(i*(len(track)-1)/4) for i in range(5)))
        for pos in positions:
            item=track[pos];im=original(frame_by_index[item["frame"]]);h,w=im.shape[:2]
            x,y,X,Y=[round(v*(w if j%2==0 else h)) for j,v in enumerate(item["box"])]
            roi=im[y:Y,x:X]
            if min(roi.shape[:2])<10:continue
            samples.append(Image.fromarray(roi[:,:,::-1]));records.append((ti,item))
    votes=collections.defaultdict(list)
    for (ti,item),score in zip(records,classifier.score("road_panel",samples)):
        votes[ti].append(dict(frame=item["frame"],box=item["box"],votes=score,**{k:item[k] for k in ("color","score","prompt")}))
    confirmed={}
    for ti,rows in votes.items():
        positive=[row for row in rows if len(row["votes"])==2 and all(v["label"] in FAMILY for v in row["votes"])]
        if len(positive)<2 or len(positive)<math.ceil(len(rows)*.6):continue
        track=tracks[ti];counts=collections.Counter(v["label"] for row in positive for v in row["votes"])
        color=collections.Counter(row["color"] for row in positive).most_common(1)[0][0]
        service=sum(all(v["label"]=="服务设施标志" and v["margin"]>=.018 for v in row["votes"]) for row in positive)
        direction=sum(v["label"]=="指示标志" for row in positive for v in row["votes"])
        strong_direction=sum(row["score"]>=.6 and row["prompt"] in PROMPTS[:2] and row["box"][3]<.35 for row in positive)
        if service>=2 and color=="blue":label="服务设施标志"
        elif color=="green" and counts["指路标志"]>=2:label="指路标志"
        elif color=="blue" and (strong_direction>=3 or direction>=2 and direction>=counts["指路标志"]*.55):label="指示标志"
        elif counts["指路标志"]>=2:label="指路标志"
        else:continue
        confirmed.setdefault(label,[]).append(dict(frames=[d["frame"] for d in track],boxes=[d["box"] for d in track],
            scores=[round(d["score"],3) for d in track],max_conf=round(max(d["score"] for d in track),3),
            source="vision_panel_fusion",policy=POLICY,crop_verification=rows,method="开放词汇逐帧检测、面板颜色和双视觉裁剪连续证据"))
    return confirmed


def novel_tracks(summary, recovered):
    """Retain measured boxes that are absent from the existing sign overlays."""
    existing=summary.get("proof",{}).get("traffic_sign",{})
    by_frame=collections.defaultdict(list)
    for label,tracks in existing.items():
        if not isinstance(tracks,list):continue
        for track in tracks:
            for i,box in zip(track.get("frames",[]),track.get("boxes",[])):
                by_frame[i].append(box)
    output={}
    for label,tracks in recovered.items():
        for track in tracks:
            indices=[j for j,(i,box) in enumerate(zip(track["frames"],track["boxes"]))
                     if not any(E.overlap(box,other)>=.4 for other in by_frame[i])]
            if not indices:continue
            new=dict(track,**{key:[track[key][j] for j in indices] for key in ("frames","boxes","scores")})
            output.setdefault(label,[]).append(new)
    return output
