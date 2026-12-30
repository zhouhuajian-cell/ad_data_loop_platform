"""Offline upright warning-triangle replacement. The original rim and camera geometry stay fixed."""
import hashlib

import cv2
import numpy as np


# Verified against the actual icons. CZ mandatory_turn_left_v3 is a warning triangle;
# its other namesakes are blue mandatory signs and are *not* interchangeable.
ASSETS = {
    "AT": {
        "Warning_Child": "AT/AT_gefahrenzeichen_12.png",
        "Warning_ConstructionSign": "AT/AT_gefahrenzeichen_9.png",
        "WARNING_TURNLEFT": "AT/AT_gefahrenzeichen_2b.png",
        "WARNING_TURNRIGHT": "AT/AT_gefahrenzeichen_2a.png",
    },
    "CZ": {
        "Warning_Child": "CZ/warning_children_v2.png",
        "Warning_ConstructionSign": "CZ/warning_roadwork_v2.png",
        "WARNING_TURNLEFT": "CZ/mandatory_turn_left_v3.png",
    },
}


def _order(points):
    try:
        tri = np.asarray(points, dtype=np.float32)
    except (TypeError, ValueError):
        return None
    if tri.shape != (3, 2) or not np.isfinite(tri).all():
        return None
    i = int(tri[:, 1].argmin())
    top = tri[i]
    left, right = sorted(np.delete(tri, i, axis=0), key=lambda p:p[0])
    width = right[0]-left[0]
    height = min(left[1], right[1])-top[1]
    if not (width > 0 and height > 0 and .65 < width/height < 1.8
            and .24 < (top[0]-left[0])/width < .76 and abs(left[1]-right[1]) < .27*width):
        return None
    return np.array([top,left,right], np.float32)


def _glyph(asset):
    """Reconstruct the enclosed print area, independent of transparent padding."""
    if asset.ndim != 3 or asset.shape[2]!=4 or asset.dtype!=np.uint8:
        return None
    if min(asset.shape[:2]) < 32:
        return None
    if max(asset.shape[:2]) > 768:
        scale=768/max(asset.shape[:2])
        asset=cv2.resize(asset,None,fx=scale,fy=scale,interpolation=cv2.INTER_AREA)
    b,g,r,a=cv2.split(asset)
    red=((r.astype('f')-np.maximum(g,b)>42)&(a>=150)).astype(np.uint8)
    rings,tree=cv2.findContours(red,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    if tree is None:
        return None
    holes=[c for i,c in enumerate(rings) if tree[0,i,3]>=0]
    if not holes:
        return None
    hole=max(holes,key=cv2.contourArea)
    area=cv2.contourArea(hole)
    if area<.08*a.size:
        return None
    try:
        hull,pts=cv2.minEnclosingTriangle(cv2.convexHull(hole))
    except cv2.error:
        return None
    if not hull>0 or area/hull<.91:
        return None
    tri=_order(pts.reshape(3,2))
    if tri is None:
        return None
    mask=cv2.drawContours(np.zeros_like(a),[hole],-1,1,-1)
    # The template supplies only ink coverage, never its red frame or white color.
    ink=np.clip((235.-np.maximum(np.maximum(b,g),r).astype("f"))/207.,0,1)
    ink*=mask*(a>150)*(1-red)
    if not .025<ink.sum()/area<.58:
        return None
    return tri,ink


def _inner(src,tri):
    """Sample red-to-white transitions along normals in barycentric coordinates."""
    b,g,r=cv2.split(src.astype("f"))
    chroma=(r-np.maximum(b,g))/(r+np.maximum(b,g)+24.)
    red=(chroma>.105)&(r>33)&(r-np.maximum(b,g)>12)
    h,w=red.shape
    y,x=np.mgrid[:h,:w].astype("f")
    pos=np.stack((x,y,np.ones_like(x))).reshape(3,-1)
    inv=np.linalg.inv(np.vstack((tri.T,np.ones(3,dtype='f'))))
    weights=(inv@pos).reshape(3,h,w)
    edge=[]
    for i in range(3):
        # Skip corners affected by rounding, perspective and touching signs.
        fractions=np.linspace(.20,.80,49,dtype="f")[:,None]
        base=tri[(i+1)%3]*fractions+tri[(i+2)%3]*(1-fractions)
        depth=np.arange(-.05,.235,.005,dtype="f")
        sample=base[None]+(tri[i]-base)[None]*depth[:,None,None]
        rates=cv2.remap(red.astype("f"),sample[:,:,0],sample[:,:,1],cv2.INTER_LINEAR).mean(1)
        strong=np.flatnonzero((rates>=.54)&(depth<.19))
        if not len(strong) or rates.max()<.70:
            return None
        k=strong[-1]
        if not .045<=depth[k]<=.185 or rates[-3:].mean()>.24:
            return None
        edge.append(float(depth[k]))
    if max(edge)-min(edge)>.075:
        return None
    edge=np.array(edge,dtype='f')
    radius=1.-edge.sum()
    dst=(edge@tri)[None,:]+radius*tri
    # Convert each edge's normalized separation into signed distances in pixels.
    margin=((weights-edge[:,None,None])/np.linalg.norm(inv[:,:2],axis=1)[:,None,None]).min(0)
    if (margin>1).sum()<130 or red[margin>1].mean()>.075:
        return None
    return dst,margin,red,chroma,edge


def render(image_bgr, points, asset_bgra, seed):
    """Return a new BGR frame, original full-triangle xyxy bounds and diagnostics, or None."""
    if not isinstance(image_bgr,np.ndarray) or not isinstance(asset_bgra,np.ndarray):
        return None
    if image_bgr.ndim!=3 or image_bgr.shape[2]!=3 or image_bgr.dtype!=np.uint8:
        return None
    tri=_order(points)
    if tri is None:
        return None
    h,w=image_bgr.shape[:2]
    x,y=np.floor(tri.min(0)).astype(int)
    r,b=np.ceil(tri.max(0)).astype(int)
    side=min(r-x,b-y)
    if min(x,y)<1 or r>=w or b>=h or side<36 or side>1024:
        return None
    src=image_bgr[y:b,x:r]
    measured=_inner(src,tri-np.array([x,y],dtype="f"))
    glyph=_glyph(asset_bgra)
    if measured is None or glyph is None:
        return None
    dst,margin,red,chroma,edge=measured
    ref,ink=glyph
    # Sample subpixels around pixel centers, then integrate onto the sensor grid.
    scale=4
    matrix=cv2.getAffineTransform(ref,dst.astype("f"))*scale
    matrix[:,2]+=(scale-1)*.5
    warped=cv2.warpAffine(ink,matrix,((r-x)*scale,(b-y)*scale),flags=cv2.INTER_LINEAR)
    coverage=cv2.resize(warped,(r-x,b-y),interpolation=cv2.INTER_AREA)
    interior=(margin>=1)&~red
    if interior.sum()<130 or coverage.sum()<8:
        return None
    original=src.astype("f")
    gray=cv2.cvtColor(original,cv2.COLOR_BGR2GRAY)
    black,white=np.percentile(gray[interior],[6,77])
    if white-black<32 or white<60:
        return None
    # Fit a low-frequency reflectance field only to bright blank paper. In
    # particular no residual from the old dark symbol enters the new pattern.
    clean=interior&(gray>=white-.17*(white-black))
    if clean.sum()<65:
        return None
    sig=max(3.,side*.115)
    def smooth(z):
        return cv2.GaussianBlur(z,(0,0),sig,borderType=cv2.BORDER_CONSTANT)
    weights=clean.astype('f')
    mass=smooth(weights)
    light=smooth(original*weights[:,:,None])/np.maximum(mass[:,:,None],1e-6)
    base=np.median(original[clean],axis=0)
    light=np.clip(light,base-32,base+32)
    light[mass<.01]=base
    # Estimate sensor noise on the non-inked material, avoiding glyph boundaries.
    high=gray-cv2.GaussianBlur(gray,(3,3),.8)
    quiet=cv2.erode(weights,np.ones((3,3),np.uint8))>0
    sigma=np.clip(1.5*np.median(np.abs(high[quiet if quiet.sum()>20 else clean])),.9,4.5)
    rng=np.random.default_rng(int(hashlib.sha256(str(seed).encode()).hexdigest()[:16],16))
    grain=rng.normal(0,sigma,gray.shape).astype("f")
    grain+=cv2.GaussianBlur(rng.normal(0,sigma,gray.shape).astype("f"),(0,0),.8)
    # Adapt the print edge width to the transition measured in the real sign.
    gx=cv2.Sobel(gray,cv2.CV_32F,1,0)/8
    gy=cv2.Sobel(gray,cv2.CV_32F,0,1)/8
    contrast=white-black
    slope=np.percentile(np.hypot(gx,gy)[interior],95)
    blur=float(np.clip(.32*contrast/max(1,slope),.48,1.20))
    coverage=cv2.GaussianBlur(coverage,(0,0),blur)
    ink_level=float(np.clip(black/white,.07,.48))
    face=light*(1.-coverage[:,:,None]*(1.-ink_level))
    face+=grain[:,:,None]+rng.normal(0,.35*sigma,original.shape).astype('f')
    # JPEG red bleed can tint the old symbol. Protect the strong connected rim
    # but do not use redness as a blanket veto inside the measured white face.
    rim=red & (margin<=0) & (margin>=-.08*side)
    if rim.sum()<24:
        return None
    paint=np.clip(np.median(chroma[rim])*.84,.16,.62)
    if ((chroma>paint)&(margin>1.5)).sum()>.035*interior.sum():
        return None
    alpha=np.clip(margin+1.,0,1)
    alpha[(margin<.55)&(chroma>=paint)]=0
    alpha[(margin<0)&red]=0
    alpha[chroma>=max(.38,paint)]=0
    result=image_bgr.copy()
    result[y:b,x:r]=np.rint(original+(face-original)*alpha[:,:,None]).clip(0,255).astype(np.uint8)
    return result,[int(v) for v in (x,y,r,b)],dict(method="v3.2-triangle",edge=edge.tolist(),
        blur=blur,noise=float(sigma),black=float(black),white=float(white),
        visible_ink_px=float(coverage[interior].sum()))
