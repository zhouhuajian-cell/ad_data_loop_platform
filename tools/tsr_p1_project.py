"""Evidence-based square, triangular and elliptical TSR material projection."""
import cv2
import numpy as np
import math


def quad(pts):
    p=np.float32(pts).reshape(-1,2)
    if len(p)!=4 or not np.isfinite(p).all():
        return None
    s=p.sum(axis=1)
    d=p[:,0]-p[:,1]
    order=[s.argmin(),d.argmax(),s.argmax(),d.argmin()]
    if len(set(order))<4:
        return None
    q=p[order]
    if not cv2.isContourConvex(q):
        return None
    edges=np.roll(q,-1,axis=0)-q
    length=np.linalg.norm(edges,axis=1)
    if length.min()<18 or np.max(length/np.roll(length,2))>1.20:
        return None
    unit=edges/length[:,None]
    if max(abs(unit[0,1]),abs(unit[2,1]),abs(unit[1,0]),abs(unit[3,0]))>.25:
        return None
    if np.max(np.abs((unit*np.roll(unit,1,axis=0)).sum(axis=1)))>.26:
        return None
    return q


def polygon(pts, label):
    pts=np.float32(pts).reshape(-1,2)
    if not np.isfinite(pts).all() or len(pts)<3:
        return None
    if label=="circle":
        if len(pts)<5:
            return None
        center,(a,b),angle=cv2.fitEllipse(pts)
        if min(a,b)<20 or max(a,b)/min(a,b)>1.20:
            return None
        # Symmetric square root of the fitted quadratic form keeps the artwork upright.
        alpha=math.radians(angle)
        rot=np.array([[math.cos(alpha),-math.sin(alpha)],[math.sin(alpha),math.cos(alpha)]])
        axes=rot @ np.diag([a/2,b/2]) @ rot.T
        return np.float32(np.array([[-1,-1],[1,-1],[1,1],[-1,1]])@axes+center)
    n=4 if label=="square" else 3
    if len(pts)!=n:
        hull=cv2.convexHull(pts)
        for frac in (.018,.03,.045,.06):
            pts=cv2.approxPolyDP(hull,frac*cv2.arcLength(hull,True),True).reshape(-1,2)
            if len(pts)==n:
                break
    if len(pts)!=n:
        return None
    if label=="square":
        return quad(pts)
    rows=sorted(pts,key=lambda p:p[1])
    up=rows[1][1]-rows[0][1]>rows[2][1]-rows[1][1]
    tip=rows[0] if up else rows[2]
    left,right=sorted(rows[1:] if up else rows[:2],key=lambda p:p[0])
    width=right[0]-left[0]
    if (width < 19 or abs(left[1]-right[1])>.20*width or
            abs(tip[0]-(left[0]+right[0])*.5)>.16*width):
        return None
    return np.float32([tip,left,right])


def photometric(im, art, alpha, ref_mask, variant):
    """Robust exposure match before blending; no post-hoc clipping to the detector box."""
    old=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype(np.float32)
    gray=cv2.cvtColor(art,cv2.COLOR_BGR2GRAY)
    center=(alpha>.92)&ref_mask
    bg=old[(alpha<.02)&(~ref_mask)]
    if center.sum()<80 or bg.size<20:
        return None
    reference=old[center]
    src=gray[center]
    # Avoid pulling text contrast down to a nearly uniform reference.
    span=np.percentile(src,95)-np.percentile(src,5)
    dynamic=np.percentile(reference,95)-np.percentile(reference,5)
    if span<20 or dynamic<12:
        return None
    gain=np.clip(dynamic/span,.63,1.10)
    pivot=float(src.mean())
    strength=.3 if not variant else .52
    desired=float(reference.mean()+np.clip(strength*(np.median(bg)-reference.mean()),-30,30))
    signal=(art-pivot)*gain+np.clip(desired,pivot-76,pivot+65)
    signal=np.clip(signal,0,255)
    # Low-frequency directional shading and bounded horizontal/vertical gradients.
    y,x=np.mgrid[0:old.shape[0],0:old.shape[1]]
    xx=x/(old.shape[1]-1)-.5
    yy=y/(old.shape[0]-1)-.5
    design=np.stack([xx,yy,np.ones_like(xx)],axis=-1)
    fit=np.linalg.lstsq(design[center],reference,rcond=None)[0]
    shade=np.clip(fit[0]*xx+fit[1]*yy,-14,14)*.45
    signal=np.clip(signal+shade[:,:,None],0,255)
    alpha=alpha[:,:,None]
    final=np.rint(im.astype(np.float32)*(1-alpha)+signal*alpha).clip(0,255).astype(np.uint8)
    return final


def project(image, target, geom, asset, direction=None, variant=0):
    """Return full frame and evidence in the shared render_sign contract."""
    from tsr_shape_guard import footprint_guard
    def reject(why):
        return image,dict(ok=False,reason=why)
    label=target["shape"]
    if (geom is None or geom.get("shape")!=label or label not in ("circle","square","triangle")
            or not 0<=geom["confidence"]<=1):
        return reject("invalid_geometry")
    outline=np.float32(geom["points"]).reshape(-1,2)
    p=polygon(outline,label)
    if p is None:
        return reject("perspective_unstable")
    if label!="circle" and not cv2.isContourConvex(outline):
        return reject("nonconvex_outline")
    x,y,r,b=target["box"]
    size=min(r-x,b-y)
    if size<24 or not .79<=(r-x)/(b-y)<=1.34:
        return reject("source_geometry")
    if label=="triangle" and ("up" if p[0,1]<p[1,1] else "down")!=direction:
        return reject("triangle_orientation_mismatch")
    if asset is None or asset.ndim!=3 or asset.shape[2]!=4:
        return reject("no_alpha")
    sy,sx=np.where(asset[:,:,3]>10)
    if not len(sx):
        return reject("invalid_alpha")
    tpl=asset[sy.min():sy.max()+1,sx.min():sx.max()+1]
    th,tw=tpl.shape[:2]
    if abs(math.log(tw/th * (b-y)/(r-x)))>.30:
        return reject("asset_aspect")
    area=abs(cv2.contourArea(p))
    if not (.61*(.50 if label=="triangle" else 1.)*(r-x)*(b-y)<=area<=1.35*(r-x)*(b-y)):
        return reject("geometry_area")
    # Only extend by the contour antialiasing margin. No fallback to the detector rectangle.
    grow=max(1.0,min(2.3,size*.042))
    center=p.mean(0)
    dst=center+(p-center)*(1+2*grow/size)
    H,W=image.shape[:2]
    x0,y0=(np.floor(dst.min(0))-4).astype(int)
    x1,y1=(np.ceil(dst.max(0))+5).astype(int)
    if x0<0 or y0<0 or x1>W or y1>H:
        return reject("clipped")
    wh=(int(x1-x0),int(y1-y0))
    patch=image[y0:y1,x0:x1]
    dst=np.float32((dst-[x0,y0])*2+.5)
    src=np.float32([[0,0],[tw-1,0],[tw-1,th-1],[0,th-1]])
    if label=="triangle":
        top,bottom=(0,th-1) if direction=="up" else (th-1,0)
        src=np.float32([[(tw-1)/2,top],[0,bottom],[tw-1,bottom]])
        warp=cv2.warpAffine
        matrix=cv2.getAffineTransform(src,dst)
    else:
        warp=cv2.warpPerspective
        matrix=cv2.getPerspectiveTransform(src,dst)
    alpha=tpl[:,:,3:4].astype(np.float32)/255.
    rgba=np.concatenate([tpl[:,:,:3].astype(np.float32)*alpha,alpha],axis=2)
    scaled=warp(rgba,matrix,(wh[0]*2,wh[1]*2),flags=cv2.INTER_LINEAR)
    scaled=cv2.resize(scaled,wh,interpolation=cv2.INTER_AREA)
    sigma=.48 if not variant else .68
    scaled=cv2.GaussianBlur(scaled,(5,5),sigma)
    a=scaled[:,:,3]
    art=scaled[:,:,:3]/np.maximum(a[:,:,None],.0001)
    mask=np.uint8(a>=.53)
    if not mask.any():
        return reject("empty_projection")
    l,t,w,h=cv2.boundingRect(mask)
    bb=[int(x0+l),int(y0+t),int(x0+l+w),int(y0+t+h)]
    why=footprint_guard(target["box"],bb,label)
    if why:
        return reject(why)
    origin=np.zeros_like(mask)
    contour=np.rint(np.float32(geom["points"])-[x0,y0]).astype(np.int32)
    cv2.fillConvexPoly(origin,cv2.convexHull(contour),1)
    fraction=float(np.count_nonzero(origin & mask)/max(1,origin.sum()))
    iou=float((origin & mask).sum()/max(1,(origin|mask).sum()))
    if fraction<.95 or iou<.72:
        return reject("outline_coverage")
    output=photometric(patch,art,a,origin.astype(bool),variant)
    if output is None:
        return reject("low_contrast")
    changed=cv2.absdiff(output,patch).max(axis=2)>12
    if np.count_nonzero(changed&mask.astype(bool))<.12*mask.sum():
        return reject("insufficient_change")
    result=image.copy()
    result[y0:y1,x0:x1]=output
    return result,dict(ok=True,renderer="TSR P1 contour-1",bbox=bb,
                       blend_bbox=[int(x0),int(y0),int(x1),int(y1)],
                       mask_iou=iou,coverage=fraction,face_hull=contour.tolist())
