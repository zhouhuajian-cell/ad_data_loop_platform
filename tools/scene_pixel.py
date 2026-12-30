"""Isolated pixel-level road evidence and overlapping pedestrian tiles."""
import numpy as np
import cv2
if __package__:
    from . import clip_evidence as ce
else:
    import clip_evidence as ce


def surface(mask, box):
    h,w=mask.shape
    x=int((box[0]+box[2])*w/2)
    y=int(box[3]*h)
    radius=max(2,min(12,int((box[2]-box[0])*w*.3)))
    patch=mask[y+1:y+9,max(0,x-radius):x+radius+1]
    if len(patch)<5:
        return None
    return dict(road=float(np.mean(patch==1)),sidewalk=float(np.mean(patch==2)))


def pedestrian_tiles(image,model):
    h,w=image.shape[:2]
    regions=[(round(w*x),int(.18*h),round(w*(x+.4)),int(.81*h)) for x in (0,.3,.6)]
    images=[cv2.resize(image[y:b,x:r],(960,576)) for x,y,r,b in regions]
    found=[]
    for (x,y,r,b),dets in zip(regions,model.objects(images)):
        for d in dets:
            if d["label"]!="person" or d["score"]<.45 or d.get("visual_rejection"):
                continue
            l,t,u,v=d["box"]
            if l<.005 or u>.995 or t<.005 or v>.995:
                continue
            box=[(x+l*(r-x))/w,(y+t*(b-y))/h,(x+u*(r-x))/w,(y+v*(b-y))/h]
            if box[3]-box[1]<.20:
                found.append(dict(label="person",raw_label="person",box=box,score=d["score"]))
    return found


def augment(clip,model):
    frames=clip["frames"]
    if len(frames)<3:
        return 0
    seen=[[] for _ in frames]
    for track in clip["tracks"]:
        for d in track:
            if d.get("raw_label",d["label"])=="person":
                seen[d["frame"]].append(d)
    mid=max(range(1,len(frames)-1),key=lambda i:(sum(len(s) for s in seen[i-1:i+2]),-abs(i-len(frames)//2)))
    count=0
    for i in range(mid-1,mid+2):
        image=ce.read_matching_frame(frames[i])
        for d in sorted(pedestrian_tiles(image,model),key=lambda x:-x["score"]):
            if any(ce.overlap(o["box"],d["box"])>.3 for o in seen[i]):
                continue
            seen[i].append(d)
            clip["tracks"].append([dict(d,frame=i)])
            count+=1
    return count


def road_support(clip,event,model):
    ids=event["observed_frames"]
    sample=sorted({ids[0],ids[len(ids)//2],ids[-1]})
    images=[ce.read_matching_frame(clip["frames"][i]) for i in sample]
    evidence=[]
    for i,mask in zip(sample,model.road_pixels(images)):
        votes=[surface(mask,m["box"]) for m in event["marks"].get(i,[])]
        evidence.append([v for v in votes if v])
    # Only reject persistently sidewalk-supported groups with no road contact.
    off=sum(bool(v) and all(x["sidewalk"]>.65 for x in v) for v in evidence)
    return not (off>=2 and not any(x["road"]>.4 for v in evidence for x in v)),evidence
