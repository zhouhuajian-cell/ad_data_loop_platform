"""Shared scene evidence fusion. Grades are for review ordering, never delivery."""
import math
from collections import defaultdict

if __package__:
    from . import scene_mining as mining,scene_language as lang,clip_evidence as ce
else:
    import scene_mining as mining,scene_language as lang,clip_evidence as ce

VERSION="scene-quality-1"
# Roles are ordered like the existing specialist track IDs.
ROLES={"pr_ahead_car":["person","person"],"rd_ahead_car":["rider","rider"],
       "pr_between_nearby_car":["person","vehicle","vehicle"],
       "motorcycle_back_veh":["motorcycle","vehicle"],"motorcycle_depth":["motorcycle","vehicle"],
       "following_truck":["truck"],"back_truck":["truck"],"snow_rider":["rider"],
       "near_obstacle":["any"],"urban_turn":[]}
ALIASES={"vehicle":{"小车","大车","公交车"},"rider":{"两轮车","骑行者"},
         "truck":{"大车","货车","卡车","重型货车"},"speed_bump":{"减速带","减速丘"}}


def aliases(name):
    values={name,lang.STATIC.get(name,name),ce.OBJECTS.get(name,name)}
    values.update(ALIASES.get(name,()))
    values.update(lang.OBJECTS.get(name,name).split("|"))
    return values


def roles(branch):
    if branch["preset"]:
        return ROLES[branch["preset"]]
    return branch["targets"]*branch["rule"].get("count",1)


def _tag_support(tags,targets,branch):
    object_tags=set()
    for k in ("objects","static_obstacles","traffic_sign"):
        object_tags.update(tags.get(k) or [])
    if targets:
        return all(bool(aliases(name)&object_tags) for name in targets)
    return bool(branch["tags"]) and all(v in (tags.get(k) or []) for k,v in branch["tags"].items())


def _measure(d,front):
    l,t,r,b=d["box"]
    s=d.get("score",0)
    if not (0<=l<r<=1 and 0<=t<b<=1 and 0<=s<=1):
        return None
    off=abs((l+r)/2-.5)
    metric="x_m" in d and "y_m" in d
    if front and not (0<d["x_m"]<=120 and abs(d["y_m"])<=2 if metric else off<=.22):
        return None
    size=math.sqrt((b-t)*(r-l))
    clear=size>=.035 and s>=.5 and min(l,t,1-r,1-b)>.002
    rank=.5*s+min(.35,size)+.15*(1-2*off)
    return rank,clear,metric


def _joint(clip,event,targets,front):
    ids=event.get("tracks",[])
    homogeneous=len(set(targets))==1 and len(ids)>=len(targets)
    if not targets or (not homogeneous and len(ids)!=len(targets)) or len(set(ids))!=len(ids):
        return None
    sampled=bool(event.get("sampled_review"))
    observed=set(event.get("sampled_review") or event["observed_frames"])
    matches=defaultdict(dict)
    seen=set()
    names=[targets[0]]*len(ids) if homogeneous else targets
    for tid,name in zip(ids,names):
        for d in clip["tracks"][tid]:
            i=d["frame"]
            if i not in observed or (name!="any" and not lang._is(d,name)):
                continue
            if lang._is(d,"traffic sign") and ce.sign_decision(d) not in ("front","review"):
                continue
            measure=_measure(d,front)
            if measure is not None:
                if lang._is(d,"traffic sign") and ce.sign_decision(d)=="review":
                    # Pending observations can locate a candidate, never support a stable run.
                    measure=(measure[0],False,measure[2])
                matches[i][tid]=(d,measure)
    frames=[]
    required=len(targets)
    for i,items in sorted(matches.items()):
        f=clip["frames"][i]
        sha=f.get("source_sha256")
        if (len(items)<required if homogeneous else len(items)!=len(ids)) or not f.get("readable") or not sha or sha in seen:
            continue
        seen.add(sha)
        # A group is only as visible as its least visible participant.
        ordered=[items[j] for j in ids if j in items]
        if homogeneous:
            ordered=sorted(ordered,key=lambda p:p[1][0],reverse=True)[:max(required,min(len(ordered),6))]
        ds,measures=zip(*ordered)
        top_req=measures[:required]
        clarity=min(.08,f.get("sharpness",0)/2500)
        frames.append(dict(frame=ds[0]["sample_index"] if sampled else i,source_frame=i,
                           rank=min(v[0] for v in top_req)+clarity,clear=all(v[1] for v in top_req),
                           metric=all(v[2] for v in top_req),boxes=[d["box"] for d in ds],
                           confidence=min(d["score"] for d in ds[:required])))
    if not frames:
        return None
    runs=list(mining._runs([f for f in frames if f["clear"]]))
    stable=[r for r in runs if len(r)>=3]
    best=max(stable or [[f] for f in frames],key=lambda r:max(f["rank"] for f in r)+.01*min(12,len(r)))
    key=max(best,key=lambda f:(f["clear"],f["rank"],-abs(f["source_frame"]-event["keyframe"])))
    return dict(frame=key["source_frame"],span=[best[0]["source_frame"],best[-1]["source_frame"]],boxes=key["boxes"],
                sampled=sampled,verified_samples=len(best),
                box=key["boxes"][0],score=key["confidence"],observations=len(frames),
                rank=round(key["rank"]+.01*min(len(best),12),5),stable=bool(stable),
                reason=("标定位置" if key["metric"] else "画面中心估计") if front else
                       ("同帧多目标" if len(targets)>1 else "目标轨迹"))


def focus(clip,event,plan,weak=None):
    branch=plan["branches"][event["branch"]]
    targets=roles(branch)
    verified={k:v for k,v in clip["tags"].items() if k not in clip.get("inferred_tags",{})}
    tagged=_tag_support(verified,targets,branch)
    weak_tag=_tag_support(weak or {},targets,branch)
    info=dict(version=VERSION,tagged=tagged,weak_tag=weak_tag,targets=targets,
              inferred=clip.get("inferred_tags",{}),stable=False,rank=0.,observations=0,
              reason="仅片段证据",priority=False)
    if event["code"]=="back_truck":
        if __package__:
            from .scene_clip_view import truck_focus
        else:
            from scene_clip_view import truck_focus
        specialist=truck_focus(clip)
        info.update(specialist)
        if "span" in specialist:
            info["observations"]=specialist["span"][1]-specialist["span"][0]+1
            info["stable"]=info["observations"]>=3
        # A clearly visible track remains eligible on an entirely unlabeled source.
        if clip.get("raw") and info["stable"]:
            info["priority"]=True
    elif targets:
        hit=_joint(clip,event,targets,branch["front"])
        if hit:
            info.update(hit)
            info["priority"]=hit["stable"] and (tagged or hit["score"]>=.7)
            if "traffic sign" in targets:
                sources=[d for tid in event["tracks"] for d in clip["tracks"][tid]
                         if d["frame"]==hit["frame"] and lang._is(d,"traffic sign")]
                info["tsr_sources"]=[d.get("source","unknown") for d in sources]
                info["signs"]=[{k:d[k] for k in ("country","fine_code","fine_score","tsr_release","needs_review",
                                               "sign_policy","decision","detail") if k in d} for d in sources]
                if any(ce.sign_decision(d)=="review" for d in sources):
                    info.update(priority=False,needs_review=True,reason="标牌正面待人工复核")
                elif not sources or any(d.get("needs_review") or d.get("source")=="stored_sign" or (not d.get("tsr_release") and d.get("source")!="tsr_sign.pt") for d in sources):
                    info.update(priority=False,reason="标牌补检或历史证据，需人工复核")
        else:
            info["reason"]="未定位连续目标"
    else:
        valid=[i for i in event["observed_frames"] if clip["frames"][i].get("readable")
               and clip["frames"][i].get("source_sha256")]
        if valid:
            center=(valid[0]+valid[-1])/2
            def key(i):
                brightness=clip["frames"][i].get("luma")
                return (brightness is None or 18<brightness<237,min(200,clip["frames"][i].get("sharpness",0)),-abs(i-center))
            info.update(frame=max(valid,key=key),span=[valid[0],valid[-1]],observations=len(valid),
                        reason="场景标签" if tagged else "视觉推断",rank=.5 if tagged else .25)
            info["priority"]=tagged and len(valid)>=3
    info["rank"]=round(info["rank"]+(.12 if tagged else .04 if weak_tag else 0),5)
    if event.get("vote") in ("reject","unclear") or event.get("order_agreement") is False:
        info["priority"]=False
        info["reason"]+=" · 模型分歧或反对"
    info["grade"]=("priority" if info["priority"] else "uncertain" if
                   event.get("vote") in ("reject","unclear") or info.get("needs_review") or not info["observations"] else "standard")
    return info


def choose(clip,events,plan,weak=None):
    if not events:
        return None
    # Preserve the event used by the frozen model. Ranking does not rewrite its vote.
    original=mining.select_events(events,1)[0]
    candidates=[(e,focus(clip,e,plan,weak)) for e in events]
    selected,review=max(candidates,key=lambda pair:(pair[1]["priority"],pair[1]["stable"],
                                                   pair[1]["rank"],pair[0] is original))
    if review.get("sampled"):
        first,last=review["span"]
        review["review_samples"]=selected["sampled_review"]
        selected=dict(selected,start=max(0,first-2),end=min(len(clip["frames"])-1,last+2),trigger=[first,last])
    return dict(original,focus=dict(review,review_branch=selected["branch"],
                matched_branches=sorted({e["branch"] for e in events}),
                review_trigger=selected["trigger"],review_window=[selected["start"],selected["end"]]))


def apply_vote(event):
    f=event["focus"]
    if event.get("vote") in ("reject","unclear") or event.get("order_agreement") is False:
        f.update(priority=False,grade="uncertain",reason=f["reason"]+" · 模型分歧或反对")
    elif (event.get("semantic") or event.get("code")=="semantic_probe") and event.get("vote")=="support":
        if not f.get("observations") and len(event.get("review_frames",()))>=3:
            f.update(observations=len(event["review_frames"]),frame=event["keyframe"],span=event["trigger"])
        f.update(grade="priority" if f.get("priority") or event.get("log_odds",0)>=1.6 else "standard",
                 reason=f["reason"]+" · 7B双序复核通过")
    return event


def apply_feedback(event,records,label):
    """A human answer describes its own interval only. Never change the hit set."""
    f=event["focus"]
    key=f.get("frame",event["keyframe"])
    for record in records:
        item=record.get("payload") or {}
        if (record["label"]!=label or record["item"]!=event["source_hash"]
                or item.get("evidence_revision")!=event["evidence_revision"]
                or item.get("uid")!=event.get("raw_ref",{}).get("asset_clip",event["uid"])
                or not item["start"]<=key<=item["end"]):
            continue
        f["review_revision"]=record["revision"]
        f["human"]=bool(item["answer"])
        if f["human"]:
            f["rank"]+=1
        else:
            f.update(priority=False,grade="uncertain",rank=-20)
        break
    return event
