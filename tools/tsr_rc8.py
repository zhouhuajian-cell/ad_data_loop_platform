"""RC8 verification route, intentionally isolated from approved front/sign taxonomy routes."""
import math
import numpy as np

if __package__:
    from .tsr_mining import iou, CLASSES, LABEL
    from .tsr_rc8_face import predict
    from .tsr_v4_faces import crop
else:
    from tsr_mining import iou, CLASSES, LABEL
    from tsr_rc8_face import predict
    from tsr_v4_faces import crop

POLICY = "tsr-front-recovery-1.0-rc8"
MIN_SIDE = 5
MIN_SCORE = .025


def logit(z):
    z = min(.9999, max(.0001, float(z)))
    return math.log(z/(1-z))


def sigmoid(z):
    return 1./(1.+math.exp(-min(30., max(-30., z))))


def boxes(data):
    width, height = data["size"]
    single=data.get("single_front",False)
    def parse(rows, kind, rect):
        l, t, u, b = rect
        if not (0<=l<u<=width and 0<=t<b<=height):
            raise ValueError("invalid view")
        for x,y,r,v,score,k in rows:
            if (not all(math.isfinite(z) for z in (x,y,r,v,score,k)) or not 0<=score<=1
                    or not 0<=int(k)<len(CLASSES) or k!=int(k)):
                raise ValueError("bad proposal")
            if single and k!=0:
                raise ValueError("unexpected single-foreground category")
            if CLASSES[int(k)]=="signal" or score<MIN_SCORE or min(r-x,v-y)<MIN_SIDE:
                continue
            if x<-.5 or y<-.5 or r>u-l+.5 or v>b-t+.5:
                raise ValueError("out-of-view bounds")
            # A physical image boundary is not a synthetic tile seam.
            if kind=="tile" and ((l and x<3) or (t and y<3) or
                                 (u<width and r>u-l-3) or (b<height and v>b-t-3)):
                continue
            yield dict(box=[round(x+l),round(y+t),round(r+l),round(v+t)],
                       score=float(score),kind=kind,coarse=LABEL if single else CLASSES[int(k)])
    for k in ("primary","control"):
        yield from parse(data[k],k,(0,0,width,height))
    for tile in data["tiles"]:
        yield from parse(tile["boxes"],"tile",tile["rect"])


def cluster(data):
    """One vote per scale family, not per overlapping crop or coarse class."""
    groups=[]
    for item in sorted(boxes(data), key=lambda r:-r["score"]):
        val, idx = max(((iou(g[0]["box"],item["box"]),j) for j,g in enumerate(groups)),
                       default=(0,-1))
        if val<.48:
            groups.append([item])
        elif all(h["kind"]!=item["kind"] for h in groups[idx]):
            groups[idx].append(item)
    out=[]
    for group in groups:
        lead = group[0]
        # Blend only tightly matching rectangles. Never average two adjacent panels.
        stable=[p for p in group if iou(p["box"],lead["box"])>=.64]
        weights=[v["score"]**2 for v in stable]
        box=[round(sum(v["box"][i]*a for a,v in zip(weights,stable))/sum(weights)) for i in range(4)]
        out.append(dict(box=box,tsr_class=lead["coarse"],
                        scores={p["kind"]:p["score"] for p in group},detection=lead["score"]))
    return out


def attach(frames, encoder, params):
    """Bounded batch of proposal crops. Full frames need not remain resident after extraction."""
    results=[]
    slots=[]
    batch=[]
    surrounding=[]
    def flush():
        if not slots:
            return
        probs=predict(encoder.encode(batch),params)
        if len(probs)!=len(slots) or not np.isfinite(probs).all():
            raise ValueError("incomplete verifier response")
        for h,z in zip(slots,probs):
            h["face_score"]=float(z)
        if surrounding:
            votes=predict(encoder.encode(surrounding),params["surround"])
            if len(votes)!=len(slots) or not np.isfinite(votes).all():
                raise ValueError("incomplete context response")
            for h,z in zip(slots,votes):
                h["surround_score"]=float(z)
            surrounding.clear()
        batch.clear()
        slots.clear()

    for im, data in frames:
        if list(data["size"])!=[im.shape[1],im.shape[0]]:
            raise ValueError("source dimension drift")
        hits=cluster(data)
        for h in hits:
            slots.append(h)
            batch.append(crop(im,h["box"]))
            if "surround" in params:
                surrounding.append(crop(im,h["box"],.80))
            if len(slots)==8:
                flush()
        results.append(dict(sha=data["sha"],hits=hits))
    flush()
    return results


def confidence(hit, policy):
    """Operating score, not a calibrated probability of correctness."""
    strengths=hit["scores"]
    det=hit["detection"]
    face=hit["face_score"]
    if not 0<=face<=1 or not 0<det<=1 or det!=max(strengths.values()):
        raise ValueError("invalid evidence")
    if not strengths.keys()<={"primary","control","tile"}:
        raise ValueError("invalid view type")
    # Clip the influence of the face model; one weak crop must not veto strong geometry.
    z=logit(det)+policy["support"]*(len(strengths)-1)
    z+=policy["face"]*min(3.5,max(-4.,logit(face)))
    if policy.get("surround",0.):
        p=hit.get("surround_score")
        if p is None or not 0<=p<=1:
            raise ValueError("missing context evidence")
        z+=policy["surround"]*min(3.5,max(-4.,logit(p)))
    if len(strengths)==1 and "tile" in strengths:
        z-=policy["isolated_tile"]
    return sigmoid(z)


def select(hits, policy, identity):
    """Return review-only records. Production admission is handled by a separate gate."""
    if (not identity or policy.get("version")!=POLICY or not 0<policy["cut"]<1
            or not 0<=policy["support"]<=2 or not 0<=policy["face"]<=2
            or not 0<=policy.get("surround",0.)<=2
            or not 0<=policy["isolated_tile"]<=2):
        raise ValueError("wrong detection policy")
    accepted=[]
    for h in hits:
        if h.get("decision") in ("back","reject") or h.get("simulation_only"):
            continue
        score=confidence(h,policy)
        if score>=policy["cut"]:
            accepted.append(dict(h,score=score,label=LABEL,source=identity,sign_policy=POLICY,
                                 needs_review=True,training_eligible=False,validation_only=True))
    return sorted(accepted,key=lambda h:-h["score"])
