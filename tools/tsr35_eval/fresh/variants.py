from rerun import *
from tsr_shape_guard import is_single_sign
from pipeline6 import _guess_asset_shape
import shutil
records={x['i']:x for x in json.load(open('render.local'))}
results=[]
for rec in list(csv.reader(open('light2.csv',encoding='utf-8-sig')))[1:]:
    if rec[-1]!='pass' and not rec[-1].startswith(('Gate2','Gate3')):continue
    if rec[-1]=='pass' and int(rec[0]) not in [x[1] for x in json.load(open('qc-sem.local')) if x[2]!=x[3]]:continue
    z=records[int(rec[0])]
    src=cv2.imread('images/'+z['src']+'.jpg')
    base=Path('trial')/rec[0]/'readback'
    xml=base/(z['src']+'.xml')
    node=ET.parse(xml).findall('./LabelInfo/TrafficSign/Object')[-1]
    target=bounds(node)
    l,t,r,b=map(round,target)
    for f in sorted((assets/z['cc']).glob(z['cls']+'_v*.png')):
        asset=cv2.imread(str(f),-1)
        if asset.ndim!=3 or asset.shape[2]!=4 or not is_single_sign(asset):continue
        if _guess_asset_shape(asset)!=z['shape']:continue
        image,pts,mask=fit_anchor(src,node,asset,z['shape'])
        ii=metrics(mask,target)
        if ii[0]<.90 or ii[4]>2:continue
        image,info=apply_surface(src,image,dict(ok=True,bbox=[l,t,r,b],blend_bbox=[l,t,r,b]),target,asset,z['shape'],[])
        transformed=camera_fit(src,image,target,z['shape'],pts,asset)
        if transformed is None:continue
        out,mask,raw=transformed
        data=cv2.imencode('.jpg',out,[cv2.IMWRITE_JPEG_QUALITY,95])[1].tobytes()
        rgb=cv2.imdecode(np.frombuffer(data,np.uint8),1)
        test=qc_check(src,rgb,target,z['shape'])[0]
        g=cv2.cvtColor(rgb[t:b,l:r],cv2.COLOR_BGR2GRAY)[mask]
        test=test and np.ptp(np.percentile(g,[5,95]))>=max(32,.5*np.ptp(np.percentile(raw[mask],[5,95]))) and np.corrcoef(g,raw[mask])[0,1]>=.92
        if test:
            dest=base.parent/'alternate';dest.mkdir(exist_ok=True)
            (dest/(z['src']+'.jpg')).write_bytes(data)
            shutil.copy2(xml,dest/xml.name)
            assert metrics(bounds(ET.parse(dest/xml.name).findall('./LabelInfo/TrafficSign/Object')[-1]),target)[0]>.9999
            results.append([z['i'],f.name,round(ii[0],4)])
            break
print(results)
Path('alternate.json').write_text(json.dumps(results))
