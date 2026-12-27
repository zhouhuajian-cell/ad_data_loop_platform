"""Adapters keep all predictions, track choices and references in their owning business."""
from collections import defaultdict
from pathlib import Path
import hashlib
import json
import math
import os
import sqlite3

if __package__:
    from . import perception_fusion as shared
else:
    import perception_fusion as shared


def frame_targets(cfg,matcher):
    if cfg.get("tsr_route") or cfg.get("paint_trial"):
        return {}
    if cfg["mode"]=="image":
        i=getattr(matcher,"cls",None)
        name=matcher.names[i] if i is not None else "object"
        values={shared.canonical(name):cfg.get("reference_label","参考图相似区域")}
    elif cfg.get("target"):
        key=shared.canonical(cfg["target"])
        if not key.isascii():
            key=shared.canonical(matcher.condition.subject)
        values={key:cfg["target"]}
    else:
        values={shared.canonical(k):k for k in cfg["labels"]}
    return {k:v for k,v in values.items() if k and k not in shared.PROTECTED
            and all(ord(c)<128 for c in k) and k not in ("traffic sign","road marking")}


def frame_context(meta):
    # Never assume frame number divided by a default fps is a timestamp.
    if hasattr(meta["path"],"timeline"):
        return meta["path"].timeline
    value=meta.get("timestamp")
    video=meta.get("video_source")
    if video and type(value) in (float,int) and math.isfinite(value):
        return video,value
    return None,None


def frame_review(fusion,cfg,matcher,image,meta,hits):
    fusion.conflicts=[]
    names=frame_targets(cfg,matcher)
    if not names:
        return []
    source,seconds=frame_context(meta)
    image_mode=cfg["mode"]=="image"
    primary=[]
    for hit in hits:
        if hit.get("manual") or hit.get("reused"):
            continue
        key=next(iter(names)) if image_mode or cfg.get("target") else shared.canonical(hit["label"])
        if key in names:
            primary.append(dict(hit,label=key))
    def similarity(im,boxes):
        values=[]
        for i in range(0,len(boxes),6):
            crops=[im.crop(b) for b in boxes[i:i+6]]
            values.extend((matcher.features(crops)@matcher.reference).cpu().tolist())
        return values
    extra=fusion.review(image,list(names),primary,source=source,seconds=seconds,
                        confidence=cfg["confidence"],similarity=cfg["similarity"] if image_mode else None,
                        visual=similarity if image_mode else None)
    rows=[]
    for h in extra:
        row=dict(h,label=names[h["label"]],object_key=h["label"],
                 requires_condition_review=bool(cfg.get("condition") or cfg.get("exclude") or cfg.get("scene_condition")))
        if image_mode:
            row.update(detector_score=h["score"],score=h["similarity"])
        rows.append(row)
    return sorted(rows,key=lambda r:-r["score"])


def frame_batch(fusion,cfg,matcher,pending,matches,folder,status):
    if len(pending)!=len(matches):
        raise ValueError("fusion batch mismatch")
    records=[]
    for (image,meta),primary in zip(pending,matches):
        extra=frame_review(fusion,cfg,matcher,image,meta,primary)
        if extra or fusion.conflicts:
            records.append((meta["path"],json.dumps(dict(sha=meta.get("sha256") or
                            hashlib.sha256(image.tobytes()).hexdigest(),hits=extra,conflicts=fusion.conflicts,
                            policy=cfg["shared_fusion"],mode=cfg["mode"],
                            reference=cfg.get("reference_sha256")),ensure_ascii=False,allow_nan=False)))
    if records:
        from contextlib import closing
        if __package__:
            from .tsr_rc3_local import local_root
        else:
            from tsr_rc3_local import local_root
        path=local_root(Path(folder))/"fusion-review.sqlite3"
        if path.is_symlink():
            raise ValueError("unexpected review store")
        with closing(sqlite3.connect(path)) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS candidates(source TEXT PRIMARY KEY,payload TEXT NOT NULL)")
            db.executemany("INSERT OR REPLACE INTO candidates VALUES(?,?)",records)
    status["fusion_shadow"]=dict(fusion.counts)


def clip_targets(plan):
    if __package__:
        from .scene_quality import roles
    else:
        from scene_quality import roles
    requested=set()
    for b in plan["branches"]:
        for label in roles(b):
            if label=="vehicle":
                requested.update(("truck","car","bus"))
            elif label=="rider":
                requested.update(("bicycle","motorcycle"))
            elif label not in ("any","traffic sign","speed_bump"):
                requested.add(shared.canonical(label))
    return sorted(requested-shared.PROTECTED)


def clip_review(clip,plan,fusion,counts):
    """Re-evaluate the unchanged query on an ephemeral copy of the object tracks."""
    if __package__:
        from . import clip_evidence as ce, scene_language as lang, scene_quality as quality
    else:
        import clip_evidence as ce, scene_language as lang, scene_quality as quality
    from PIL import Image
    labels=clip_targets(plan)
    if not labels or not any(lang._common(clip,b,set()) for b in plan["branches"]):
        return None
    if len(clip["frames"])>512:
        raise ValueError("oversized fusion clip")
    grouped=defaultdict(list)
    others=[]
    for track in clip["tracks"]:
        if not track or any(lang._kind(d) not in labels for d in track):
            others.append(track)
        else:
            for d in track:
                grouped[d["frame"]].append(dict(d,label=lang._kind(d)))
    times=clip.get("times")
    proposed=0
    disputes=[]
    fusion.previous=None
    for i,frame in enumerate(clip["frames"]):
        if not frame.get("readable") or not frame.get("source_sha256"):
            fusion.previous=None
            continue
        im=Image.fromarray(ce.read_matching_frame(frame)[:,:,::-1])
        scale=im.size*2
        fast=[dict(d,box=[v*s for v,s in zip(d["box"],scale)]) for d in grouped[i]]
        extra=fusion.review(im,labels,fast,source=clip["uid"],seconds=times[i] if times else None)
        for d in fusion.conflicts:
            disputes.append(dict(frame=i,label=d["label"],box=[v/s for v,s in zip(d["box"],scale)],
                                  score=d["score"],verification=d["verification"]))
        # Only change the temporary counterfactual tracks; stored evidence is immutable.
        denied={(d["label"],tuple(d["box"])) for d in fusion.conflicts}
        if denied:
            grouped[i]=[d for d,p in zip(grouped[i],fast) if (shared.canonical(p["label"]),tuple(p["box"])) not in denied]
        for h in extra:
            grouped[i].append(dict(h,raw_label=h["label"],box=[v/s for v,s in zip(h["box"],scale)]))
        proposed+=len(extra)
    counts["fusion_review_boxes"]+=proposed
    conflict_only=(dict(uid=clip["uid"],source=clip["source_hash"],version=shared.VERSION,
                   training_eligible=False,review_only=True,conflicts=disputes,observations=[]) if disputes else None)
    if not proposed:
        return conflict_only
    tracks=ce.tracks(clip["frames"],lambda f:grouped[f["index"]])
    if __package__:
        from . import perception_scenarios as scenarios
    else:
        import perception_scenarios as scenarios
    combined=others+tracks
    clock=(clip["tags"].get("time") or [None])[0]
    presets=scenarios.candidates(combined,clock)+scenarios.contextual(combined,clip["context"],clock,clip["tags"])
    shadow=dict(clip,tracks=combined,presets=presets)
    events=lang.language_events(shadow,plan,set())
    # New evidence must actually participate in this event. Preserve timing, roles and exclusions.
    events=[e for e in events if any(d.get("fusion_version")==shared.VERSION
            and d["frame"] in e["observed_frames"] for i in e["tracks"] for d in shadow["tracks"][i])]
    if not events:
        return conflict_only
    best=quality.choose(shadow,events,plan,None)
    return dict(uid=clip["uid"],source=clip["source_hash"],trigger=best["trigger"],keyframe=best["keyframe"],
                branch=best["branch"],start=best["start"],end=best["end"],version=shared.VERSION,
                training_eligible=False,review_only=True,conflicts=disputes,observations=[
                    dict(frame=d["frame"],box=d["box"],label=d["label"],score=d["score"])
                    for i in best["tracks"] for d in shadow["tracks"][i] if d.get("fusion_version")==shared.VERSION])
