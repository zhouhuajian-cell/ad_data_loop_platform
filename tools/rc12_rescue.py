"""Frozen three-crop semantic verification of medium and large signs; no retraining."""
from rc12_signnet import S,DATA,X,read,write,sha,check,crop,config,net,normalize
from rc11_metrics import rank,match,short_side,pinned,COUNTRY_SHA,PANEL_SHA,checked
from collections import defaultdict,Counter
import json,sys
import numpy as np
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

NATIVE='8bca5888c5fdf9e8d27421a742ece97d8345f6bd906a635bd4cc2d043c03ec71'
SITE='2959ca3951618dea9b2cf4869b03f44f2fe50036fbe9a7f7af6c582e2f386268'

def load(panel):
    base=X.parent/'tsr-recovery-rc8-20261227'
    path=base/'panels1'
    manifest=pinned(path/'panels.json',PANEL_SHA)
    cfg=pinned(S/'code/countries.json',COUNTRY_SHA)
    dets={x['sha']:x['detections']for x in map(json.loads,checked(S/'code'/(panel+'.jsonl'),SITE if panel=='site' else NATIVE)[0].splitlines())}
    for r in map(json.loads,checked(path/(panel+'.jsonl'),manifest['panels'][panel])[0].splitlines()):
        cc=r['country'];src=Path(r['path'])
        check(src.resolve()==src and X.parent in src.parents,'unapproved image path')
        cut=cfg['thresholds'].get(cc,cfg['generic'])
        yield r,cut,dets[r['sha']]

def prep(row):
    import cv2
    r,cut,preds=row
    keep=[p for p in preds if p['score']>=cut or (short_side(p['box'])>=24 and p['score']>=.30)]
    if not keep:return [],[]
    im=cv2.imdecode(np.frombuffer(checked(Path(r['path']),r['sha'])[0],np.uint8),cv2.IMREAD_COLOR)
    images=[]
    for pred in keep:
        x,y,u,v=pred['box']
        w,h=u-x,v-y
        for p in (0.,.12,.25):
            b=im[max(0,int(y-h*p)):min(im.shape[0],int(np.ceil(v+h*p))),max(0,int(x-w*p)):min(im.shape[1],int(np.ceil(u+w*p)))]
            images.append(cv2.resize(b,(64,64),interpolation=cv2.INTER_LINEAR))
    return keep,images

def infer():
    import cv2,torch
    cv2.setNumThreads(1)
    torch.set_num_threads(3)
    done=read(S/'run/done.json')
    check(sha(S/'run/final.pt')==done['sha'],'weights')
    state=torch.load(S/'run/final.pt',map_location='cpu',weights_only=True)
    codes=state['codes']
    n=len(codes)
    model=net(n,len(state['speeds']))
    model.load_state_dict(state['weights']);model.eval()
    for panel in ('native','site'):
        dest=S/'run'/(panel+'-triple.json')
        if dest.exists():continue
        dataset=list(load(panel))
        out={}
        with torch.inference_mode(),ThreadPoolExecutor(3)as pool:
            for i in range(0,len(dataset),64):
                part=dataset[i:i+64]
                data=list(pool.map(prep,part))
                images=[img for _,crops in data for img in crops]
                if images:
                    scores=torch.cat([model(normalize(torch.from_numpy(np.stack(images[k:k+128])))) for k in range(0,len(images),128)])
                    probs=scores[:,:n].softmax(1).numpy().reshape(-1,3,n)
                idx=0
                for (row,cut,_),(dets,_) in zip(part,data):
                    predictions=[]
                    for hit in dets:
                        a=probs[idx];idx+=1
                        label=int(a.mean(axis=0).argmax())
                        predictions.append(dict(hit,code=codes[label],default=codes[int(a[1].argmax())],
                            agreement=bool(np.all(a.argmax(axis=1)==label)),lowest=float(a[:,label].min()),
                            confidence=float(a[:,label].mean())))
                    out[row['sha']]=predictions
                check(idx*3==len(images),'coverage')
                if i%512==0:print(panel,i,len(dataset),flush=True)
        write(dest,out)
        print('ready',panel,len(out),flush=True)

def allow(d,cut,mode):
    if d['score']>=cut:return True
    if mode!='supplement':return False
    return (d['code'] not in ('Other','Hard_recog') and d['agreement'] and
            d['lowest']>=.95 and short_side(d['box'])>=24 and d['score']>=.30)

def score(panel):
    identity=read(S/'run'/(panel+'-triple.json'))
    val=defaultdict(list)
    if panel=='site':
        for t in read(S/'cache/val.json'):val[t['sha']].append(t)
    table=defaultdict(Counter)
    for row,cut,_ in load(panel):
        sid=row['sha']
        cc=row['country']
        gt=val[sid] if panel=='site' else [dict(box=b,code='any')for b in row['labels']['front']]
        labels=dict(row['labels'],front=[g['box']for g in gt])
        for mode in ('base','vote','supplement'):
            boxes=[d for d in identity[sid]if allow(d,cut,mode)]
            ranked,_=rank(labels,boxes)
            aligned=match(ranked,.5)
            pairs={}
            lookup={(tuple(d['box']),d['score']):d for d in boxes}
            for (s,b,_),j in zip(ranked,aligned):
                h=lookup[tuple(b),s]
                code='any' if panel=='native' else h['default' if mode=='base' else 'code']
                if j is not None:pairs[j]=code
                if code in ('Other','Hard_recog') or short_side(b)<24:continue
                for k in ('all',cc):
                    z=table[mode,k,'medium' if short_side(b)<48 else 'near']
                    z['pred']+=1
                    z['tp_pred']+=int(j is not None and gt[j]['code']==code)
            for i,t in enumerate(gt):
                if t['code']in ('Other','Hard_recog') or short_side(t['box'])<24:continue
                for k in ('all',cc):
                    z=table[mode,k,'medium' if short_side(t['box'])<48 else 'near']
                    z['gt']+=1
                    z['found']+=int(i in pairs)
                    z['tp_gt']+=int(pairs.get(i)==t['code'])
    return {'/'.join(k):dict(v)for k,v in sorted(table.items())}

if __name__=='__main__':
    config()
    infer()
    doc={k:score(k) for k in ('native','site')}
    write(S/'run/triple-report.json',doc)
    print('verified',flush=True)
