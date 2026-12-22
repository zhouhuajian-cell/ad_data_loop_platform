"""Offline cold-start retrieval. No query exemplars, persistent state or label fitting."""
from dataclasses import dataclass
from typing import Optional

import numpy as np


@dataclass(frozen=True)
class Intent:
    targets: tuple
    related: Optional[int] = None
    relation: str = "visible"


def _compatible(target, other, relation):
    x, y, r, b = target[:4]
    left, top, right, bottom = other[:4]
    w, h = r - x, b - y
    if min(w, h, right-left, bottom-top) <= 0:
        return False
    cx = (left + right) / 2
    if relation == "holding":
        return x - w <= cx <= r + w and top < y + .45*h and bottom >= y - .35*h
    if relation == "on":
        return left <= (x+r)/2 <= right and top - .08*h <= b <= bottom + .08*h
    if relation == "wearing":
        overlap = max(0, min(right, r) - max(left, x)) * max(0, min(bottom, b) - max(top, y))
        return overlap >= .4 * min(w*h, (right-left)*(bottom-top))
    if relation == "carrying":
        return x-.3*w <= cx <= r+.3*w and y-h <= top <= b and bottom >= y-.3*h
    raise ValueError("unsupported spatial relation")


def bind_related(hits, detections, sx, sy, relation):
    """Bind a relation to the actual subject in the verified crop, in source coordinates."""
    boxes = [(x*sx, y*sy, r*sx, b*sy, c, k) for x,y,r,b,c,k in detections]
    out = []
    for hit in hits:
        x, y, r, b = hit["box"]
        # Class 1 names the whole relationship. It can fire on the accessory
        # alone, so require independent support from the subject prompt (0).
        anchors = [a for a in boxes if a[5] == 0 and a[4] >= .25
                   and x <= (a[0]+a[2])/2 <= r and y <= (a[1]+a[3])/2 <= b]
        pairs = [(a,d) for a in anchors for d in boxes
                 if d[5] == 2 and d[4] >= .15 and _compatible(a,d,relation)]
        if pairs:
            a,d = max(pairs, key=lambda pair: pair[0][4]*pair[1][4])
            out.append(dict(hit, subject_box=list(a[:4]), related_box=list(d[:4]),
                            related_score=round(d[4],4), relation=relation))
    return out


def retrieve(intent, detections, similarities, scene_score):
    """Return a review candidate only. Detector scores are not calibrated probabilities."""
    scores = np.asarray(similarities)
    if scores.ndim != 2 or scores.shape[1] < 3 or not np.isfinite(scores).all():
        raise ValueError("expected two positives followed by competing descriptions")
    if intent.relation not in ("visible", "lateral", "holding", "on", "carrying", "wearing"):
        raise ValueError("unknown relation")
    margins = scores[:, :2].mean(axis=1) - scores[:, 2:].max(axis=1)
    best = float(margins.max())
    for box in sorted(detections, key=lambda d: -d[4]):
        if box[5] not in intent.targets or box[4] < .25:
            continue
        if intent.relation == "lateral":
            if box[2]-box[0] < 1.5*(box[3]-box[1]) or best < .015:
                continue
        elif intent.relation != "visible":
            if not any(d[5] == intent.related and d[4] >= .15
                       and _compatible(box, d, intent.relation) for d in detections):
                continue
        elif box[4] < .65 and best < .01:
            continue
        return "localized"
    # Never infer a pose or a spatial relationship from scene similarity alone.
    if intent.relation == "visible" and (best >= .022 or (scene_score >= 2.5 and best >= -.006)):
        return "review_region"
    return None

def prioritize(intent, boxes, scores, scene_score, verifier_margin):
    """Use a separate visual check for broad region matches, not as a box."""
    if not np.isfinite([scene_score, verifier_margin]).all():
        raise ValueError("invalid score")
    if any(len(b) != 6 or not np.isfinite(b).all() or b[2] <= b[0] or b[3] <= b[1]
           or not 0 <= b[4] <= 1 for b in boxes):
        raise ValueError("invalid detection")
    match = retrieve(intent, boxes, scores, scene_score)
    anchor = max((b[4] for b in boxes if b[5] in intent.targets), default=0.)
    if intent.relation == "visible":
        if match == "localized" and anchor >= .65:
            return match
        if match and verifier_margin > 0:
            return match
        if verifier_margin >= 1 and scene_score >= 1.5:
            return "review_region"
    elif intent.relation in ("holding", "carrying", "wearing"):
        if match:
            return match
        if anchor >= .25 and verifier_margin >= 1:
            return "review_region"
    elif match and verifier_margin > 0:
        return match
    return None

def scene_scores(raw):
    """Compare two affirmative descriptions against alternatives per query.

    Pass one row per source frame, before selecting any candidates. All values
    must come from one project and encoder version.
    """
    raw = np.asarray(raw)
    if raw.ndim != 3 or raw.shape[-1] < 3 or len(raw) < 2 or not np.isfinite(raw).all():
        raise ValueError("expected frame, query, prompt axes")
    z = (raw - raw.mean(axis=0)) / raw.std(axis=0).clip(1e-6)
    positive = z[:, :, :2].mean(axis=2)
    competing = z[:, :, 2:].max(axis=2)
    return positive - .45 * competing


def regions(image):
    """Keep the full road layout alongside three overlapping detail views."""
    w, h = image.size
    return [image] + [
        image.crop((w*j/4, h*.21, w*(j+2)/4, h*.88)) for j in range(3)
    ]


def visual_check(verifier, image, description):
    """Return a yes/no logit difference, not a probability."""
    import torch

    if getattr(verifier,"remote_pose",False) is True:
        return verifier.score(image,description)
    prompt = "Does this photo clearly show " + description + "? Answer Yes or No only."
    msg = [dict(role="user", content=[dict(type="image"), dict(type="text", text=prompt)])]
    proc = verifier.proc
    text = proc.apply_chat_template(msg, tokenize=False, add_generation_prompt=True)
    inp = proc(text=[text], images=[image], return_tensors="pt").to(verifier.model.device)
    with torch.inference_mode():
        logits = verifier.model(**inp).logits[0, -1].float()
        ids = [proc.tokenizer.encode(c, add_special_tokens=False) for c in ("Yes", "No")]
        if any(len(seq) != 1 for seq in ids):
            raise ValueError("verifier requires single-token answers")
        return (logits[ids[0][0]] - logits[ids[1][0]]).item()

def supplemental(intent, boxes, scores, scene_score, verifier_margin):
    """Return ambiguous candidates separately; never create location annotations."""
    if prioritize(intent, boxes, scores, scene_score, verifier_margin):
        return False
    anchors = any(b[5] in intent.targets and b[4] >= .20 for b in boxes)
    if intent.relation == "visible":
        support = np.asarray(scores)[:, :2].mean(axis=1).max()
        return bool(scene_score >= 1.5 and support >= .13 and verifier_margin > -.75)
    if intent.relation == "wearing":
        return bool(anchors and scene_score >= 2.0 and
                    (verifier_margin > 0 or any(b[5] == intent.related for b in boxes)))
    return False

def contextual_review(intent, contacts, crop_margins, scene_score):
    """Second-pass candidates for manual inspection only, including partial occlusion."""
    if intent.relation == "on":
        return bool(contacts)
    if crop_margins is None or not len(crop_margins) or not np.isfinite(crop_margins).all():
        return False
    if intent.relation == "wearing":
        return max(crop_margins) > 0 and scene_score >= 1.5
    if intent.relation == "carrying":
        return max(crop_margins) >= 2.5 and scene_score >= 1.5
    return False


def rank_candidate(intent, boxes, scores, scene_score, verifier_margin,
                   *, contacts=None, crop_margins=None):
    """No historical labels. Never return an automatically approved decision."""
    primary = prioritize(intent, boxes, scores, scene_score, verifier_margin)
    if primary:
        return primary
    if supplemental(intent, boxes, scores, scene_score, verifier_margin):
        return "supplemental"
    if contextual_review(intent, contacts, crop_margins, scene_score):
        return "context_review"
    return None
