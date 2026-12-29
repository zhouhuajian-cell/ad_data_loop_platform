"""P1 source evidence. Keep original detections, masks and abstentions separate."""
import json
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import cv2
from tsr_p0_scan import atomic, digest, read
from tsr_p0_engine import checked_image, plain
from tsr_p1_sources import BASE,baseline,load_sources
from tsr_p1_geometry import propose
from tsr_p1_project import quad
from ro_shape_fit import fit


def blue_panel(image, box):
    x,y,r,b=box
    w,h=r-x,b-y
    if min(w,h)<24 or not .80<=w/h<=1.25:
        return None
    pad=max(8,round(.52*max(w,h)))
    if min(x,y,image.shape[1]-r,image.shape[0]-b)<pad:
        return None
    roi=image[y-pad:b+pad,x-pad:r+pad]
    B,G,R=cv2.split(roi.astype(np.int16))
    index=B-(.65*R+.35*G)
    opts=[]
    for cut in (12,20,35,58,80):
        blue=np.uint8((index>=cut) & (B>46))
        kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(3,3))
        closed=cv2.morphologyEx(blue,cv2.MORPH_CLOSE,kernel)
        for c in cv2.findContours(closed,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
            if cv2.contourArea(c)<.63*w*h:
                continue
            hull=cv2.convexHull(c)
            poly=cv2.approxPolyDP(hull,.035*cv2.arcLength(hull,True),True)
            p=quad(poly)
            if p is None:
                continue
            l,t,cw,ch=cv2.boundingRect(c)
            if min(l,t,roi.shape[1]-l-cw,roi.shape[0]-t-ch)<1:
                continue
            if not (.81<=cw/w<=1.55 and .81<=ch/h<=1.55):
                continue
            if max(abs(l+cw/2-pad-w/2)/w,abs(t+ch/2-pad-h/2)/h)>.16:
                continue
            mask=np.zeros_like(blue)
            cv2.fillConvexPoly(mask,p.astype(np.int32),1)
            area=mask.sum()
            if area<.64*w*h or (mask*blue).sum()/area<.34:
                continue
            ring=cv2.erode(mask,kernel,iterations=max(2,round(.07*min(cw,ch))))
            outer=mask-ring
            surround=cv2.dilate(mask,kernel,iterations=3)-mask
            support=float((outer*blue).sum()/max(1,outer.sum()))
            bleed=float((surround*blue).sum()/max(1,surround.sum()))
            contrast=float(index[outer>0].mean()-index[surround>0].mean())
            if support<.73 or bleed>.48 or contrast<12:
                continue
            # Corners, not a white triangular glyph, define a square panel.
            mapped=(p+[x-pad,y-pad]).tolist()
            opts.append(dict(shape="square",box=[l+x-pad,t+y-pad,l+x-pad+cw,t+y-pad+ch],points=mapped,
                        confidence=.60*support+.24*(1-bleed)+.16*min(contrast/55,1),
                        evidence=dict(source="blue_rim",support=support,bleed=bleed,contrast=contrast)))
    if not opts:
        return None
    best=max(opts,key=lambda e:e["confidence"])
    if len(opts)<2 and best["confidence"]<.86:
        return None
    return best


def classify(im, t):
    x,y,r,b=box=t["box"]
    if min(r-x,b-y)<24 or not .79<=(r-x)/(b-y)<=1.34:
        return None
    old=fit(im,box)
    g=propose(im,box)
    blue=blue_panel(im,box)
    roi=im[y:b,x:r]
    hsv=cv2.cvtColor(roi,cv2.COLOR_BGR2HSV)
    h,s,v=cv2.split(hsv)
    ratio=lambda x:float(x.mean())
    board=ratio((h>=90)&(h<=137)&(s>=55)&(v>35))
    red=ratio(((h<15)|(h>164))&(s>=50)&(v>40))
    yellow=ratio((h>17)&(h<=39)&(s>90)&(v>65))
    if blue and board>=.31:
        g=blue
    strong,loose=old["shape"],old["loose"]
    label=g["shape"] if g else loose
    if label=="triangle" and (board>.22 or red<.045):
        label="unknown"
    if label=="circle" and board>.38 and red<.06:
        # A blue outer board is not the disk sometimes recovered from its glyph.
        corners=[hsv[ys,xs,:] for ys in (slice(None,(b-y)//5),slice(-(b-y)//5,None))
                 for xs in (slice(None,(r-x)//5),slice(-(r-x)//5,None))]
        if np.mean([((c[:,:,0]>90)&(c[:,:,0]<137)&(c[:,:,1]>55)).mean() for c in corners])>.38:
            label="unknown"
    if label=="circle" and board<.09 and red<.035 and yellow<.05:
        label="unknown"
    if g and g["confidence"]<.82 and loose!=label:
        label="unknown"
    if not blue and strong not in ("unknown",label) and (not g or g["confidence"]<.9):
        label="unknown"
    if g and g["shape"]!=label:
        g=None
    if label=="unknown" and loose=="square" and board>.20:
        label=loose
    if label=="unknown":
        g=None
    return dict(label=label, geometry=g, strict=strong, loose=loose,
                red=red,blue=board,yellow=yellow,
                contrast=float(cv2.cvtColor(roi,cv2.COLOR_BGR2GRAY).std()))


def main():
    cv2.setNumThreads(1)
    cv2.ocl.setUseOpenCL(False)
    suppressed=set(read("suppress-samples.json"))
    baseline_map=baseline()
    frames=load_sources(Path("scan"))
    eligible=[]
    for f,state in frames:
        if f["sha256"] in suppressed or state=="small":
            continue
        if not any(min(t["box"][2]-t["box"][0],t["box"][3]-t["box"][1])>=24 for t in f["targets"]):
            continue
        eligible.append(f)
    def one(f):
        im=checked_image(f)
        rows={}
        for t in f["targets"]:
            record=classify(im,t)
            if record:
                record.update(old=t["shape"],frame_id=f["frame_id"])
                rows[t["target_id"]]=record
        return json.loads(json.dumps(rows,default=plain,allow_nan=False))
    path=Path("geometry-"+digest(Path(__file__).read_bytes())[:10])
    path.mkdir(exist_ok=True)
    output={}
    with ThreadPoolExecutor(max_workers=3) as ex:
        for offset in range(0,len(eligible),100):
            dest=path/("%05d.json"%offset)
            if not dest.exists():
                chunk={}
                for result in ex.map(one,eligible[offset:offset+100]):
                    chunk.update(result)
                atomic(dest,chunk)
            output.update(read(dest))
            if offset%500==0:print("geometry",offset,len(output),flush=True)
    atomic(Path("screen.json"),output)
    for event in ["face_geometry_unverified","ok","all"]:
        records=[r for r in output.values() if event=="all" or baseline_map.get(r["frame_id"],{}).get('reason')==event]
        print(event,len(records),Counter((r["old"],r["label"]) for r in records),sum(bool(r["geometry"]) for r in records))
        print("confirmed frames",len(set(r["frame_id"] for r in records if r["label"]!="unknown")))


if __name__=="__main__":
    main()
