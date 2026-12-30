"""Offline anchor adapter for the existing TSR renderer. No approval or publishing."""
from pathlib import Path
import sys,cv2,json,hashlib
from collections import Counter
import xml.etree.ElementTree as ET
import numpy as np
from geometry import metrics
sys.path.insert(0,'/opt/ue5_synth/tools')
from tsr_xml_review import resolve,bounds
from delivery_export import export_tsr_frame
from auto_qc import qc_check
from tsr35_surface import apply_surface
cv2.setNumThreads(1)

def points(node):
    return [[float(node.attrib[f'edgePts{i:02}{axis}']) for axis in 'XY'] for i in range(3 if node.get('shape')=='TRIANGLE' else 2)]

def fit_anchor(image,source,asset,shape):
    h,w=image.shape[:2]
    if source.get('shape')!=shape.upper() or source.get('labelType')!='POS':raise ValueError('source')
    b=bounds(source);l,t,r,u=map(round,b)
    if not (0<=l<r<=w and 0<=t<u<=h and min(r-l,u-t)>=12):raise ValueError('size')
    pts=points(source)
    ys,xs=np.nonzero(asset[:,:,3]>8)
    patch=asset[ys.min():ys.max()+1,xs.min():xs.max()+1]
    if shape=='triangle':
        pts=sorted(pts,key=lambda p:p[1])
        pts=[pts[0]]+sorted(pts[1:],key=lambda p:p[0])
        if pts[0][1]>t+.3*(u-t) or min(p[1] for p in pts[1:])<t+.6*(u-t):raise ValueError('orientation')
        hh,ww=patch.shape[:2]
        matrix=cv2.getAffineTransform(np.float32([[(ww-1)/2,0],[0,hh-1],[ww-1,hh-1]]),np.float32(pts)-np.float32([l,t]))
        patch=cv2.warpAffine(patch,matrix,(r-l,u-t),flags=cv2.INTER_LINEAR)
    else:
        patch=cv2.resize(patch,(r-l,u-t),interpolation=cv2.INTER_AREA)
    alpha=patch[:,:,3:].astype('f')/255
    ys,xs=np.nonzero(alpha[:,:,0]>.35)
    if len(xs)==0:raise ValueError('empty')
    mask=[int(l+xs.min()),int(t+ys.min()),int(l+xs.max()+1),int(t+ys.max()+1)]
    out=image.copy()
    out[t:u,l:r]=np.rint(patch[:,:,:3]*alpha+image[t:u,l:r]*(1-alpha)).clip(0,255).astype('uint8')
    return out,pts,mask

def schema(cls,shape):
    common=dict(shape=shape.upper(),precision='integer',color='UNKNOWN',isCovered='Level0')
    if cls.startswith('speed_limit_'):
        return dict(common,firstAttribute='LIMIT',type='MAXSPEED',LimitType='SPEED',fValue=cls.split('_')[-1])
    if cls=='warning_children':return dict(common,firstAttribute='WARNING',LimitType='WARNING_CHILD')
    if cls=='prohibition_no_entry':return dict(common,firstAttribute='BAN',LimitType='Ban_NoEntry')
    raise ValueError('unknown material')

def trial(z):
    sha=z['src'];src=Path('images')/(sha+'.jpg');xml=Path('boxlab')/(sha+'.xml')
    assert hashlib.sha256(src.read_bytes()).hexdigest()==sha
    im=cv2.imread(str(src));h,w=im.shape[:2]
    nodes=ET.parse(xml).findall('./LabelInfo/TrafficSign/Object')
    node=resolve(z['det'],nodes)
    if node is None or metrics(bounds(node),z['gt'])[0]<.999:raise ValueError('match')
    other=[bounds(n) for n in nodes if n is not node and 'edgePts01X' in n.attrib]
    material=Path('/data/tsr_library_v2')/z['cc']/(z['cls']+'.png')
    asset=cv2.imread(str(material),-1)
    out,pts,mask=fit_anchor(im,node,asset,z['shape'])
    b=bounds(node)
    if any(metrics(x,b)[0]>.05 for x in other):raise ValueError('neighbor')
    out,info=apply_surface(im,out,dict(ok=True,bbox=list(map(round,b)),blend_bbox=list(map(round,b))),b,asset,z['shape'],other)
    encoded=cv2.imencode('.jpg',out,[cv2.IMWRITE_JPEG_QUALITY,95])[1].tobytes()
    decoded=cv2.imdecode(np.frombuffer(encoded,np.uint8),1)
    qc=bool(qc_check(im,decoded,list(map(round,b)),z['shape'])[0])
    root=Path('trial')/str(z['i'])
    dest=root/'readback';dest.mkdir(exist_ok=True,parents=True)
    obj=dict(bbox=b,source_bbox=z['det'],shape=z['shape'],material=material.name,projected_points=pts,label_attributes=schema(z['cls'],z['shape']))
    obj['class']=z['cls']
    ann=dict(image='input.jpg',source_path=str(src.absolute()),source_xml=str(xml.absolute()),width=w,height=h,country=z['cc'],objects=[obj],training_eligible=False)
    (root/'input.jpg').write_bytes(encoded)
    (root/'ann.json').write_text(json.dumps(ann))
    reply=export_tsr_frame(str(root),str(root/'ann.json'),str(dest))
    check=ET.parse(dest/(sha+'.xml')).findall('./LabelInfo/TrafficSign/Object')
    assert len(check)==len(nodes) and reply['label_status']=='source_matched' and not reply['training_eligible']
    assert (dest/(sha+'.jpg')).read_bytes()==encoded
    target=check[-1]
    assert target.get('isVirtualScene')=='true' and all(target.get(k)==str(v) for k,v in obj['label_attributes'].items())
    assert [n.attrib for n in nodes if n is not node]==[n.attrib for n in check[:-1]]
    pt_error=float(np.max(abs(np.array(points(node))-np.array(points(target)))))
    maskcheck=metrics(mask,b)
    yy,xx=np.nonzero(np.max(abs(decoded.astype('int16')-im.astype('int16')),axis=2)>32)
    l,t,r,u=map(round,b)
    covered=((xx>=l)&(xx<r)&(yy>=t)&(yy<u)).sum()
    return dict(i=z['i'],shape=z['shape'],country=z['cc'],old=z['metrics'],anchor=metrics(bounds(target),b),alpha=maskcheck,point_max=pt_error,qc=qc,pixel_change=int(covered),geometry_ok=bool(pt_error<=.01 and maskcheck[0]>=.9 and maskcheck[4]<=2 and covered>=20))
if __name__=='__main__':
 data=json.load(open('render.local'));results=[];reject=Counter()
 for z in data:
    try:results.append(trial(z))
    except Exception as ex:
        reject[str(ex)[:65]]+=1
 print(len(data),len(results),reject.most_common(8),flush=True)
 if results:
    print(np.mean([r['old'] for r in results],0),np.mean([r['alpha'] for r in results],0),Counter((r['qc'],r['geometry_ok']) for r in results),flush=True)
 Path('trial.json').write_text(json.dumps(results))
