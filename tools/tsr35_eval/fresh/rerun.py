from anchor import *
assets=Path("/data/tsr_library_v2")
import csv
from pathlib import Path
import hashlib
def camera_fit(src,rendered,b,shape,pts,asset):
    l,t,r,u=map(round,b);w,h=r-l,u-t
    a=src[t:u,l:r];z=rendered[t:u,l:r]
    ys,xs=np.nonzero(asset[:,:,3]>8)
    alpha=asset[ys.min():ys.max()+1,xs.min():xs.max()+1,3]
    if shape=='triangle':
        hh,ww=alpha.shape
        H=cv2.getAffineTransform(np.float32([[(ww-1)/2,0],[0,hh-1],[ww-1,hh-1]]),np.float32(pts)-np.float32([l,t]))
        alpha=cv2.warpAffine(alpha,H,(w,h))
    else:alpha=cv2.resize(alpha,(w,h),interpolation=cv2.INTER_AREA)
    mask=(alpha>140)
    if mask.sum()<80:return None
    oo=cv2.cvtColor(a,cv2.COLOR_BGR2GRAY).astype('f')
    zz=cv2.cvtColor(z,cv2.COLOR_BGR2GRAY).astype('f')
    pad=max(4,round(min(w,h)*.35))
    context=src[max(0,t-pad):u+pad,max(0,l-pad):r+pad]
    ambient=np.median(cv2.cvtColor(context,cv2.COLOR_BGR2GRAY))
    base=np.percentile(oo[mask],[10,50,90])
    q=np.percentile(zz[mask],[10,50,90])
    # Measured plate and surrounding ambient light. Preserve readable sign contrast.
    target=.72*np.mean(oo[mask])+.28*ambient
    gain=np.clip((base[2]-base[0]+24)/(q[2]-q[0]+24),.57,1.12)
    hsv=cv2.cvtColor(z,cv2.COLOR_BGR2HSV)
    value=hsv[:,:,2].astype('f')
    shift=np.clip(target-np.mean(zz[mask])*gain,-64,52)
    hsv[:,:,2]=np.clip(np.rint(value*gain+shift),0,255).astype('uint8')
    toned=cv2.cvtColor(hsv,cv2.COLOR_HSV2BGR)
    mix=alpha[:,:,None].astype('f')/255.
    out=src.copy()
    out[t:u,l:r]=np.rint(mix*toned+(1-mix)*a).astype('uint8')
    return out,mask,zz
def trial2(z,folder):
    img=z['src']+'.jpg'
    src=cv2.imread('images/'+img)
    rendered=cv2.imread(str(folder/img))
    xml=folder/(z['src']+'.xml')
    node=ET.parse(xml).findall('./LabelInfo/TrafficSign/Object')[-1]
    b=bounds(node);l,t,r,u=map(round,b)
    assert metrics(z['gt'],b)[4]<.01
    asset=cv2.imread(str(assets/z['cc']/(z['cls']+'.png')),-1)
    pts=points(node)
    if len(pts)==3:pts=[pts[0],pts[2],pts[1]]
    v=camera_fit(src,rendered,b,z['shape'],pts,asset)
    if v is None:return 'insufficient'
    out,mask,zz=v
    raw=cv2.imencode('.jpg',out,[cv2.IMWRITE_JPEG_QUALITY,95])[1].tobytes()
    decoded=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
    ok,info=qc_check(src,decoded,b,z['shape'])
    if not ok:return info['reason']
    gray=cv2.cvtColor(decoded[t:u,l:r],cv2.COLOR_BGR2GRAY)[mask]
    orig=zz[mask]
    if np.ptp(np.percentile(gray,[5,95]))<max(32,.50*np.ptp(np.percentile(orig,[5,95]))):return 'low_contrast'
    if np.corrcoef(orig,gray)[0,1]<.92:return 'texture_change'
    dest=folder.parent/'light2'
    dest.mkdir(exist_ok=True)
    (dest/img).write_bytes(raw)
    (dest/xml.name).write_bytes(xml.read_bytes())
    assert (dest/xml.name).read_bytes()==xml.read_bytes() and np.array_equal(cv2.imread(str(dest/img)),decoded)
    return 'pass'
def main():
 data={x['i']:x for x in json.loads(Path('render.local').read_bytes())}
 rejected=[r for r in list(csv.reader(open('box-review.csv',encoding='utf-8-sig')))[1:] if r[-1]=='False']
 out=[]
 for r in rejected:
    z=data[int(r[0])];folder=Path('trial')/r[0]/'readback'
    if r[10]!='True':reason='geometry'
    elif r[-2].startswith(('Gate2','Gate3')):reason=trial2(z,folder)
    else:reason=r[-2]
    out.append([r[0],r[1],r[2],r[3],r[-2],reason])
 with open('light2.csv','w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(['样本号','国家','形状','素材','原质检','重试']);w.writerows(out)
 print(len(out),Counter(r[-1].split('_')[0] for r in out))
if __name__=='__main__':main()
