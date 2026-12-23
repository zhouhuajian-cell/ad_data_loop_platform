"""Class-independent evidence rules for opt-in expanded source retrieval."""
CONCEPTS=(
    ("a tapered traffic cone with a wide base","orange traffic cones with white bands"),
    ("a raised speed hump across the street","a raised speed bump on the asphalt"),
    ("interlocking plastic road barriers","red and white plastic water filled barriers"),
    ("short bollards along a sidewalk","a row of short posts blocking vehicles"),
    ("a safety crash cushion barrel","a group of highway crash barrels"),
    ("a temporary fence around a construction site","portable safety fences for road works"),
    ("a fallen object obstructing traffic","loose debris lying in the lane"),
    ("a loose black rubber tire on the ground","a discarded tyre beside the road"),
    ("a portable red reflective warning triangle standing on the pavement","an emergency triangle behind a broken down car"),
    ("a road sign on a pole","a warning sign on a post"),
    ("a zebra crossing painted on the road","painted lane markings"),
    ("a street with cars","a vehicle wheel"),
    ("a pedestrian or cyclist","a parked bicycle"),
    ("a permanent fence","a guard rail along the road"),
    ("a curb or concrete median","roadside buildings and storefronts"),
    ("thin posts separating lanes","a flexible traffic delineator"),
    ("flat asphalt road","shadows on the street"),
    ("a street light or lamp post","a traffic signal pole"),
    ("a pedestrian sidewalk","an empty sidewalk along a road"),
)

def encode_concepts(m):
    import torch
    texts=[t for pair in CONCEPTS for t in pair]
    encoded=m.proc(text=texts,padding="max_length",return_tensors="pt")
    with torch.inference_mode():
        v=m.model.get_text_features(**{k:x.to(m.device) for k,x in encoded.items()}).float()
        v=torch.nn.functional.normalize(v,dim=-1).reshape(len(CONCEPTS),2,-1)
        return torch.nn.functional.normalize(v.mean(1),dim=-1)


def reference_class(raw,concepts,count):
    import numpy as np
    order=raw.argsort()
    first=int(order[-1])
    if first<count and raw[first]-raw[order[-2]]>=.008:
        return first
    label=int(np.argmax(concepts))
    if label<count and concepts[label]>=.14 and raw[label]>=raw[first]-.025:
        return label
    return None


def evidence(raw,concepts,k):
    import numpy as np
    return (raw[:,k]-np.delete(raw,k,axis=1).max(1),
            concepts[:,k]-np.delete(concepts,k,axis=1).max(1))


def select(scores,raw,concepts,base,k,threshold,expand):
    import numpy as np
    valid=base & (scores>=threshold)
    if k is None:
        return valid
    a,b=evidence(raw,concepts,k)
    valid &= ((a>=.004)&(b>=-.006))|((a>=-.025)&(b>=.012))
    if expand:
        support=(a>=.015)&(b>=.012)&(raw[:,k]>=.13)&(concepts[:,k]>=.13)
        valid |= (scores>=max(.60,threshold-.10))&support
    return valid


def windows(w,h):
    return [(0,0,w,h)]+[(x,y,x+w//2,y+h//2) for y in (h//4,h//2) for x in (0,w//4,w//2)]


def verify_context(m,images,hits,retry):
    import numpy as np
    pending=[]
    for (i,k),hit in retry.items():
        if any(h["label"]==hit["label"] for h in hits[i]):continue
        x,y,u,v=hit["box"]
        pad=.8*max(u-x,v-y)
        w,h=images[i].size
        box=(max(0,x-pad),max(0,y-pad),min(w,u+pad),min(h,v+pad))
        pending.append((i,k,hit,box))
    for start in range(0,len(pending),12):
        batch=pending[start:start+12]
        visual=m.features([images[i].crop(box) for i,_,_,box in batch])
        raw=(visual@m.text.T).cpu().numpy()
        concepts=(visual@m.concepts.T).cpu().numpy()
        for j,(i,k,hit,_) in enumerate(batch):
            a,b=evidence(raw[j:j+1],concepts[j:j+1],k)
            if a[0]>=.01 and b[0]>=.018:
                hits[i].append(dict(hit,priority=False,expanded=True,scale="context",
                                    verification_margin=round(float(min(a[0],b[0])),5)))


def supported_region(primary, secondary, k, *, texture=None):
    """Same acceptance rule at both scales. Never promote an ambiguous crop."""
    import numpy as np
    a,b=evidence(primary,secondary,k)
    valid=(a>=.015)&(b>=.018)&(primary[:,k]>=.13)&(secondary[:,k]>=.14)
    # FP16 service and FP32 CPU margins can straddle the concept cutoff.
    # Require both the full combined margin and local physical evidence.
    if texture is not None and not valid.any():
        near=(a>=.015)&(b>=.0175)&(a+b>=.033)&(primary[:,k]>=.13)&(secondary[:,k]>=.14)
        for j in np.flatnonzero(near):
            valid[j]=texture(j)
    if not valid.any():return None
    j=int(np.argmax(np.where(valid,a+b,-np.inf)))
    return j,round(float(min(primary[j,k],secondary[j,k])),5),round(float(min(a[j],b[j])),5)


def road_windows(w,h):
    # Smaller overlapping views across the driving corridor and both curbs.
    return [(round(w*x/10),round(.43*h),round(w*(x+3)/10),round(.785*h))
            for x in (0,2,4,6,7)]


def refine_classes(primary, names, missing):
    import numpy as np
    # Reserve extra crops for repeated support at the same primary margin
    # used by supported_region. A single weak winner does not justify a pass.
    return [k for k,name in enumerate(names) if name in missing and
            np.count_nonzero(primary[:,k]-np.delete(primary,k,axis=1).max(axis=1)>=.015)>=2]


def append_region(row,regions,label,result,scale):
    j,score,margin=result
    row.append(dict(label=label,score=score,box=regions[j],region=True,expanded=True,
                    priority=False,verification_margin=margin,scale=scale))


def supplement(m,images,hits,labels=None):
    import numpy as np
    # Encode two sets of seven regions per pass, with a small bounded batch.
    for start in range(0,len(images),2):
        crops=[]
        work=[]
        for im,row in zip(images[start:start+2],hits[start:start+2]):
            missing=set(m.cfg["labels"] if labels is None else labels)-{h["label"] for h in row}
            if not missing:continue
            regions=windows(*im.size)
            work.append((len(crops),regions,row,missing,im))
            crops.extend(im.crop(box) for box in regions)
        if not work:continue
        features=m.features(crops)
        raw=(features@m.text.T).cpu().numpy()
        concepts=(features@m.concepts.T).cpu().numpy()
        fine=[]
        retry=[]
        for offset,regions,row,missing,im in work:
            primary=raw[offset:offset+len(regions)]
            secondary=concepts[offset:offset+len(regions)]
            for k,label in enumerate(m.names):
                if label not in missing:continue
                texture=None
                if label=="减速带" and labels is not None:
                    from bump_region import textured_strip
                    texture=lambda j: textured_strip(im,regions[j])
                result=supported_region(primary,secondary,k,texture=texture)
                if result:
                    append_region(row,regions,label,result,"wide")
                    missing.remove(label)
            # One shared pass for unresolved small targets, independent of label count.
            keys=refine_classes(primary,m.names,missing)
            if keys:
                boxes=road_windows(*im.size)
                retry.append((len(fine),boxes,keys,row))
                fine.extend(im.crop(box) for box in boxes)
        if fine:
            features=m.features(fine)
            local=(features@m.text.T).cpu().numpy()
            context=(features@m.concepts.T).cpu().numpy()
            for offset,boxes,keys,row in retry:
                part=slice(offset,offset+len(boxes))
                for k in keys:
                    result=supported_region(local[part],context[part],k)
                    if result:append_region(row,boxes,m.names[k],result,"road")
    if "减速带" in m.cfg["labels"]:
        from bump_region import filter_regions
        filter_regions(images,hits)


def condition_bank(m,description):
    import torch
    prompts=[description,"a photo of "+description,"a view of "+description,
             "a pedestrian on a sidewalk","a person riding a bike","a person standing next to a bicycle",
             "a person crossing a street without a crosswalk","a person in the street",
             "an empty crosswalk","a bike on the road","a motorcycle"]
    encoded=m.proc(text=prompts,padding="max_length",return_tensors="pt")
    with torch.inference_mode():
        return torch.nn.functional.normalize(m.model.get_text_features(**{k:v.to(m.device) for k,v in encoded.items()}).float(),dim=-1)


def relation_bank(m,phrase):
    import re
    import torch
    match=re.search(r"\b(?:at|on|in|beside|across|under|near|over|behind|next to)\s+((?:an?|the)\s+.+)$",phrase,re.I)
    if not match:return None
    subject=match.group(1)
    prompts=[subject,"a photograph of "+subject,"a street scene with "+subject,
             "an empty road","a city sidewalk","a street with cars","a street without markings",
             "a road with lane markings","a bicycle path"]
    tokens=m.proc(text=prompts,padding="max_length",return_tensors="pt")
    with torch.inference_mode():
        features=m.model.get_text_features(**{k:v.to(m.device) for k,v in tokens.items()})
        return torch.nn.functional.normalize(features.float(),dim=-1)


def confirm_relation(m,image,row):
    if m.relation is None or not row:return row
    import torch
    crops=[]
    for hit in row:
        x,y,u,b=hit["box"]
        d=max(b-y,u-x,min(image.size)*.17)
        crops.append(image.crop((max(0,x-d*1.5),max(0,y-d*.3),min(image.width,u+d*1.5),min(image.height,b+d*.7))))
    feat=torch.cat([m.parent.features(crops[j:j+8]) for j in range(0,len(crops),8)])
    z=(feat@m.relation.T).cpu().numpy()
    margins=z[:,:3].mean(1)-z[:,3:].max(1)
    return [dict(h,relation_margin=round(float(a),5)) for h,a in zip(row,margins) if a>=.01]


def scene_features(m, images, hits):
    """Batch only empty frames. Reuse the selected crop for the cold-start check."""
    import torch
    jobs = [(i,box) for i,(im,row) in enumerate(zip(images,hits)) if not row
            for box in windows(*im.size)]
    parts = {}
    for start in range(0,len(jobs),12):
        batch = jobs[start:start+12]
        features = m.parent.features([images[i].crop(box) for i,box in batch])
        for (i,_),vec in zip(batch,features):
            parts.setdefault(i,[]).append(vec)
    return {i:torch.stack(v) for i,v in parts.items()}


def verify_scene(m,images,hits):
    # Weak detections get an independent context check. Never report a region as a box.
    import numpy as np
    cached = scene_features(m,images,hits) if m.cfg.get("context_preview") else {}
    for i,(image,row) in enumerate(zip(images,hits)):
        if row:
            keep=[]
            for hit in row:
                if hit["priority"]:
                    keep.append(hit)
                    continue
                x,y,u,v=hit["box"]
                w,h=u-x,v-y
                crops=[image.crop((max(0,x-w*a),max(0,y-h*a),min(image.width,u+w*a),min(image.height,v+h*a))) for a in (.5,1.5)]
                z=(m.parent.features(crops)@m.scene_bank.T).cpu().numpy()
                if (z[:,:3].mean(1)-z[:,3:].max(1)).mean()>=-.025:keep.append(hit)
            hits[i]=confirm_relation(m,image,keep)
            continue
        regions=windows(*image.size)
        features = cached[i] if i in cached else m.parent.features([image.crop(box) for box in regions])
        z=(features@m.scene_bank.T).cpu().numpy()
        scores=z[:,:3].mean(1)
        margin=scores-z[:,3:].max(1)
        j=int(margin.argmax())
        if margin[j]<-.005 or scores[j]<.10:continue
        cold = margin[j]<.01
        query="Is there clearly "+m.description+" visible in this image? A: yes. B: no, a different scene. C: unclear. Answer A, B or C."
        support=m.vlm.verify(image.crop(regions[j]),query)
        if support<.8:continue
        if cold:
            from frame_zero_shot import Intent,rank_candidate,visual_check
            # A weak patch needs independent confirmation in full context.
            check=visual_check(m.vlm,image,m.description)
            local=(features[j:j+1]@m.text.T).cpu().numpy()
            competing=np.column_stack((local[:,:2],local[:,3:]))
            if check<1 or not rank_candidate(Intent((0,)),[],competing,0.,check):
                continue
        row.append(dict(label=m.cfg["target"]+" "+m.cfg["condition"],score=round(support,5),
                        verification_margin=round(float(margin[j]),5),context_support=round(support,4),
                        box=regions[j],region=True,expanded=True,priority=False))
        hits[i]=confirm_relation(m,image,row)
