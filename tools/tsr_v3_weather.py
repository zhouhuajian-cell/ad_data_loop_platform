"""Sign-surface weathering in scene coordinates, applied before JPEG encoding."""
import hashlib
import cv2
import numpy as np


def _field(rng, shape, spacing):
    h,w=shape
    a=rng.standard_normal((max(2,round(h/spacing)),max(2,round(w/spacing)))).astype("f")
    return cv2.resize(a,(w,h),interpolation=cv2.INTER_CUBIC)


def _edge(gray):
    gx=cv2.Sobel(gray,cv2.CV_32F,1,0)
    gy=cv2.Sobel(gray,cv2.CV_32F,0,1)
    return cv2.magnitude(gx,gy)


def weather(original, rendered, mask, box, seed, strength=1.0):
    """Transfer illumination, not source graphics. Protect text and prohibition strokes."""
    if original.shape!=rendered.shape or original.dtype!=np.uint8 or rendered.dtype!=np.uint8:
        raise ValueError("unaligned frames")
    if mask.shape!=original.shape[:2] or mask.dtype!=np.uint8 or not 0<=strength<=1.4:
        raise ValueError("invalid mask or strength")
    x,y,r,b=map(int,box)
    if min(x,y)<0 or r>mask.shape[1] or b>mask.shape[0] or min(r-x,b-y)<32:
        raise ValueError("unsafe geometry")
    if strength==0:return rendered.copy(),dict(strength=0)
    roi=np.s_[max(0,y-5):b+5,max(0,x-5):r+5]
    face=(mask[roi]>127).astype(np.uint8)
    side=min(r-x,b-y)
    dist=cv2.distanceTransform(face,cv2.DIST_L2,5)
    core=dist>max(2,.04*side)
    if core.sum()<.2*side**2:raise ValueError("empty face")
    src=original[roi].astype("f")
    base=rendered[roi].astype("f")
    lum=cv2.cvtColor(src,cv2.COLOR_BGR2GRAY)
    grey=cv2.cvtColor(base,cv2.COLOR_BGR2GRAY)
    rng=np.random.default_rng(int(hashlib.sha256(str(seed).encode()).hexdigest()[:16],16))
    sh=face.shape
    # Estimate the local camera pedestal, haze and reflectance from robust quantiles.
    lo,white=np.percentile(lum[core],[7,93])
    src_grad=_edge(lum)
    quiet=core & (src_grad<=np.percentile(src_grad[core],35))
    hp=lum-cv2.GaussianBlur(lum,(3,3),.85)
    noise=float(np.clip(1.48*np.median(np.abs(hp[quiet])),1.1,6.))
    exposure=float(np.clip((lum[core].mean()-grey[core].mean())*.48,-24,24))
    low=cv2.GaussianBlur(lum,(0,0),max(side*.24,4))
    shade=np.clip((low-np.mean(low[core]))*.28,-10,10)
    red=(base[:,:,2]-np.maximum(base[:,:,0],base[:,:,1]))>24
    black=grey<np.percentile(grey[core],5)+14
    stroke=cv2.dilate(((_edge(grey)>85)|black|red).astype("uint8"),np.ones((3,3),np.uint8))
    interior=np.clip(dist/(side*.08),0,1)
    free=(1-stroke)*interior
    patina=np.clip(_field(rng,sh,side*.19)*.55+_field(rng,sh,side*.047)*.28,-1.6,1.6)
    # Heterogeneous fading and fine, discontinuous dust. No source symbol transfer.
    haze=np.clip((170-(white-lo))/250,0,.16)
    fade=np.clip(.085+haze+.04*patina,0,.26)*strength
    saturation=(base-grey[:,:,None])
    out=base-saturation*fade[:,:,None]
    out+=((np.median(grey[core])-grey)*haze*.6+shade+exposure)[:,:,None]*strength
    dust=np.clip((_field(rng,sh,max(1.1,side*.012))-1.06)*.75,0,1)
    runoff=cv2.GaussianBlur(_field(rng,sh,2),(0,0),.65,sigmaY=max(2,side*.055))
    grime=(5.0+patina*5+runoff*9+dust*36)*free
    out-=strength*grime[:,:,None]*np.array([1.1,1.,.85],dtype="f")
    # Simulate small scuffs on the outer paint only. Leave the red diagonal intact.
    rim=(dist>0)&(dist<max(2,side*.035))
    wear=np.clip((_field(rng,sh,max(1.4,side*.018))-.34)*.45,0,.64)*rim*strength
    metal=np.clip(np.median(lum[core])+14,80,205)
    out=out*(1-wear[:,:,None])+metal*wear[:,:,None]
    # Estimate blur from the target's contrast-normalized edge slopes, not its label.
    ratio=np.percentile(src_grad[core],94)/max(35.,white-lo)
    sigma=float(np.clip(1.23-.34*ratio,.38,1.18))*strength
    blurred=cv2.GaussianBlur(out,(0,0),max(.1,sigma))
    out+=((blurred-out)*(1-.20*stroke[:,:,None]))
    grain=rng.normal(0,noise,sh).astype("f")
    out+=strength*(grain[:,:,None]+rng.normal(0,.42*noise,base.shape))
    # Preserve surrounding background and allow subpixel edge blending only.
    edge=np.clip(dist,0,1)
    result=rendered.copy()
    result[roi]=np.clip(np.rint(base+(out-base)*edge[:,:,None]),0,255).astype("uint8")
    return result,dict(noise=round(noise,3),sigma=round(sigma,3),strength=strength,
                       exposure=round(exposure,2),fade=float(fade[core].mean()),
                       mean_change=float(np.abs(result[roi].astype("f")-base)[core].mean()))
