from anchor import *
import csv
def tone(src,rendered,box):
    l,t,r,b=map(round,box)
    orig=src[t:b,l:r]; patch=rendered[t:b,l:r]
    diff=np.max(np.abs(orig.astype('int16')-patch),axis=2)
    mask=diff>6
    if mask.sum()<80:return rendered
    def gray(im):return cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype('f')
    source=gray(orig)[mask]; generated=gray(patch)[mask]
    # Match exposure on the changed foreground only; cap the correction and preserve color.
    gain=float(np.clip((np.percentile(source,80)+8)/(np.percentile(generated,80)+8),.63,1.18))
    offset=float(np.clip(np.mean(source)-gain*np.mean(generated),-24,24))
    im=rendered.copy();roi=im[t:b,l:r]
    roi[mask]=np.clip(np.rint(roi[mask].astype('f')*gain+offset),0,255).astype('uint8')
    return im
def run():
 records=list(csv.reader(open('geometry.csv',encoding='utf-8-sig')))
 tests=json.load(open('trial.json'));by={x['i']:x for x in tests}
 out=[];counts=Counter()
 for z,rec in zip(json.loads(Path('render.local').read_bytes()),records[1:]):
    i=z['i'];assert i==int(rec[0]);trial=by[i]
    folder=Path('trial')/str(i)/'readback'
    src=cv2.imread('images/'+z['src']+'.jpg')
    xml=folder/(z['src']+'.xml')
    target=ET.parse(xml).findall('./LabelInfo/TrafficSign/Object')[-1]
    box=bounds(target)
    reason=rec[-1];tag='原输出'
    if not trial['qc'] and reason.startswith(('Gate2','Gate3')):
        a=cv2.imread(str(folder/(z['src']+'.jpg')))
        adjusted=tone(src,a,box)
        raw=cv2.imencode('.jpg',adjusted,[cv2.IMWRITE_JPEG_QUALITY,95])[1].tobytes()
        test=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
        good,meta=qc_check(src,test,box,z['shape'])
        if good:
            path=folder.parent/'tone';path.mkdir(exist_ok=True)
            (path/(z['src']+'.jpg')).write_bytes(raw)
            (path/xml.name).write_bytes(xml.read_bytes())
            assert np.array_equal(test,cv2.imread(str(path/(z['src']+'.jpg'))))
            assert metrics(bounds(ET.parse(path/xml.name).findall('./LabelInfo/TrafficSign/Object')[-1]),box)[0]>.999999
            tag='曝光匹配';reason='OK'
    ok=trial['geometry_ok'] and reason=='OK'
    counts[(tag,ok)]+=1
    out.append(rec+[tag,reason,ok])
 with open('box-review.csv','w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f);w.writerow(records[0]+['采用版本','复检结果','几何及基础质检通过']);w.writerows(out)
 print(counts)
run()
