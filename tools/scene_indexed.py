"""Shared prediction cache. No tags are written to the human or accepted label stores."""
import numpy as np
from PIL import Image

if __package__:
    from . import scene_assets as assets, scene_raw as raw, scene_mining as mining, clip_evidence as ce
else:
    import scene_assets as assets, scene_raw as raw, scene_mining as mining, clip_evidence as ce


def environment(db,key,clip,model,needed,counts,refresh):
    indices=sorted({0,len(clip["frames"])//2,len(clip["frames"])-1})
    version=assets.evidence_key("vectors",model,["siglip-rgb-1",indices])
    vectors=None if refresh else db.get(key,"vectors",version)
    if vectors is None:
        images=[Image.fromarray(ce.read_matching_frame(clip["frames"][i])[:,:,::-1]) for i in indices]
        vectors=model.vectors(images)
        if len(vectors)!=len(images) or not np.isfinite(vectors).all():
            raise ValueError("视觉向量不完整")
        db.put(key,"vectors",version,vectors)
        counts["environment_frames"]+=len(indices)
    else:
        counts["reused_vectors"]+=len(indices)
    tags={}
    margins={}
    for field in sorted(needed.intersection(raw.ENV)):
        choices=raw.ENV[field]
        prompts=["a dashcam photograph showing "+x for x in choices.values()]
        prompt_version=assets.digest([version,prompts,list(choices)])
        cached=None if refresh else db.get(key,"environment:"+field,prompt_version)
        if cached is None:
            text_version=assets.evidence_key("vectors",model,prompts)
            text=db.get("shared-text","texts",text_version)
            if text is None:
                text=model.texts(prompts)
                if len(text)!=len(choices) or not np.isfinite(text).all():
                    raise ValueError("文本向量不完整")
                db.put("shared-text","texts",text_version,text)
            scores=np.asarray(vectors,dtype=np.float32)@np.asarray(text,dtype=np.float32).T
            ranked=sorted(zip(scores.mean(axis=0).tolist(),choices),reverse=True)
            cached=dict(label=ranked[0][1],margin=round(ranked[0][0]-ranked[1][0],6),
                        scores=dict(zip(choices,scores.mean(axis=0).tolist())),origin="model")
            db.put(key,"environment:"+field,prompt_version,cached)
        else:
            counts["reused_environment"]+=1
        if cached["margin"]>0:
            tags[field]=[cached["label"]]
            margins[field]=cached["margin"]
    return tags,margins


def build(root,row,plan,model,held,counts,refresh=False):
    item=mining._unpack(row["payload"])
    key=item.get("asset_clip")
    if not key or key!=row["src_hash"]:
        raise ValueError("此 Clip 没有内容索引，请使用原帧挖掘")
    catalog=assets.Catalog(root)
    catalog.verify(item)
    version=assets.evidence_key("objects",model,[raw.VERSION,ce.OBJECT_POLICY,"shared-tracks-1"])
    snapshot=None if refresh else catalog.get(key,"objects",version)
    if snapshot is None:
        clip=raw.build(row,plan,model,held,counts,base_objects=True)
        if not clip:
            return None
        snapshot={k:clip[k] for k in ("times","tracks","context","vehicle_proposals")}
        snapshot["frames"]=[{k:v for k,v in f.items() if k not in ("path","source_version")} for f in clip["frames"]]
        snapshot.update(model=model.identity,origin="model",classes=sorted({
            d.get("raw_label",d["label"]) for t in clip["tracks"] for d in t}))
        catalog.verify(item)
        catalog.put(key,"objects",version,snapshot)
    else:
        if any(f["source_sha256"] in held for f in snapshot["frames"]):
            counts["reserved"]+=1
            return None
        if len(snapshot["frames"])!=len(item["frame_paths"]):
            raise ValueError("索引与片段帧数不一致")
        versions={}
        frames=[]
        for f,p in zip(snapshot["frames"],item["frame_paths"]):
            source=p.split("/.ad-ref-v1/",1)[0]
            if source not in versions:
                versions[source]=ce.frame_version(p)
            frames.append(dict(f,path=p,source_version=versions[source]))
        clip=dict(snapshot,uid=row["id"],source_hash=key,group=row["video"],project=row["project"],
                  frames=frames,raw=True,policy=raw.VERSION)
        counts["reused_object_clips"]+=1
        counts["reused_object_frames"]+=len(frames)
    # Store light/weather in advance. Additional semantics use the same image features.
    fields=raw.fields(plan)|{"weather","time"}
    tags,margins=environment(catalog,key,clip,model,fields,counts,refresh)
    clip.update(tags=tags,inferred_tags=tags,environment_margins=margins,asset_clip=key,
                source_sampling=item.get("source_sampling"))
    if any("speed_bump" in b["targets"]+b["exclude"] for b in plan["branches"]):
        bump_version=assets.evidence_key("bump",model,"review-1")
        regions=None if refresh else catalog.get(key,"bump",bump_version)
        if regions is None:
            model.attach_bumps(clip["frames"])
            regions=[f["speed_bumps"] for f in clip["frames"]]
            catalog.put(key,"bump",bump_version,regions)
            counts["specialist_frames"]+=len(regions)
        else:
            counts["reused_bumps"]+=len(regions)
        def bumps(f):
            return [dict(label="speed_bump",raw_label="speed_bump",score=h.get("similarity",0),box=h["box_norm"])
                    for h in regions[f["index"]].get("candidates",[]) if h.get("box_norm")]
        clip["tracks"].extend(ce.tracks(clip["frames"],bumps))
    clock=(tags.get("time") or [None])[0]
    clip["presets"]=mining.scenarios.candidates(clip["tracks"],clock)+mining.scenarios.contextual(
        clip["tracks"],clip["context"],clock,tags)
    # A raw human decision belongs to a frame interval, not to a model revision.
    clip["revision"]=assets.digest([key,[f["source_sha256"] for f in clip["frames"]]])
    clip["detector_version"]=version
    catalog.verify(item)
    return clip


def augment(root,clip,labels,model,counts,refresh,detect):
    db=assets.Catalog(root)
    key=clip["asset_clip"]
    params=["ground-0.25-0.5s",list(labels.items())]
    if "traffic sign" in labels:
        if __package__:
            from . import tsr_mining
        else:
            import tsr_mining
        params.append(assets.evidence_key("tsr",model,tsr_mining.contract()))
        if tsr_mining.tsr_country.active_pin():
            params.append([tsr_mining.tsr_country.country(f["path"]) for f in clip["frames"]])
    version=assets.evidence_key("ground",model,params)
    tracks=None if refresh else db.get(key,"ground",version)
    if tracks is None:
        start=len(clip["tracks"])
        detect(clip,labels,model,counts)
        db.put(key,"ground",version,clip["tracks"][start:])
    else:
        counts["reused_ground"]+=1
        clip["tracks"].extend(tracks)
