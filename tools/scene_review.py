"""Multi-frame candidate review. VLM votes can never become human annotations."""
import math
from PIL import Image, ImageDraw

VERSION = "scene-review-1.0-rc1"


def keyframes(event):
    a,b=event["trigger"]
    ids=sorted(set([event["start"],a,event["keyframe"],b,event["end"]]))
    if len(ids)<3:
        ids=sorted(set(ids+[(a+b)//2,max(event["start"],a-1),min(event["end"],b+1)]))
    return [i for i in ids if event["start"]<=i<=event["end"]]


def marked_frame(frame,marks):
    if __package__:
        from .clip_evidence import read_matching_frame
    else:
        from clip_evidence import read_matching_frame
    if not frame.get("source_sha256"):
        raise ValueError("missing source digest")
    im=Image.fromarray(read_matching_frame(frame)[:,:,::-1]).convert("RGB")
    im.thumbnail((560,336))
    draw=ImageDraw.Draw(im,"RGBA")
    for mark in marks:
        l,t,r,b=mark["box"]
        if not (0<=l<r<=1 and 0<=t<b<=1):
            raise ValueError("invalid normalized box")
        xy=(l*im.width,t*im.height,r*im.width,b*im.height)
        draw.rectangle(xy,outline=(255,192,0,220),width=2)
        draw.text(xy[:2],str(mark["track"]),fill="white",stroke_width=1,stroke_fill="black")
    return im


class MultiFrameJudge:
    """Use the engine registry for both isolated and shared inference."""
    def __init__(self,model_path=None):
        if __package__:
            from . import perception_engine as engine
        else:
            import perception_engine as engine
        self.identity,self.vote=engine.scene_judge(model_path)


def review_event(index,event,judge,description):
    rec=index.get(event["uid"])
    if rec["revision"]!=event["evidence_revision"] or rec["source_hash"]!=event["source_hash"]:
        raise ValueError("stale event")
    ids=keyframes(event)
    if len(ids)<3 or len({rec["frames"][i].get("source_sha256") for i in ids})<3:
        raise ValueError("insufficient distinct evidence")
    views=[marked_frame(rec["frames"][i],event["marks"].get(i,event["marks"].get(str(i),[]))) for i in ids]
    votes=judge.vote(views,description)
    if len(votes)!=3 or not all(0<=v<=1 for v in votes) or not math.isclose(sum(votes),1,abs_tol=1e-5):
        raise ValueError("invalid visual votes")
    choice=votes.index(max(votes)) if max(votes)>=.65 else 2
    return dict(event,review_version=VERSION,model=judge.identity,description=description,
                vote=("support","reject","unclear")[choice],votes=votes,review_frames=ids,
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


