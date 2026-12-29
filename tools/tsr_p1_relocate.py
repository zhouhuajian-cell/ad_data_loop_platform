"""Re-localize clipped panel outlines on geometric rejects. No production state."""
import sys
import cv2
import numpy as np
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tsr_p1_sources import baseline, read, atomic, checked_image
from tsr_p1_project import quad
from tsr_p1_batch import ROOT
from tsr_p0_queue import Queue
from contextlib import closing


def iou(a,b):
    x,y,r,s=a
    l,t,u,v=b
    p=max(0,min(r,u)-max(x,l))*max(0,min(s,v)-max(y,t))
    return p/((r-x)*(s-y)+(u-l)*(v-t)-p)


def fit_boundary(im,box):
    x,y,r,b=box
    w,h=r-x,b-y
    pad=round(max(w,h)*.52)
    if min(w,h)<24 or not .8<=w/h<=1.26 or min(x,y,im.shape[1]-r,im.shape[0]-b)<pad:
        return None
    crop=im[y-pad:b+pad,x-pad:r+pad]
    B,G,R=cv2.split(crop.astype(np.float32))
    # A genuine triangle needs a red exterior on all three edges.
    options=[]
    for label,plane,sides in [("triangle",R-(G*.6+B*.4),3),("square",B-(.32*G+.68*R),4)]:
        if np.percentile(plane[pad:pad+h,pad:pad+w],90)<15:
            continue
        seeds=[]
        for threshold in (9,17,30,45,66,86):
            chroma=np.uint8(plane>=threshold)
            binary=cv2.morphologyEx(chroma,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
            for c in cv2.findContours(binary,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
                hull=cv2.convexHull(c)
                area=cv2.contourArea(hull)
                if area<(.31 if sides==3 else .73)*w*h:
                    continue
                xx,yy,rw,rh=cv2.boundingRect(hull)
                if xx<2 or yy<2 or xx+rw+2>=crop.shape[1] or yy+rh+2>=crop.shape[0]:
                    continue
                if not (.78<=rw/w<=1.52 and .78<=rh/h<=1.52):
                    continue
                if max(abs(xx+rw/2-pad-w/2)/w,abs(yy+rh/2-pad-h/2)/h)>.15:
                    continue
                if not .79<=rw/rh<=1.34:
                    continue
                rect=[xx+x-pad,yy+y-pad,xx+x-pad+rw,yy+y-pad+rh]
                overlap=iou(rect,box)
                if overlap<.5:
                    continue
                poly=cv2.approxPolyDP(hull,(.042 if sides==3 else .034)*cv2.arcLength(hull,True),True).reshape(-1,2)
                if len(poly)!=sides:
                    continue
                if sides==3:
                    # Only upright triangles here. Yield signs cannot be changed into warnings.
                    apex,a,c=sorted(poly,key=lambda q:q[1])
                    if (abs(a[1]-c[1])>.15*rh or abs(apex[0]-xx-.5*rw)>.14*rw or
                            min(a[1],c[1])-apex[1]<.78*rh or not .39<area/(rw*rh)<.65):
                        continue
                elif quad(poly) is None or area/(rw*rh)<.83:
                    continue
                # Require chromatic support along each side, directional contrast
                # outside and a predominantly intact filled exterior.
                center=poly.mean(0)
                inside,outside=[],[]
                for a,c in zip(poly,np.roll(poly,-1,axis=0)):
                    line=np.linspace(a,c,24)[2:-2]
                    step=max(1.45,.042*min(rw,rh))
                    v=c-a
                    n=np.float32([-v[1],v[0]])/np.linalg.norm(v)
                    if np.dot(center-line.mean(0),n)<0:
                        n*=-1
                    def sample(delta):
                        u,z=np.rint(line+n*delta).astype(int).T
                        return plane[z.clip(0,plane.shape[0]-1),u.clip(0,plane.shape[1]-1)]
                    inner=np.maximum(sample(step),sample(step*.45))
                    outer=sample(-1.7*step)
                    inside.append(float(np.mean((inner>=threshold)&(inner-outer>8))))
                    outside.append(float(np.median(inner-outer)))
                if min(inside)<.55 or np.mean(inside)<.76 or min(outside)<13:
                    continue
                seeds.append(dict(shape=label,points=(poly+[x-pad,y-pad]).tolist(),box=rect,
                                  confidence=float(np.mean(inside)),evidence=dict(source="chromatic_edges",
                                  weakest=min(inside),contrast=min(outside),iou=overlap,threshold=threshold)))
        if seeds:
            best=max(seeds,key=lambda a:(a["confidence"],a["evidence"]["weakest"],a["evidence"]["iou"]))
            corroborated=sum(iou(s["box"],best["box"])>=.82 for s in seeds)
            if corroborated>=2:
                best["evidence"]["consistent_masks"]=corroborated
                options.append(best)
    return options[0] if len(options)==1 else None


def main():
    cv2.setNumThreads(1)
    old=baseline()
    suppressed=set(read("suppress-samples.json"))
    with closing(Queue(ROOT/"queue.db")) as q:
        results={r["frame_id"]:r for r in q.results(ROOT.name)}
    ids=[fid for fid,r in old.items() if r["reason"]=="face_geometry_unverified" and fid not in suppressed
         and results.get(fid,{}).get("status")!="passed"]
    first=set(read(ROOT/"selection.json"))
    expected={k for k,v in old.items() if v["reason"]=="face_geometry_unverified"}
    if not (expected & first) <= results.keys() or len(expected)!=1120:
        raise ValueError("first-stage RO geometry incomplete or changed")
    def scan(fid):
        f=old[fid]["frame"]
        im=checked_image(f)
        out={}
        for t in f["targets"]:
            if not t["usable"]:
                continue
            g=fit_boundary(im,t["box"])
            if g:
                g.update(frame_id=fid,raw_box=t["box"],raw_shape=t["shape"])
                out[t["target_id"]]=g
        return out
    d={}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for chunk in pool.map(scan,ids):
            d.update(chunk)
    atomic(Path("relocated.json"),d)
    print(len(ids),len({v["frame_id"] for v in d.values()}),len(d),
          Counter((g["raw_shape"],g["shape"]) for g in d.values()))


if __name__=="__main__":
    main()
