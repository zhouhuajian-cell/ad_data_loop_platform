"""Country-independent surface response for approved TSR composites."""
import cv2
import hashlib
import numpy as np

def no_entry(asset):
    """Recognize the glyph, never a filename or country code."""
    if asset is None or asset.ndim!=3 or asset.shape[2]!=4:return False
    active=asset[:,:,3]>127
    x,y,w,h=cv2.boundingRect(active.astype("uint8"))
    if min(w,h)<24 or not .9<w/h<1.1:return False
    tile=cv2.resize(asset[y:y+h,x:x+w],(96,96),interpolation=cv2.INTER_AREA)
    b,g,r,a=cv2.split(tile.astype("f"))
    yy,xx=np.mgrid[:96,:96]-47.5
    disk=np.hypot(xx,yy)<45
    bar=(np.minimum(np.minimum(b,g),r)>168)&(a>127)
    red=(r>g+40)&(r>b+32)&(a>127)
    if red[disk&(abs(yy)>15)].mean()<.96 or bar[(abs(xx)<30)&(abs(yy)<6)].mean()<.98:return False
    l,t,w,h=cv2.boundingRect((bar&disk).astype("uint8"))
    if not (55<=w<=92 and 12<=h<=28 and abs(l+w/2-48)<3 and abs(t+h/2-48)<3):return False
    return bar[t:t+h,l:l+w].mean()>.93 and (bar|red)[disk].mean()>.97

def pigment(src,base,mask):
    """Match only pigments present in both faces. Preserve white and dark ink."""
    a=cv2.cvtColor(src,cv2.COLOR_BGR2HSV)
    b=cv2.cvtColor(base,cv2.COLOR_BGR2HSV)
    out=base.astype("f")
    for hue,width in ((0,13),(112,15),(28,9),(62,16)):
        def region(hsv):
            h,s,v=cv2.split(hsv.astype("f"))
            d=abs(h-hue)
            return mask&(np.minimum(d,180-d)<width)&(s>95)&(v>52)
        before,after=region(a),region(b)
        count=max(24,int(.035*mask.sum()))
        if min(before.sum(),after.sum())<count:continue
        diff=np.median(src[before],axis=0)-np.median(base[after],axis=0)
        shift=np.clip(.82*diff,-34,34)
        soft=cv2.GaussianBlur(after.astype("f"),(3,3),.65)
        out[after]+=soft[after,None]*shift
    return np.rint(out).clip(0,255).astype("uint8")


def _surface(src,base,mask,seed):
    # Sample source paint statistics, never reuse the old printed symbol.
    def gray(im):return cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype('f')
    def low(im,r):return cv2.GaussianBlur(im,(0,0),float(r))
    base=pigment(src,base,mask)
    a,b=gray(src),gray(base)
    inside=cv2.erode(mask.astype("uint8"),np.ones((3,3),"uint8")).astype(bool)
    if inside.sum()<36:inside=mask
    if not inside.any():return base
    def feature(y):
        g=np.hypot(cv2.Sobel(y,5,1,0),cv2.Sobel(y,5,0,1))/8
        lo,hi=np.percentile(y[inside],[8,90])
        quiet=inside&(g<=np.percentile(g[inside],42))
        noise=np.median(abs(y-low(y,.9))[quiet])
        return np.percentile(g[inside],92)/max(36,hi-lo),noise,quiet,hi
    ga,na,quiet,hi=feature(a)
    gb,nb,_,_=feature(b)
    # Guard low-contrast and dark faces against exaggerated sharpening.
    coeff=np.clip((ga/max(.08,gb)-1)*.64,-.55,.25)
    if hi<100:coeff=min(coeff,0.)
    rng=np.random.default_rng(seed)
    size=min(a.shape)
    y,x=np.mgrid[:a.shape[0],:a.shape[1]]
    basis=np.stack([x/max(1,x.max())-.5,y/max(1,y.max())-.5,np.ones_like(x)],axis=2)
    good=quiet&(abs(a-hi)<26)
    shade=0.
    if good.sum()>32:
        slope=np.linalg.lstsq(basis[good],a[good],rcond=None)[0][:2].clip(-14,14)
        shade=.6*(basis[:,:,:2]@slope)
    flat=abs(a-low(a,max(1.3,.027*size)))[quiet]
    level=float(np.clip(np.median(flat),.8,6))
    def texture(s):
        z=low(rng.standard_normal(a.shape),s)
        return (z-z[inside].mean())/max(z[inside].std(),1e-6)
    mottling=texture(max(.8,size*.042))
    grain=texture(.52)
    wear=level*(.78*mottling+.65*np.maximum(0,grain-1.6))
    delta=shade+wear+grain*np.clip(na-nb,0,3)+coeff*(b-low(b,.88))
    adjusted=base.copy()
    adjusted[mask]=np.rint(base[mask].astype(float)+np.clip(delta[mask,None],-16,16)).clip(0,255)
    return adjusted

def apply_surface(image,candidate,info,bbox,asset,shape,neighbors):
    from tsr_shape_guard import protect_neighbors
    from auto_qc import qc_check
    from tsr34_noentry import paint
    from tsr35_paint import finish
    x,y,u,v=map(round,bbox)
    h,w=image.shape[:2]
    if not (0<=x<u<=w and 0<=y<v<=h):return candidate,dict(info,surface_fallback="bounds")
    seed=int.from_bytes(hashlib.sha256(image[y:v,x:u].tobytes()).digest()[:4],"big")
    out=None
    tag="surface"
    blend=info.get("blend_bbox") or info["bbox"]
    if shape=="circle" and no_entry(asset):
        l,t=max(0,x-10),max(0,y-10)
        end,bottom=min(w,u+10),min(h,v+10)
        src=image[t:bottom,l:end]
        result=paint(src,(x-l,y-t,u-l,v-t),asset,seed,finish)
        if result is not None:
            patch,meta,_=result
            changed=(patch!=src).any(2)
            bb=[l,t,end,bottom]
            safe=protect_neighbors(changed,bb,bbox,neighbors or ())
            if safe is not None and np.array_equal(changed,safe):
                out=image.copy()
                out[t:bottom,l:end]=patch
                tag="red-disk"
                blend=bb
    if out is None:
        l,t,end,bottom=map(int,blend)
        if not (0<=l<end<=w and 0<=t<bottom<=h):return candidate,dict(info,surface_fallback="placement")
        src=image[t:bottom,l:end]
        patch=candidate[t:bottom,l:end]
        mask=(src!=patch).any(2)
        out=candidate.copy()
        out[t:bottom,l:end]=_surface(src,patch,mask,seed)
    passed,_=qc_check(image,out,info["bbox"],shape)
    if not passed:
        return candidate,dict(info,surface_fallback="qc")
    return out,dict(info,renderer="TSR V3.5 "+tag,base_renderer=info.get("renderer"),
                    blend_bbox=blend,surface_seed=seed)


def finish_direct(image,candidate,bbox,box,asset,shape,neighbors=()):
    """Adapter for quota and offline workers using geometry engines directly."""
    import os,logging
    if os.getenv("TSR_ENGINE_LEGACY")=="1" or os.getenv("TSR_SURFACE","v35")=="legacy":
        return candidate,None
    try:
        if asset.dtype!=np.uint8:
            alpha=asset[:,:,3:4]
            rgb=asset[:,:,:3]/np.maximum(alpha,1e-6)
            asset=np.rint(np.concatenate((rgb,alpha*255),axis=2)).clip(0,255).astype("uint8")
        result,info=apply_surface(image,candidate,dict(bbox=box),bbox,asset,shape,neighbors)
        return result,info.get("renderer")
    except Exception:
        logging.exception("TSR surface unavailable, keeping original composition")
        return candidate,None
