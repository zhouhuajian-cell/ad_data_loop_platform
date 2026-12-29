"""Run full-coverage, overlapping local fields on AT/CZ, plus development controls."""
from concurrent.futures import ThreadPoolExecutor
import json, time, sys
from rc11_common import R, lease, isolate, verified, guard, check, read_panel, PANELS, BASE, WEIGHTS_SHA
from rc11_forward import decode
from rc13_fit import OUT


def windows(w,h):
    edge=min(h,round(w*.47))
    for j in range(2):
        for i in range(3):
            x=round((w-edge)*i/2)
            y=(h-edge)*j
            yield x,y,x+edge,y+edge


def run(mode):
    isolate()
    from ultralytics import YOLO
    check(mode in ['focus','base','detail'],'mode')
    path=OUT/'focus.pt' if mode=='focus' else BASE
    if mode=='detail':
        path=BASE.parents[4]/'rc10l/fit/fit/weights/best.pt'
        verified(path,'a0b289e2cd73ab92d4b1008f995098bb056ef1d9b940f1ad64c8c0b570504b7c')
    else:verified(path,json.loads((OUT/'fit.json').read_bytes())['weight'] if mode=='focus' else WEIGHTS_SHA)
    with lease(),ThreadPoolExecutor(3) as workers:
        model=YOLO(str(path))
        for p in ('calibration','background','native','external','site'):
            if mode=='detail' and p=='site' and 'extended' not in sys.argv:continue
            if p=='background':
                d=PANELS.parent/'negcal1'
                meta=json.loads(verified(d/'ready.json','73ba6af5685bf2c104e192635443af6dc668c8554459cbfc35e78a9e9ef54728'))
                data=list(map(json.loads,verified(d/'negative.jsonl',meta['images']).splitlines()))
            else:data=read_panel(p)
            ids=[(t['sha'],t['path']) for t in data if p in ('calibration','background') or t['country'] in ('AT','CZ')]
            target=OUT/(mode+'-'+p+'.jsonl')
            if target.exists():
                check([json.loads(l)['sha'] for l in target.read_bytes().splitlines()]==[s for s,_ in ids],'coverage')
                continue
            then=time.monotonic()
            part=target.with_suffix('.part')
            with part.open('w') as out:
                for i in range(0,len(ids),12):
                    chunk=ids[i:i+12]
                    for (sid,_),im in zip(chunk,workers.map(decode,chunk)):
                        h,w=im.shape[:2]
                        rects=list(dict.fromkeys(windows(w,h)))
                        inputs=[im[y:b,x:r].copy() for x,y,r,b in rects]
                        results=model.predict(inputs,imgsz=1024 if mode=='detail' else 704,device=0,half=True,batch=len(inputs),
                                              conf=.004 if mode=='detail' else .015,iou=.62,save=False,verbose=False)
                        check(len(results)==len(rects),'tiles')
                        hits=[]
                        for k,((x,y,r,b),result) in enumerate(zip(rects,results)):
                            for a,c,u,v,s,_ in result.boxes.data.float().cpu().tolist():
                                if min(u-a,v-c)<14:continue
                                if (x and a<3) or (y and c<3) or (r<w and u>r-x-3) or (b<h and v>b-y-3):continue
                                hits.append([round(x+a),round(y+c),round(x+u),round(y+v),s,k])
                        print(json.dumps(dict(sha=sid,hits=hits),allow_nan=False),file=out)
                    if i%240==0:print(p,i,len(ids),round(time.monotonic()-then,1),guard())
            part.rename(target)
            print('complete',p,len(ids),round(time.monotonic()-then,1))


if __name__=='__main__':run(sys.argv[1])
