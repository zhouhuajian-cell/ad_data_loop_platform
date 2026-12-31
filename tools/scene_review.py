"""Multi-frame candidate review. VLM votes can never become human annotations."""
import math
from PIL import Image, ImageDraw

VERSION = "scene-review-1.0-rc4"


def keyframes(event):
    a,b=event["trigger"]
    if not 0<=event["start"]<=a<=event["keyframe"]<=b<=event["end"]:
        raise ValueError("invalid trigger")
    ids=sorted(set(event.get("observed_frames",range(a,b+1))))
    if any(not a<=i<=b for i in ids):
        raise ValueError("observation outside trigger")
    if len(ids)<=5:
        return ids
    selected={ids[0],ids[-1],event["keyframe"]}
    if not selected.issubset(ids):
        raise ValueError("unobserved keyframe")
    while len(selected)<5:
        selected.add(max(ids,key=lambda i:min(abs(i-j) for j in selected)))
    return sorted(selected)


def marked_frame(frame,marks,key=False,show_ids=True):
    if __package__:
        from .clip_evidence import read_matching_frame
    else:
        from clip_evidence import read_matching_frame
    if not frame.get("source_sha256"):
        raise ValueError("missing source digest")
    im=Image.fromarray(read_matching_frame(frame)[:,:,::-1]).convert("RGB")
    if key and marks:
        l=min(m["box"][0] for m in marks)
        t=min(m["box"][1] for m in marks)
        r=max(m["box"][2] for m in marks)
        b=max(m["box"][3] for m in marks)
        if 0<=l<r<=1 and 0<=t<b<=1 and max(r-l,b-t)<.28:
            w,h=im.size
            x=max(0,min(w//2,int((l+r)*w/2-w/4)))
            y=max(0,min(h//2,int((t+b)*h/2-h/4)))
            im=im.crop((x,y,x+w//2,y+h//2))
            marks=[dict(m,box=[(v*(w if j%2==0 else h)-(x if j%2==0 else y))/
                               (im.width if j%2==0 else im.height)
                               for j,v in enumerate(m["box"])]) for m in marks]
    im.thumbnail((768,448) if key else (448,252))
    draw=ImageDraw.Draw(im,"RGBA")
    for mark in marks:
        l,t,r,b=mark["box"]
        if not (0<=l<r<=1 and 0<=t<b<=1):
            raise ValueError("invalid normalized box")
        xy=[l*im.width,t*im.height,r*im.width,b*im.height]
        if not show_ids and min(xy[2]-xy[0],xy[3]-xy[1])<26:
            xy=[max(0,xy[0]-3),max(0,xy[1]-3),min(im.width-1,xy[2]+3),min(im.height-1,xy[3]+3)]
        draw.rectangle(tuple(xy),outline=(255,192,0,150 if not show_ids else 190),width=1)
        if show_ids:
            draw.text((xy[0],max(0,xy[1]-13)),str(mark["track"]),fill="white",stroke_width=1,stroke_fill="black")
    return im


class MultiFrameJudge:
    """Use the engine registry for both isolated and shared inference."""
    def __init__(self,model_path=None):
        if __package__:
            from . import perception_engine as engine
        else:
            import perception_engine as engine
        self.identity,self.vote=engine.scene_judge(model_path)


def target_view(frame,marks,overhead=False):
    """Keep surrounding frames intact; enlarge only the key frame."""
    if __package__:
        from .clip_evidence import read_matching_frame
    else:
        from clip_evidence import read_matching_frame
    if not frame.get("source_sha256") or not marks:
        raise ValueError("missing crop evidence")
    boxes=[m["box"] for m in marks]
    if not all(0<=l<r<=1 and 0<=t<b<=1 for l,t,r,b in boxes):
        raise ValueError("invalid crop")
    if overhead:
        boxes=[max(boxes,key=lambda box:box[3]-box[1])]
    l,t,r,b=min(x[0] for x in boxes),min(x[1] for x in boxes),max(x[2] for x in boxes),max(x[3] for x in boxes)
    im=Image.fromarray(read_matching_frame(frame)[:,:,::-1])
    w,h=im.size
    height=(b-t)*h
    width=max((r-l)*w*1.45,height*(2.6 if overhead else 1.9),w*.23)
    height=max(height*(2.1 if overhead else 1.45),width*.58,h*.27)
    width=min(w,max(width,height*1.25))
    height=min(h,height)
    x=max(0,min(w-width,(l+r)*w/2-width/2))
    y=max(0,min(h-height,(t+b)*h/2-height*(.64 if overhead else .5)))
    roi=im.crop((int(x),int(y),math.ceil(x+width),math.ceil(y+height)))
    scale=min(768/roi.width,448/roi.height)
    return roi.resize((max(1,round(roi.width*scale)),max(1,round(roi.height*scale))),Image.BICUBIC)


def review_event(index,event,judge,description,*,zoom=None):
    rec=index.get(event["uid"])
    if rec["revision"]!=event["evidence_revision"] or rec["source_hash"]!=event["source_hash"]:
        raise ValueError("stale event")
    ids=keyframes(event)
    if event.get("motion_context"):
        # Include the occluder before first detection without creating a fake trigger.
        prior=event["motion_context"]
        focus=sorted({ids[0],ids[-1],event["keyframe"]})
        if len(focus)<3:
            focus=sorted(set(focus+[ids[len(ids)//2]]))
        ids=prior+focus
        if not 1<=len(prior)<=2 or ids!=sorted(set(ids)) or any(i<event["start"] or i>event["end"] for i in ids):
            raise ValueError("invalid motion context")
    if event.get("motion"):
        zoom=False  # preserve temporal order and equal framing
    if len(ids)<3 or len({rec["frames"][i].get("source_sha256") for i in ids})<3:
        raise ValueError("insufficient distinct evidence")
    if event.get("motion"):
        views=[marked_frame(rec["frames"][i],event["marks"].get(i,[]),False,show_ids=False) for i in ids]
    elif event.get("semantic"):
        views=[marked_frame(rec["frames"][i],event["marks"].get(i,event["marks"].get(str(i),[])),
                            i==event["keyframe"],show_ids=False) for i in ids]
    else:
        views=[marked_frame(rec["frames"][i],event["marks"].get(i,event["marks"].get(str(i),[])),
                            i==event["keyframe"]) for i in ids]
    zoomed=False
    i_key=event["keyframe"]
    key_marks=event["marks"].get(i_key,event["marks"].get(str(i_key),[])) if event.get("marks") else []
    fine_attr=any(word in description for word in ("打伞","撑伞","手持","手拿","刹车灯","双闪","转向灯","急刹","倒地","摔倒","散落物"))
    distant_small=bool(key_marks and max(m["box"][3]-m["box"][1] for m in key_marks)<.095)
    crowd_zoom=zoom is True and any(word in description for word in ("人群","很多人","聚集"))
    use_zoom=((fine_attr or distant_small) if zoom is None else bool(zoom and (fine_attr or crowd_zoom)))
    if use_zoom and event.get("semantic"):
        if key_marks and i_key in ids:
            closeup=target_view(rec["frames"][i_key],key_marks,any(w in description for w in ("伞","手持","手拿")))
            pos=ids.index(i_key)
            if zoom is None:
                # Preserve full-frame street context AND append closeup within the 5-image specialist budget.
                if len(views)>=5:
                    drop=1 if pos!=1 else 3
                    views.pop(drop)
                    if drop<pos:
                        pos-=1
                views.insert(pos+1,closeup)
            else:
                views[pos]=closeup
            zoomed=True
    opts={}
    if (event.get("code") in ("back_truck","semantic_probe") or event.get("semantic")) and event.get("review_question"):
        description=event["review_question"]
        opts["semantic"]=True
    first=judge.vote(views,description,**opts)
    swapped=judge.vote(views,description,swap=True,**opts)
    for raw in (first,swapped):
        if len(raw)!=3 or not all(0<=v<=1 for v in raw) or not math.isclose(sum(raw),1,abs_tol=1e-5):
            raise ValueError("invalid visual votes")
    second=[swapped[1],swapped[0],swapped[2]]
    agree=first.index(max(first))==second.index(max(second))
    means=[math.sqrt(a*b) for a,b in zip(first,second)]
    votes=[v/sum(means) for v in means] if sum(means)>0 else [0.,0.,1.]
    margin=math.log(max(votes[0],1e-12)/max(votes[1],1e-12))
    choice=votes.index(max(votes)) if agree and votes[0]!=votes[1] else 2
    return dict(event,review_version=VERSION,zoomed=zoomed,model=judge.identity,description=description,
                vote=("support","reject","unclear")[choice],votes=votes,review_frames=ids,
                votes_ab=first,votes_ba=swapped,order_agreement=agree,log_odds=margin,calibrated=False,
                reason=("visible_support","insufficient_visual_support","ambiguous")[choice],
                status="review",training_eligible=False)


def review_queue(events,limit):
    """Round-robin disagreements, uncertain evidence and clear candidates."""
    from collections import deque
    if limit<1:
        raise ValueError("invalid review budget")
    buckets=[deque() for _ in range(3)]
    for event in events:
        k={"reject":0,"unclear":1,"support":2}.get(event.get("vote"),1)
        buckets[k].append(event)
    result=[]
    while len(result)<limit and any(buckets):
        for b in buckets:
            if b and len(result)<limit:
                result.append(b.popleft())
    return result

def feedback_request(event):
    """Pre-fill the existing annotation form. The reviewer supplies the decision."""
    if __package__:
        from .perception_scenarios import TITLES
    else:
        from perception_scenarios import TITLES
    if event["code"] not in TITLES:
        raise ValueError("register a scenario before submitting temporal labels")
    if not 3<=len(event["frame_hashes"])<=512 or not all(event["frame_hashes"]):
        raise ValueError("invalid temporal annotation range")
    return dict(action="learn_event",ids=[event["uid"]],source_hash=event["source_hash"],
                evidence_revision=event["evidence_revision"],label=event["code"],
                start=event["start"],end=event["end"])


