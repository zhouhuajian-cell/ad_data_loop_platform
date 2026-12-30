"""V3.2: never stretch icons or let face paint cross the physical red border."""
import cv2
import numpy as np


def geometry(src, bounds):
    x,y,u,v=map(float,bounds)
    size=min(u-x,v-y)
    if size<32 or max(u-x,v-y)>size*1.22:return None
    h,w=src.shape[:2]
    Y,X=np.mgrid[:h,:w]
    b,g,r=src.astype("f").transpose(2,0,1)
    chroma=r-(.65*g+.35*b)
    rho0=np.hypot((X-(x+u)*.5)/(u-x),(Y-(y+v)*.5)/(v-y))*2
    peak=np.percentile(chroma[(rho0>.68)&(rho0<1.08)],85)
    if peak<24:return None
    red=(chroma>max(17,peak*.38))&(r>g+10)&(r>b+5)
    # Fit against the OUTERMOST ring in each angular sector. Interior strokes
    # and the neighbouring sign never contribute to the body of the fit.
    theta=np.linspace(0,2*np.pi,144,endpoint=False)
    ca,sa=np.cos(theta),np.sin(theta)
    cx,cy=(x+u)*.5,(y+v)*.5
    def samples(cx,cy):
        rad=np.arange(.24*size,.625*size,.35)
        xx=np.rint(cx+ca[:,None]*rad).astype(int).clip(0,w-1)
        yy=np.rint(cy+sa[:,None]*rad).astype(int).clip(0,h-1)
        mask=red[yy,xx]
        edge=np.max(mask*rad,axis=1)
        return rad,mask,edge
    for _ in range(3):
        rad,mask,edge=samples(cx,cy)
        mid=np.median(edge)
        good=(edge>size*.36)&(abs(edge-mid)<size*.085)
        if good.mean()<.77:return None
        xy=np.float32(np.c_[cx+ca*edge,cy+sa*edge][good])
        (nx,ny),(minor,major),angle=cv2.fitEllipse(xy)
        if np.hypot(nx-(x+u)*.5,ny-(y+v)*.5)>.085*size:return None
        cx,cy=nx,ny
    if minor/major<.855 or not .78*size<minor<=major<1.23*size:return None
    rad,mask,outer=samples(cx,cy)
    # Detect the inner edge along each ray. A red diagonal may touch the rim.
    inner=np.max((~mask)*(rad<outer[:,None])*rad,axis=1)
    usable=(inner>.245*size)&(inner<outer*.945)&good
    if usable.mean()<.54:return None
    inner_radius=float(np.median(inner[usable]))
    if not .565<inner_radius/(minor*.5)<.945:return None
    # Smooth optical perspective in the mask only, never in the glyph.
    rr=np.hypot(X-cx,Y-cy)
    radius=np.where(usable,inner,inner_radius)
    radius=np.clip(radius,inner_radius*.87,inner_radius*1.11)
    radmap=np.interp(np.arctan2(Y-cy,X-cx),theta,radius,period=2*np.pi)
    radmap=cv2.GaussianBlur(radmap,(0,0),max(.6,size*.013))
    protect=red&(rr>radmap-1.2)
    region=(rr<radmap+1)&~protect
    # Reject clipped or indented apertures. Do not restore by warping.
    if not .88<region.sum()/(np.pi*inner_radius**2)<1.13:return None
    return cx,cy,inner_radius,rr,region,red,protect


def restore(original,template,box,seed):
    x,y,u,v=map(round,box)
    left,top=max(0,x-10),max(0,y-10)
    roi=np.s_[top:v+10,left:u+10]
    src=original[roi]
    fit=geometry(src,(x-left,y-top,u-left,v-top))
    if fit is None:return None
    cx,cy,radius,rr,region,red,protect=fit
    # One scale and one translation. Supersample before applying sensor response.
    blue,green,red_asset,aa=cv2.split(template)
    pigment=(red_asset.astype("f")-np.maximum(blue,green)>40)&(aa>150)
    ty,tx=np.where(pigment)
    if len(tx)<100:return None
    tcx,tcy=(tx.min()+tx.max())/2,(ty.min()+ty.max())/2
    outer=.25*(np.ptp(tx)+np.ptp(ty))
    yt,xt=np.mgrid[:template.shape[0],:template.shape[1]]
    rt=np.hypot(xt-tcx,yt-tcy)/outer
    dense=pigment[rt<.60].mean()>.5
    tr=.76 if dense else next((r for r in np.arange(.54,.94,.01) if pigment[np.abs(rt-r)<.012].mean()>.73),None)
    if tr is None:return None
    scale=(radius+.30)/(tr*outer)
    h,w=region.shape
    M=np.float32([[scale,0,cx-scale*tcx],[0,scale,cy-scale*tcy]])
    M*=3;M[:,2]+=1
    raw=cv2.warpAffine(template,M,(3*w,3*h),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
    tpl=cv2.resize(raw,(w,h),interpolation=cv2.INTER_AREA)
    if np.mean(tpl[region,3]<240)>.01:return None
    gray=cv2.cvtColor(src,cv2.COLOR_BGR2GRAY).astype("f")
    neutral=(~red)&region
    rim=protect&(rr<radius*1.32)
    if neutral.sum()<70 or rim.sum()<30:return None
    bright=neutral&(gray>=np.percentile(gray[neutral],60))
    white=np.median(src[bright],axis=0)
    paint=np.median(src[rim],axis=0)
    black=np.maximum(10,np.minimum(white*.32,np.percentile(gray[neutral],6)*.40+white*.055))
    t=tpl[:,:,:3].astype("f")
    ri=np.clip((t[:,:,2]-np.maximum(t[:,:,1],t[:,:,0]))/170,0,1)
    wi=np.clip((t.mean(2)-24)/210,0,1)
    base=black+(white-black)*wi[:,:,None]
    base+=ri[:,:,None]*(paint-base)
    rng=np.random.default_rng(int(seed[:16],16))
    yy,xx=np.mgrid[:h,:w]
    design=np.stack([(xx-cx)/radius,(yy-cy)/radius,np.ones_like(xx)],axis=2)
    tilt=np.linalg.lstsq(design[bright],gray[bright],rcond=None)[0][:2].clip(-16,16)
    shade=design[:,:,:2]@tilt
    aging=cv2.resize(rng.standard_normal((6,6)),(w,h),interpolation=cv2.INTER_CUBIC)
    grit=cv2.resize(rng.standard_normal((max(9,h//2),max(9,w//2))),(w,h),interpolation=cv2.INTER_CUBIC)
    free=cv2.erode(((wi>.9)&(ri<.15)).astype("uint8"),np.ones((3,3),np.uint8))
    base+=(shade+aging*2.4-free*np.clip(grit-1.,0,1)*19)[:,:,None]
    # Adjust fine-scale contrast without moving the symbol or copying the old one.
    sigma=float(np.clip(.49+radius/240,.5,.92))
    base=cv2.GaussianBlur(base,(0,0),sigma)
    base+=.58*(base-cv2.GaussianBlur(base,(0,0),1.16))
    hp=gray-cv2.GaussianBlur(gray,(3,3),.8)
    std=float(np.clip(np.median(np.abs(hp[bright]))*1.25,1.15,4.2))
    base+=rng.normal(0,std,region.shape)[:,:,None]
    out=original.copy()
    out[roi][region]=np.clip(base[region],0,255).astype("uint8")
    assert np.array_equal(out[roi][protect],src[protect])
    return out,dict(method="isotropic-rim-v32",radius=radius,center=[cx+left,cy+top],
                    scale_x=scale,scale_y=scale,rim_pixels=int(protect.sum()),noise=std,sigma=sigma)
