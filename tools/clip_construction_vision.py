"""Verify ambiguous construction-vehicle proposals using real matched image crops."""
from collections import defaultdict

POLICY="construction-crop-dual-v1"
CATEGORIES={
    "挖掘机":"yellow or orange excavator with an articulated excavator arm and bucket",
    "装载机":"wheel loader or bulldozer with a large front earthmoving bucket or blade",
    "起重机":"mobile crane with a long telescopic crane boom",
    "压路机":"road roller or asphalt paver with large steel drum or paving equipment",
    "混凝土搅拌车":"concrete mixer truck with a distinctive rotating round tilted mixing drum",
    "普通货车":"ordinary cargo truck, box truck, semi truck or flatbed without construction equipment",
    "罐车":"ordinary cylindrical liquid tanker truck or dry bulk tanker trailer",
    "自卸货车":"ordinary dump truck with an open tipping cargo box",
    "其他":"other road vehicle, car, bus, road infrastructure or background",
}
POSITIVE=set(list(CATEGORIES)[:5])


def proposals(detection,summary):
    import clip_evidence as E
    by_frame=defaultdict(list)
    for track in summary.get("proof",{}).get("objects",{}).get("施工机械",[]):
        if track.get("source")!="vision_open_vocab":continue
        for idx,box,score in zip(track["frames"],track["boxes"],track.get("scores",[])):
            if score>=.4:
                by_frame[idx].append(dict(label="施工机械",box=box,score=score))
    return E.tracks(detection["frames"],lambda f:by_frame[f["index"]])


def verify(verifier,detection,summary,frame_cache=None):
    import clip_evidence as E
    import numpy as np
    from PIL import Image
    tracks=proposals(detection,summary)
    if not tracks:return dict(policy=POLICY,tracks=[],examined=0)
    frames={f["index"]:f for f in detection["frames"]};images=[];index=[]
    for ti,track in enumerate(tracks):
        # Two separated, strongest visible observations per physical track.
        picked=sorted(track,key=lambda d:d["score"],reverse=True)
        selected=[]
        for d in picked:
            if not selected or all(abs(d["frame"]-x["frame"])>=2 for x in selected):selected.append(d)
            if len(selected)>=3:break
        for d in selected:
            f=frames[d["frame"]];im=(frame_cache or {}).get(d["frame"])
            if im is None:im=E.read_matching_frame(f)
            h,w=im.shape[:2];x,y,X,Y=d["box"];dx=(X-x)*.12;dy=(Y-y)*.12
            crop=im[max(0,int((y-dy)*h)):min(h,int((Y+dy)*h)),max(0,int((x-dx)*w)):min(w,int((X+dx)*w))]
            if min(crop.shape[:2])<20:continue
            images.append(Image.fromarray(crop[:,:,::-1])); index.append((ti,d["frame"]))
    if not images:return dict(policy=POLICY,tracks=[],examined=0)
    labels=list(CATEGORIES);text=["A close-up photograph of a "+s+"." for s in CATEGORIES.values()]
    torch=verifier.torch
    classifiers=[]
    for name,model,proc,_ in verifier.models:
        encoded=proc(text=text,padding="max_length",truncation=True,return_tensors="pt")
        with torch.inference_mode():
            matrix=torch.nn.functional.normalize(model.get_text_features(**{k:v.to(verifier.device) for k,v in encoded.items()}).float(),dim=-1)
        classifiers.append((name,model,proc,matrix))
    original=verifier.models
    try:
        verifier.models=classifiers;scores=verifier._score_images(images)
    finally:verifier.models=original
    per_track=defaultdict(list)
    for j,(ti,frame) in enumerate(index):
        votes=[]
        for name,logits in scores:
            row=logits[j];rank=np.argsort(row)[::-1];votes.append(dict(model=name,label=labels[rank[0]],margin=round(float(row[rank[0]]-row[rank[1]]),4)))
        per_track[ti].append(dict(frame=frame,votes=votes))
    approved=[]
    for ti,checks in per_track.items():
        hits=[x for x in checks if len(x["votes"])==2 and all(v["label"] in POSITIVE and v["margin"]>=.005 for v in x["votes"])]
        if len(hits)<2:
            strong=len(hits)==1 and hits[0]["votes"][0]["label"]==hits[0]["votes"][1]["label"] and min(v["margin"] for v in hits[0]["votes"])>=.025
            if not strong:continue
        from collections import Counter
        winner=Counter(v["label"] for x in hits for v in x["votes"]).most_common(1)[0][0]
        ts=tracks[ti];approved.append(dict(frames=[d["frame"] for d in ts],boxes=[d["box"] for d in ts],scores=[d["score"] for d in ts],max_conf=max(d["score"] for d in ts),source="vision_open_vocab",category=winner,crop_verification=checks))
    return dict(policy=POLICY,tracks=approved,examined=len(images),candidate_checks=dict(per_track))


def apply(summary,context):
    result=context.get("construction_vision") or {}
    proofs=summary.get("proof",{}).get("objects",{})
    old=proofs.get("施工机械",[])
    if not old:return
    independent=[t for t in old if t.get("source")!="vision_open_vocab"]
    tracks=independent+result.get("tracks",[])
    verified=summary["confirmed"].get("objects",[])
    if tracks:proofs["施工机械"]=tracks
    else:
        proofs.pop("施工机械",None)
        summary["confirmed"]["objects"]=[v for v in verified if v!="施工机械"]
        candidate=context.setdefault("candidate",{}).setdefault("objects",[])
        if "施工机械" not in candidate:candidate.append("施工机械")
        context.setdefault("retractions",[]).append(dict(dim="objects",values=["施工机械"],reason="开放词汇候选缺少双视觉模型目标裁剪核验"))
