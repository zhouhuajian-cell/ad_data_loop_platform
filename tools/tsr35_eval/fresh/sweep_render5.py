from paired5 import *
from paired5 import _guess_asset_shape
def blend(src,image,out,mask,l,t,r,u):
 for weight in (.25,.50,.75):
  frame=src.copy()
  frame[t:u,l:r]=cv2.addWeighted(image[t:u,l:r],weight,out[t:u,l:r],1-weight,0)
  yield str(weight),frame
 for bias in (-28,-14,14,28):
  frame=out.copy()
  a=frame[t:u,l:r]
  hsv=cv2.cvtColor(a,cv2.COLOR_BGR2HSV)
  hsv[:,:,2]=np.clip(hsv[:,:,2].astype('f')+bias,0,255)
  a[mask]=cv2.cvtColor(hsv,cv2.COLOR_HSV2BGR)[mask]
  yield str(bias),frame
def trials():
 cases=[]
 for group,f in [('.','review-final.csv'),('real35','review-real.csv')]:
  root=Path(group)
  records={x['i']:x for x in json.load(open(root/'render.local'))}
  for rec in list(csv.reader(open(f,encoding='utf-8-sig')))[1:]:
   if '类别不一致' not in rec[-1]:continue
   z=records[int(rec[1])];name=z['src']+'.jpg';shape=z['shape']
   src=cv2.imread(str(root/'images'/name))
   base=root/'trial'/rec[1]/'readback'
   xml=base/(z['src']+'.xml');node=ET.parse(xml).findall('./LabelInfo/TrafficSign/Object')[-1]
   b=bounds(node);l,t,r,u=map(round,b)
   paths=[assets/z['cc']/(z['cls']+'.png')]
   if shape=='triangle':paths=sorted(paths[0].parent.glob('warning_child*.png'))
   for path in paths:
    asset=cv2.imread(str(path),-1)
    if asset is None or asset.shape[-1]!=4 or not is_single_sign(asset) or _guess_asset_shape(asset)!=shape:continue
    if shape=='triangle':
     blue,green,red,alpha=cv2.split(asset.astype('f'))
     if ((red>green*1.4+10)&(red>blue*1.4+10)&(alpha>120)).sum() < .08*(alpha>120).sum():continue
    image,pts,mask=fit_anchor(src,node,asset,shape)
    ii=metrics(mask,b)
    if ii[0]<.90 or ii[4]>2:continue
    image,_=apply_surface(src,image,dict(ok=True,bbox=[l,t,r,u],blend_bbox=[l,t,r,u]),b,asset,shape,[])
    v=camera_fit(src,image,b,shape,pts,asset)
    if v is None:continue
    out,mask,raw=v
    for version,frame in blend(src,image,out,mask,l,t,r,u):
     data=cv2.imencode('.jpg',frame,[cv2.IMWRITE_JPEG_QUALITY,95])[1].tobytes()
     rgb=cv2.imdecode(np.frombuffer(data,np.uint8),1)
     reason=paired(src,rgb,b,shape)
     if reason not in ['strict','paired']:continue
     gray=cv2.cvtColor(rgb[t:u,l:r],cv2.COLOR_BGR2GRAY)[mask]
     if np.ptp(np.percentile(gray,[5,95]))<max(32,.5*np.ptp(np.percentile(raw[mask],[5,95]))) or np.corrcoef(gray,raw[mask])[0,1]<.92:continue
     dest=Path('v5')/('sweep'+str(len(cases)))
     dest.mkdir(exist_ok=True);(dest/name).write_bytes(data);(dest/xml.name).write_bytes(xml.read_bytes())
     assert metrics(bounds(ET.parse(dest/xml.name).findall('./LabelInfo/TrafficSign/Object')[-1]),b)[0]>.9999 and metrics(b,z['gt'])[4]<.01
     cases.append([group,z['i'],z['cc'],z['cls'],path.name,version,reason,round(ii[0],4),str(dest/name),[l,t,r,u]])
 Path('v5/sweep.local').write_text(json.dumps(cases))
 print(len(cases),len(set((c[0],c[1]) for c in cases)))
if __name__=='__main__':trials()
