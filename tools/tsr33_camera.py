"""Source-conditioned photometric transfer. No spatial warp or target leakage."""
import numpy as np
import cv2

def response(src,sim,mask,seed):
    inner=cv2.erode(mask.astype('uint8'),np.ones((3,3),np.uint8)).astype(bool)
    if inner.sum()<80:return sim.copy(),dict(action="small")
    def gray(z):return cv2.cvtColor(z.astype('f'),cv2.COLOR_BGR2GRAY)
    def low(z,s):return cv2.GaussianBlur(z,(0,0),s)
    def stats(z):
        y=gray(z)
        black,white=np.percentile(y[inner],[6,82])
        contrast=max(30.,white-black)
        grad=np.hypot(cv2.Sobel(y,5,1,0),cv2.Sobel(y,5,0,1))/8
        hp=y-low(y,.85)
        flat=inner&(grad<.11*contrast)&(y>white-.20*contrast)
        noise=float(np.median(abs(hp[flat]))) if flat.sum()>30 else 2.
        return black,white,np.percentile(grad[inner],95)/contrast,noise,np.std(hp[inner])/contrast
    ref=stats(src)
    base=stats(sim)
    z=sim.astype("f")
    # Match normalized edge spread with a bounded camera response. Blur only
    # when the source has weak edges. Do not borrow pixels of the old icon.
    ratio=np.clip(ref[2]/max(.15,base[2]),.52,1.5)
    amount=np.clip(.78*(ref[4]/max(.035,base[4])-1)+.72*(ratio-1),-.7,.99)
    if ratio<.86:amount=min(amount,(ratio-1)*1.2)
    if ref[1]<125:amount=min(amount,.12)
    y=gray(z)
    residual=(y-low(y,.88))*amount
    if amount<0:
        residual=(low(y,1.18)-y)*(-amount)
    rng=np.random.default_rng(seed)
    noise=rng.normal(0,1,y.shape).astype("f")
    level=np.clip(ref[3]*1.35-base[3],0.,5.)
    residual+=level*(noise+.6*low(noise,1.1))
    out=sim.copy()
    out[mask]=np.rint(z+residual[:,:,None]).clip(0,255).astype("uint8")[mask]
    return out,dict(action="match",source=list(map(float,ref)),before=list(map(float,base)),
                    after=list(map(float,stats(out))),edge=float(amount),grain=float(level))
