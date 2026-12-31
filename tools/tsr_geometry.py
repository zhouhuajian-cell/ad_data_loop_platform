"""Sign polygons and conservative, image-supported review crops for old V2 hits."""
import math
import re


def bounds(attrs, width=None, height=None):
    indices=sorted({m[1] for k in attrs if (m:=re.fullmatch(r"edgePts(\d+)[XY]", k))})
    if len(indices)<2:
        raise ValueError("missing sign geometry")
    points=[(float(attrs["edgePts"+i+"X"]),float(attrs["edgePts"+i+"Y"])) for i in indices]
    if not all(math.isfinite(v) for pt in points for v in pt):
        raise ValueError("non-finite sign geometry")
    xs,ys=zip(*points)
    x,y,u,v=min(xs),min(ys),max(xs),max(ys)
    if width is not None:
        x,u=max(0,x),min(width,u)
    if height is not None:
        y,v=max(0,y),min(height,v)
    if x>=u or y>=v:
        raise ValueError("empty sign geometry")
    return [x,y,u,v]


def review_box(image,hit):
    """Recover an upright red triangle only if both edges and base are visible."""
    x,y,u,v=map(int,hit["box"])
    w,h=u-x,v-y
    if hit.get("tsr_class")!="warning" or h<18 or not .38<=w/h<=.80:
        return hit["box"]
    import numpy as np
    import cv2
    left=max(0,x-int(1.65*w))
    patch=np.array(image.crop((left,y,min(image.width,u+int(.25*w)),v)))
    hsv=cv2.cvtColor(patch,cv2.COLOR_RGB2HSV)
    mask=((hsv[:,:,0]<14)|(hsv[:,:,0]>165))&(hsv[:,:,1]>65)&(hsv[:,:,2]>55)
    mask=cv2.morphologyEx(mask.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    count,parts,stats,_=cv2.connectedComponentsWithStats(mask)
    for j in range(1,count):
        l,t,bw,bh,area=map(int,stats[j])
        if not (.86<=bw/h<=1.42 and bh>=.78*h and .08<area/(bw*bh)<.62):
            continue
        mid=left+l+bw/2
        if abs(x-mid)>.16*h or abs(u-left-l-bw)>.17*h:
            continue
        ys,xs=np.where(parts==j)
        top=xs[ys<t+.22*bh]
        bottom=xs[ys>=t+.76*bh]
        if not len(top) or not len(bottom):
            continue
        if (top.max()-top.min()>.5*bw or abs(top.mean()-(l+bw/2))>.13*bw
                or bottom.max()-bottom.min()<.80*bw):
            continue
        pad=max(1,round(.025*h))
        return [max(0,left+l-pad),y,min(image.width,max(u,left+l+bw+pad)),v]
    return hit["box"]
