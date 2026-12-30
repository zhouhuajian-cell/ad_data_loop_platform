"""Photometric finish for the frozen V3.4 no-entry geometry."""
import cv2
import numpy as np

def finish(src,shade,white,med,mask,keep,rho,red,diam,rng,mode="split"):
    def blur(z,s):
        return cv2.GaussianBlur(z,(0,0),float(s))
    def gray(z):
        return cv2.cvtColor(z.astype("f"),cv2.COLOR_BGR2GRAY)
    y=gray(src)
    residual=src-shade
    # Recover local lighting using paper and red paint separately. Dark ink,
    # the old border and printed numerals cannot enter the texture samples.
    bright=(rho<.66)&~red&(abs(y-gray(white.reshape(1,1,3))[0,0])<21)
    valid=keep|bright
    evidence=np.where(keep[:,:,None],residual,src-white)
    weight=valid.astype(float)
    low=max(3.,diam*.095)
    light=blur(evidence.clip(-18,18)*weight[:,:,None],low)/np.maximum(.08,blur(weight,low)[:,:,None])
    # Estimate camera response from the observed inner red/white transitions.
    dx=cv2.Sobel(y,cv2.CV_32F,1,0)/8
    dy=cv2.Sobel(y,cv2.CV_32F,0,1)/8
    trans=(rho>.60)&(rho<.89)&(cv2.morphologyEx(red.astype('uint8'),cv2.MORPH_GRADIENT,np.ones((3,3),'uint8'))>0)
    contrast=max(30.,float(np.mean(white-med)))
    slope=float(np.percentile(np.hypot(dx,dy)[trans],70)) if trans.any() else contrast*.4
    sigma=float(np.clip(np.sqrt(max(.12,(.37*contrast/max(slope,1))**2-.38)),.48,min(1.85,diam*.022)))
    # The JPEG chroma transition is wider than the luminance edge.
    chroma=(src[:,:,2]-.5*(src[:,:,0]+src[:,:,1])).astype("f")
    cg=np.hypot(cv2.Sobel(chroma,5,1,0)/8,cv2.Sobel(chroma,5,0,1)/8)
    width=.37*abs(float(np.median(chroma[keep])))/max(1.,float(np.percentile(cg[trans],70))) if trans.any() else .85
    luminance=sigma
    sigma=float(np.clip(.42*sigma+.58*width,.54,min(2.,.023*diam)))
    if mode=="luma":sigma=luminance
    bar=blur(mask,sigma)
    if mode=="split":
        # Limit the luma spread to less than one-sixth of the white stripe.
        luma_sigma=float(np.clip(.72*luminance+.28*sigma,.48,min(1.35,diam*.021)))
        luma_bar=blur(mask,luma_sigma)
    else:
        luma_sigma=sigma
        luma_bar=bar
    # Reconstruct the paint spectrum using robust residuals of the source ring.
    # Spatially correlated wear stays in the material coordinates, never the shape.
    lum=gray(residual-light)
    hp=y-blur(y,.85)
    fine=float(np.clip(np.median(abs(hp[keep]))*1.48,1,6))
    spread=float(np.clip(np.percentile(abs(lum[keep]),80),2,14))
    def field(s):
        z=blur(rng.standard_normal(y.shape),s)
        return (z-z[keep].mean())/max(z[keep].std(),1e-6)
    broad=field(max(1.8,diam*.046))
    mid=field(max(.8,diam*.009))
    flecks=field(max(.46,sigma*.62))
    wear=np.clip(broad*.46+mid*.54,-2,2)*spread
    # Flaked or faded patches are bounded by the upper tail of measured paint variation.
    tail=float(np.clip(np.percentile(abs(lum[keep]),97),4,25))
    chalk=np.clip(flecks+.36*broad-1.75,0,1)*tail
    patina=wear[:,:,None]+chalk[:,:,None]*np.array([1.15,1.24,.52])
    face=shade+light+(white-med)*bar[:,:,None]+patina*(1-.64*bar[:,:,None])
    face+=float(gray((white-med).reshape(1,1,3))[0,0])*(luma_bar-bar)[:,:,None]
    face+=rng.standard_normal((*rho.shape,1))*fine*.79
    # Keep measured scuffs on the outer red paint. Do not reintroduce the inner lip.
    intact=np.clip((rho-.855)/.07,0,1)*keep*(1-bar)
    face+=(src-face)*intact[:,:,None]
    # Reproduce camera subsampling on the new print only. Keep measured rim intact.
    codec=cv2.imdecode(cv2.imencode(".jpg",np.rint(face).clip(0,255).astype("uint8"),
                        [cv2.IMWRITE_JPEG_QUALITY,95])[1],1)
    if mode!="luma":face+=(codec-face)*(1-intact[:,:,None])
    return face,dict(sigma=sigma,luma_sigma=luma_sigma,paint_variation=spread,grain=fine,wear_tail=tail)

if __name__=="__main__":
    from tsr34_run import run
    import sys,functools
    mode=sys.argv[1] if len(sys.argv)>1 else "split"
    folder={"luma":"noentry","combined":"weather","split":"split"}[mode]
    run(functools.partial(finish,mode=mode),folder)
