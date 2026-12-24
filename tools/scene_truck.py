"""High-recall Clip retrieval for a truck in front, followed by visual review."""
VERSION = "truck-front-1.0-rc1"
QUESTION = ("Is a cargo truck or lorry ahead in the ego vehicle's path at any point? "
            "Include small cargo trucks, box trucks, tankers and tractor trailers even if distant. "
            "Ignore trucks only in adjacent lanes, oncoming or parked at the roadside. "
            "A passenger car or passenger bus alone is not a truck.")


def proposal(clip):
    from collections import defaultdict
    routes=set()
    ranked=[]
    marks=defaultdict(list)
    for e in clip["presets"]:
        if e["code"]=="back_truck":
            routes.add("legacy")
    for tid,track in enumerate(clip["tracks"]):
        for d in track:
            label=d.get("raw_label",d.get("label"))
            if label not in ("truck","car","bus"):
                continue
            l,t,r,b=d["box"]
            cx=(l+r)/2
            lateral=abs(cx-.5)
            if b<.27 or r<.16 or l>.84:
                continue
            if label=="truck":
                routes.add("truck")
            elif label=="bus" or b-t>=.105 and r-l>=.065:
                routes.add("large_vehicle")
            elif l<=.60 and r>=.40:
                routes.add("corridor_vehicle")
            else:
                continue
            if 0<d.get("x_m",0)<=120 and abs(d.get("y_m",999))<=3:
                routes.add("calibrated_vehicle")
            i=d["frame"]
            rank=(label=="truck")*.25 + min(.35,b-t) + .2*d["score"] - lateral
            marks[i].append((rank,dict(track=tid,box=d["box"],score=d["score"])))
            ranked.append((rank,i))
    # Include low-confidence evidence that did not survive track formation.
    for d in clip.get("vehicle_proposals",[]):
        l,t,r,b=d["box"]
        if b>=.3 and l<=.62 and r>=.38 and (d["label"]=="truck" or b-t>=.075):
            routes.add("weak_vehicle")
            if not marks.get(d["frame"]):
                ranked.append((d["score"]*.1-abs((l+r)/2-.5),d["frame"]))
    if not routes:
        return None
    n=len(clip["frames"])
    ids=sorted({i for _,i in ranked})
    return dict(routes=sorted(routes),peak=max(ranked)[1] if ranked else n//2,
                first=min(ids) if ids else 0,last=max(ids) if ids else n-1,
                marks={i:[m for _,m in sorted(items,key=lambda p:-p[0])[:2]] for i,items in marks.items()})


def truck_event(clip,pre=3,post=3):
    if __package__:
        from .scene_mining import _event
    else:
        from scene_mining import _event
    p=proposal(clip)
    if not p:
        return []
    frames=clip["frames"]
    a,b=p["first"],p["last"]
    # Short sightings still need temporal context for the reviewer.
    while b-a<2 and (a or b+1<len(frames)):
        a=max(0,a-1)
        b=min(b+1,len(frames)-1)
    ids=[i for i in range(a,b+1) if frames[i].get("readable") and frames[i].get("source_sha256")]
    if not ids:
        return []
    key=min(ids,key=lambda i:abs(i-p["peak"]))
    tids=sorted({m["track"] for values in p["marks"].values() for m in values})
    e=_event(clip,"back_truck",ids,tids,"核对车型、行驶方向和自车路径",pre,post)
    e.update(routes=p["routes"],policy=VERSION,keyframe=key,key_sha=frames[key]["source_sha256"],
             marks=p["marks"],review_question=QUESTION)
    return [e]

