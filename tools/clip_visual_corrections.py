"""Pixel-supported corrections for known detector ambiguity at image borders and overhead panels."""
import cv2
import numpy as np

POLICY="clip-visual-target-correction-v2"


def border_person(frame,det):
    if det["label"]!="person" or det["score"]>=.75:return False
    from perception_pipeline import border_person as is_border_person
    return is_border_person(det["box"],det["score"],frame.get("width",0),frame.get("height",0))


def inspect(frame,image):
    h,w=image.shape[:2]
    for det in frame.get("objects",[]):
        if border_person(frame,det):
            det["visual_rejection"]="wide_low_confidence_near_camera_border"
        if det["label"]!="traffic light" or det.get("lamp") or det["score"]<.25:continue
        det.pop("blue_lane_panel",None)
        x1,y1,x2,y2=det["box"]
        bw,bh=(x2-x1)*w,(y2-y1)*h
        if y2>.44 or bw<10 or bh<12 or not .70<=bw/bh<=1.65:continue
        crop=image[int(y1*h):int(y2*h),int(x1*w):int(x2*w)]
        if not crop.size:continue
        hue,sat,value=cv2.split(cv2.cvtColor(crop,cv2.COLOR_BGR2HSV))
        blue=(hue>=95)&(hue<=135)&(sat>=55)&(value>=25)
        markings=(sat<=80)&(value>=65)&(value>=np.percentile(value,75))
        saturated_blue=(hue>=100)&(hue<=135)&(sat>=95)&(value>=45)
        if (blue.mean()>=.75 and markings.mean()>=.045 and saturated_blue.mean()>=.30 and
            np.median(sat[blue])>=105 and np.percentile(value,90)-np.percentile(value,25)>=25):
            det["blue_lane_panel"]=dict(blue_fraction=round(float(blue.mean()),3),marking_fraction=round(float(markings.mean()),3),
                                        saturated_blue_fraction=round(float(saturated_blue.mean()),3))


def correct(detection,summary=None,context=None,cache=None):
    import clip_evidence as evidence
    previous=detection.get("visual_correction_policy")
    if previous==POLICY:return False
    frames=detection["frames"]
    rejected={}
    for frame in frames:
        candidates=[d for d in frame.get("objects",[]) if (d.get("blue_lane_panel") if previous else
                    border_person(frame,d) or d["label"]=="traffic light" and not d.get("lamp") and d["box"][3]<=.44)]
        if not candidates:continue
        cached=(cache or {}).get(frame["path"])
        image=cached[0] if cached is not None else evidence.read_matching_frame(frame)
        inspect(frame,image)
        boxes=[d["box"] for d in candidates if d.get("visual_rejection")]
        if boxes:rejected[frame["index"]]=boxes
    detection["visual_correction_policy"]=POLICY
    if summary is None:return True
    confirmed=summary["confirmed"]
    def prune(track):
        keep=[i for i,(idx,box) in enumerate(zip(track["frames"],track["boxes"])) if not any(
            evidence.overlap(box,b)>=.6 for b in rejected.get(idx,[]))]
        if not keep:return None
        updated=dict(track)
        for key in ("frames","boxes","scores"):
            if key in track:updated[key]=[track[key][i] for i in keep]
        if updated.get("scores"):updated["max_conf"]=max(updated["scores"])
        if len(keep)<2 and updated.get("max_conf",0)<.82:return None
        return updated
    if rejected:
        objects=summary.get("proof",{}).get("objects",{})
        if "行人" in objects:
            remaining=[t for tr in objects["行人"] if (t:=prune(tr)) is not None]
            if remaining:objects["行人"]=remaining
            else:
                objects.pop("行人",None)
                confirmed["objects"]=[x for x in confirmed.get("objects",[]) if x!="行人"]
    labels,proof=evidence.sign_evidence(frames)
    confirmed["traffic_sign"]=labels
    summary["proof"]["traffic_sign"]=proof
    summary["sign_policy"]=evidence.SIGN_POLICY
    if context and rejected:
        proof=context.get("proof",{}).get("objects",{}).get("tracks",{})
        if "行人" in proof:
            proof["行人"]=[t for tr in proof["行人"] if (t:=prune(tr)) is not None]
            if not proof["行人"]:
                context.get("verified",{})["objects"]=[x for x in context.get("verified",{}).get("objects",[]) if x!="行人"]
    return True
