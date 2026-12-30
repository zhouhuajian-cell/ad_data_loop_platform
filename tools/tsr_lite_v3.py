import numpy as np

def review(old, label, side, probe, votes, score, other):
    if old == "Warning_SideWalk" and side < 12 and score < .80 and probe < .50:
        return "Other"
    if old != "Other" or votes < 4/6 or other >= .20 or side < 21:
        return old
    if label == "max_speed" and probe <= .50:
        return old
    if label == "Warning_Child" and side < 41:
        return old
    floor = {"Warning_ConstructionSign": .65, "Warning_Child": .60,
             "Warning_SideWalk": .60, "max_speed": .60}.get(label)
    return label if floor is not None and score >= floor else old

def refine_lite(old, reason, codes, sc, i, box):
    if old not in ("Other", "Warning_SideWalk") or reason in ("negative", "invalid"):
        return old, reason
    heads = np.stack([sc[name][i] for name in ("base", "whole", "extended", "real", "control", "probe")])
    if not np.isfinite(heads).all():
        return old, reason
    v = .2*heads[0] + .1*heads[1] + .7*heads[2:5].mean(0)
    j = int(v[:35].argmax()) if old == "Other" else codes.index(old)
    side = min(box[2]-box[0],box[3]-box[1])
    new = review(old, codes[j], side, heads[5,j], (heads.argmax(1)==j).mean(), v[j], heads[:,0].mean())
    if new == old:
        return old, reason
    return new, "small_reject" if new == "Other" else "consensus_v3"

from functools import lru_cache
from pathlib import Path
import hashlib
import cv2

@lru_cache(maxsize=1)
def bike_models():
    models = []
    for name, digest in (
        ("tsr_bike17.npz", "c82fbca2a14328db1f7645fec0a4966280906a697148d712810056f86a2f6458"),
        ("tsr_pair13.npz", "492f60cc3bef9d62eb6033183ca2af562b65ecf1ac4cd3aa0e2577ceb54d0454"),
    ):
        p = Path(__file__).with_name(name)
        if hashlib.sha256(p.read_bytes()).hexdigest() != digest:
            raise ValueError("TSR head integrity check failed")
        with np.load(p) as z:
            models.append(dict(z))
    return models

def norm(x):
    return x / max(np.linalg.norm(x), 1e-6)

def regional(old, reason, country, image, box, feature, quality):
    if reason in ("negative", "invalid") or country not in ("DE", "FR"):
        return old, reason
    if not np.isfinite(quality) or quality < (.85 if country == "DE" else .25):
        return old, reason
    if old != "Other" and not (country == "FR" and old == "E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_END"):
        return old, reason
    l,t,r,b = [max(0,int(round(x))) for x in box]
    tile = image[t:b,l:r]
    if min(tile.shape[:2]) < 10:
        return old, reason
    bike, pair = bike_models()
    scores = np.r_[norm(feature-pair["mean"]),np.float32(1)] @ pair["beta"]
    start,end,road,exit_,shared,other = scores
    if country == "DE":
        margin = norm(feature-bike["mu"]) @ bike["beta"]
        if bike17(tile,scores,margin):
            return "E_SIGN_BICYCLE_STREET_START","bike_de_v3"
    elif end >= .44 and end-exit_ >= .24 and start >= -.05 and end-max(start,road,exit_,shared,other) > .10:
        red,_,blue = evidence(tile,[0,0,tile.shape[1],len(tile)])
        if red > .23 and blue > .18:
            return "E_SIGN_BICYCLE_STREET_END","bike_fr_v3"
    return old, reason

def evidence(im,b):
 l,t,r,u=map(round,b)
 if min(r-l,u-t)<10:return (0,0,0)
 tile=cv2.resize(im[t:u,l:r],(48,48))
 blue,green,red=tile.astype('f').transpose(2,0,1)
 y,x=np.mgrid[:48,:48]
 center=(x>4)&(x<43)&(y>4)&(y<43)
 redmask=(red>green*1.28+8)&(red>blue*1.24+8)
 dark=(green<np.percentile(green,30))&(green<125)
 bl=(blue>green*1.11+9)&(blue>red*1.17+8)
 def slash(mask):
  peak=0
  for slope in (.75,1,1.25):
   for bias in (-4,0,4):
    dist=abs(y-23.5+slope*(x-23.5)-bias)
    axis=(dist<3)&center;side=(dist>7)&center
    peak=max(peak,mask[axis].mean()-mask[side].mean())
  return peak
 return (slash(redmask),slash(dark),bl[center].mean())

def bike17(tile,score,margin):
 if min(tile.shape[:2])<16 or not .75<=tile.shape[1]/tile.shape[0]<=1.32:return False
 start,end,road,exit_,shared,other=score
 if start<.30 or shared>.25 or start-shared<.16 or margin<.25:return False
 red,_,blue=evidence(tile,[0,0,tile.shape[1],len(tile)])
 if red>.12 or blue<.28:return False
 gray=cv2.cvtColor(cv2.resize(tile,(32,32)),cv2.COLOR_BGR2GRAY)
 if gray[5:27,5:27].std()<14:return False
 white=gray>np.percentile(gray[5:27,5:27],72)
 left,right=[white[14:24,u:u+9].mean() for u in (5,18)]
 return min(left,right)>=.29 and abs(left-right)<.20

@lru_cache(maxsize=1)
def zone_model():
    p = Path(__file__).with_name("tsr_zone6.npz")
    if hashlib.sha256(p.read_bytes()).hexdigest() != "89d1a1255070f40f23b5ec46639445f4fe43cf5874adf2928c3a93e7f9b3581a":
        raise ValueError("TSR zone integrity check failed")
    with np.load(p) as z:
        return dict(z)

def recover_zone(old, reason, codes, feature, quality, country):
    if old != "Other" or reason in ("negative", "invalid") or not (.60 <= quality <= 1):
        return old, reason
    model = zone_model()
    x = norm(feature-model["mean"])
    scores = np.r_[x,np.float32(1)] @ model["beta"]
    k = int(scores.argmax())
    if k not in (5,6,17,18,22,23,24,25,26,27,28,29):
        return old, reason
    if k in (24,25) and country in ("DE","ID"):
        return old, reason
    lead = scores[k]-np.partition(scores,-2)[-2]
    if scores[k] < .30 or lead < .10:
        return old, reason
    same = model["labels"] == k
    if not same.any():
        return old, reason
    similarity = model["refs"] @ x
    nearest = similarity[same].max()
    if nearest >= .74 and nearest-similarity[~same].max() >= .08:
        return codes[k], "zone_v3"
    return old, reason
