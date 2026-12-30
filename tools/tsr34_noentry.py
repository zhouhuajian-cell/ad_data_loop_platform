"""Whole-face no-entry rendering. The previous white aperture is never a blend boundary."""
import numpy as np
import cv2
from tsr32_circle import geometry

def paint(src,box,template,seed,finish=None):
    fit=geometry(src,box)
    if fit is None:return None
    x,y,inner,rr,region,red,protect=fit
    # Recover the physical outer edge from the red ring, independently of its inner lip.
    contours,_=cv2.findContours(red.astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    candidates=[c for c in contours if len(c)>12 and cv2.pointPolygonTest(c,(x,y),False)>0]
    if not candidates:return None
    c=max(candidates,key=cv2.contourArea)
    (cx,cy),(a,b),angle=cv2.fitEllipse(c)
    size=min(box[2]-box[0],box[3]-box[1])
    if not (.78*size<a<=b<1.24*size and a/b>.84 and np.hypot(cx-x,cy-y)<.065*size):return None
    yy,xx=np.mgrid[:src.shape[0],:src.shape[1]]
    t=np.deg2rad(angle)
    X,Y=(xx-cx)*2/a,(yy-cy)*2/b
    rho=np.hypot(((xx-cx)*np.cos(t)+(yy-cy)*np.sin(t))*2/a,
                 ((yy-cy)*np.cos(t)-(xx-cx)*np.sin(t))*2/b)
    if red[(rho>.90)&(rho<.97)].mean()<.77:return None
    # Interior replacement is opaque over the former ring, feathered only near the exterior.
    rim=red&(rho>.835)&(rho<.96)
    if rim.sum()<40:return None
    orig=src.astype('f')
    med=np.median(orig[rim],axis=0)
    keep=rim&(np.max(abs(orig-med),axis=2)<32)
    if keep.sum()<35:return None
    basis=np.stack([X,Y,np.ones_like(X)],axis=2)
    coef=np.linalg.lstsq(basis[keep],orig[keep],rcond=None)[0]
    shade=np.clip(basis@coef,med-24,med+24)
    # Use a single scale for the template, even on tilted faces.
    alpha=template[:,:,3]
    ys,xs=np.where(alpha>160)
    ink=template[:,:,:3].min(2).astype('f')
    ink=np.clip((ink-55)/190,0,1)*(alpha/255.)
    scale=(a+1)/(np.ptp(xs)+1)
    matrix=np.float32([[scale,0,cx-scale*(xs.max()+xs.min())*.5],
                       [0,scale,cy-scale*(ys.max()+ys.min())*.5]])
    matrix*=3
    matrix[:,2]+=1
    mask=cv2.warpAffine(ink,matrix,(src.shape[1]*3,src.shape[0]*3))
    mask=cv2.resize(mask,(src.shape[1],src.shape[0]),interpolation=cv2.INTER_AREA)
    if mask[rho<.08].mean()<.95 or mask[rho>.96].max()>.25:return None
    white=np.percentile(orig[(rho<.68)&~red],78,axis=0)
    if white.mean()<med.mean()+24:return None
    bar=cv2.GaussianBlur(mask,(0,0),min(1.12,.48+a*.002))
    face=shade+(white-med)*bar[:,:,None]
    rng=np.random.default_rng(seed)
    err=orig[keep]-shade[keep]
    grain=np.clip(np.median(abs(err)),1.1,4.2)
    face+=rng.normal(0,grain,(*rho.shape,1))
    profile={}
    if finish is not None:
        face,profile=finish(orig,shade,white,med,mask,keep,rho,red,a,rng)
    blend=np.clip((.98-rho)/.048,0,1)
    blend=blend**2*(3-2*blend)
    # At the ends of the white bar the boundary is still inside the red disk.
    out=np.clip(np.rint(orig+(face-orig)*blend[:,:,None]),0,255).astype('uint8')
    assert np.array_equal(out[rho>=.98],src[rho>=.98])
    band=(abs(rr-inner)<max(2,.03*a))&(rho<.925)&(abs(Y)>.29)
    if band.sum()<15:return None
    def seam(im):
        residual=abs(im.astype(float)-shade).mean(2)
        return float(np.percentile(residual[band],95))
    return out,dict(axes=[a,b],scale=scale,center=[cx,cy],delta95=seam(out),**profile),seam
