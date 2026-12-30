"""V3.1 geometry-preserving replacement for upright circular prohibitory panels."""
from pathlib import Path
import cv2
import numpy as np
from tsr_v3_weather import weather


def ellipse(src, box):
    x,y,u,v=box
    h,w=src.shape[:2]
    cy,cx=(y+v)/2,(x+u)/2
    hsv=cv2.cvtColor(src,cv2.COLOR_BGR2HSV)
    hue,sat,val=cv2.split(hsv)
    red=(((hue<=13)|(hue>=164)) & (sat>=45) & (val>=32)).astype('uint8')
    red=cv2.morphologyEx(red,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    fits=[]
    for cnt in cv2.findContours(red,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)[0]:
        if len(cnt)<28:continue
        (a,b),(d,e),theta=cv2.fitEllipse(cnt)
        if not (.70<d/e<=1.01 and .78<d/min(u-x,v-y)<1.15 and .78<e/max(u-x,v-y)<1.15):continue
        if np.hypot(a-cx,b-cy)>.09*min(d,e):continue
        if not .82<cv2.contourArea(cnt)/(.25*np.pi*d*e)<1.1:continue
        # Symmetric stretch preserves the sign's upright orientation even at axis swaps.
        angle=np.deg2rad(theta)
        c,s=np.cos(angle),np.sin(angle)
        R=np.array([[c,-s],[s,c]])
        A=R@np.diag([2/d,2/e])@R.T
        Y,X=np.mgrid[:h,:w]
        xx=A[0,0]*(X-a)+A[0,1]*(Y-b)
        yy=A[1,0]*(X-a)+A[1,1]*(Y-b)
        rho=np.hypot(xx,yy)
        ring=(rho>.83)&(rho<.95)
        if red[ring].mean()<.70:continue
        # Estimate first continuous band of red paint around the face.
        radii=np.arange(.54,.92,.02)
        hist=np.array([red[np.abs(rho-r)<.022].mean() for r in radii])
        probable=radii[(hist>.58)&(radii>=.59)]
        edge=float(probable[0]) if len(probable) else .77
        if not .6<=edge<=.88 or red[rho<.60].mean()>.44:continue
        fits.append((xx,yy,rho,edge,d,red))
    return fits[0] if len(fits)==1 else None


def panel(original, template, box, seed):
    x,y,u,v=box
    left,top=max(0,x-10),max(0,y-10)
    roi=np.s_[top:v+10,left:u+10]
    src=original[roi]
    fit=ellipse(src,(x-left,y-top,u-left,v-top))
    if fit is None:return None
    xx,yy,rho,edge,diameter,red=fit
    rng=np.random.default_rng(int(seed[:16],16))
    # Locate the template's actual printed ring, excluding transparent margins.
    b,g,r,alpha=cv2.split(template)
    ink=(r.astype("f")-np.maximum(b,g)>38)&(alpha>160)
    ys,xs=np.where(ink)
    if not len(xs):return None
    h,w=ink.shape
    Y,X=np.mgrid[:h,:w]
    tr=np.hypot((X-(xs.min()+xs.max())/2)/max(1,np.ptp(xs)*.5),(Y-(ys.min()+ys.max())/2)/max(1,np.ptp(ys)*.5))
    inner=next((a for a in np.arange(.56,.96,.01) if np.mean(ink[np.abs(tr-a)<.013])>.70),.75)
    if np.mean(ink[tr<.6])>.50:inner=.78
    # Match the inner face radius. Remap at native resolution with filtered edges.
    ratio=np.clip(inner/edge,.76,1.35)
    mx=((xs.min()+xs.max())/2+xx*ratio*np.ptp(xs)*.5).astype("f")
    my=((ys.min()+ys.max())/2+yy*ratio*np.ptp(ys)*.5).astype("f")
    tpl=cv2.remap(template,mx,my,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    g0=cv2.cvtColor(src,cv2.COLOR_BGR2GRAY).astype("f")
    t=tpl[:,:,:3].astype("f")
    neutral=(rho<edge*.94)&(red==0)
    ring=(rho>.82)&(rho<.95)&(red>0)
    if neutral.sum()<120 or ring.sum()<50:return None
    # Real white balance and printed-red color, estimated away from the old glyph.
    bright=neutral&(g0>=np.percentile(g0[neutral],65))
    white=np.median(src[bright],axis=0).astype("f")
    pigment=np.median(src[ring],axis=0).astype("f")
    black=np.minimum(white*.32,np.maximum(13,white*.105+np.percentile(g0[neutral],5)*.085))
    red_mix=np.clip((t[:,:,2]-np.maximum(t[:,:,0],t[:,:,1]))/145.,0,1)
    white_mix=np.clip((t.mean(2)-22)/213.,0,1)
    inked=black+(white-black)*white_mix[:,:,None]
    inked=inked*(1-red_mix[:,:,None])+pigment*red_mix[:,:,None]
    # Low-frequency light field from bright pixels, without copying original glyph shapes.
    yy0,xx0=np.where(bright)
    basis=np.stack([xx[bright],yy[bright],np.ones(len(xx0))],axis=1)
    slopes=np.linalg.lstsq(basis,g0[bright],rcond=None)[0][:2].clip(-19,19)
    fine=np.clip(cv2.resize(rng.standard_normal((6,6)).astype("f"),src.shape[1::-1],interpolation=cv2.INTER_CUBIC),-2,2)
    shade=(xx*slopes[0]+yy*slopes[1]+2.5*fine).astype("f")
    inked+=shade[:,:,None]
    # Scattered dirt in plain paint. Never scatter dirt across digits or red/black strokes.
    guard=cv2.erode(((white_mix>.88)&(red_mix<.1)).astype("uint8"),np.ones((3,3),np.uint8))
    spots=rng.standard_normal((max(16,int(diameter*.72)),)*2).astype("f")
    grit=np.clip(cv2.resize(spots,src.shape[1::-1],interpolation=cv2.INTER_CUBIC)-1.0,0,1)
    inked-=(guard*grit)[:,:,None]*np.array([35,30,24],dtype="f")
    sig=float(np.clip(.46+diameter/270.,.52,1.25))
    blur=cv2.GaussianBlur(inked,(0,0),sig)
    # Camera sharpening and grain. Preserve the mounting hardware outside the inner edge.
    sharpen=blur+.32*(blur-cv2.GaussianBlur(blur,(0,0),1.25))
    hp=g0-cv2.GaussianBlur(g0,(3,3),.85)
    noise=float(np.clip(np.median(np.abs(hp[bright]))*1.5,1.4,6.5))
    sharpen+=rng.normal(0,noise,rho.shape)[:,:,None]
    # Repaint only the face and a narrow transition into the old red ring.
    feather=max(.022,2/diameter)
    weight=np.clip((min(.95,edge+.075)-rho)/feather,0,1)
    sharpen[rho>edge+.018]=pigment
    out=original.copy()
    out[roi]=np.clip(np.rint(src+(sharpen-src)*weight[:,:,None]),0,255).astype(np.uint8)
    return out,dict(method="retain_rim",inner=round(edge,3),sigma=round(sig,3),noise=round(noise,3))
