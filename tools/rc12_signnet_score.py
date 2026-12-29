"""Semantic validation against held-out annotation crops and frozen RC10M detections."""
from pathlib import Path
import sys,json
import numpy as np
from collections import defaultdict,Counter
from rc12_signnet import S,DATA,X,read,write,sha,check,crop,config,net,normalize
from rc11_metrics import rank,match,checked,pinned,COUNTRY_SHA,PANEL_SHA,iou

SCORES='2959ca3951618dea9b2cf4869b03f44f2fe50036fbe9a7f7af6c582e2f386268'


def site_cache():
    import cv2
    from concurrent.futures import ThreadPoolExecutor
    cv2.setNumThreads(1)
    source=X.parent/'tsr-recovery-rc8-20261227/panels1'
    panel=pinned(source/'panels.json',PANEL_SHA)
    cfg=pinned(S/'code/countries.json',COUNTRY_SHA)
    dets={x['sha']:x['detections']for x in map(json.loads,checked(S/'code/site.jsonl',SCORES)[0].splitlines())}
    data=list(map(json.loads,checked(source/'site.jsonl',panel['panels']['site'])[0].splitlines()))
    labels=defaultdict(list)
    for r in map(json.loads,(DATA/'val.jsonl').read_bytes().splitlines()):
        labels[r['sha']].append(r)
    def job(r):
        sid=r['sha']
        gt=labels[sid]
        cc=r['country']
        check(gt and all(x['country']==cc for x in gt),'missing labeled image')
        cut=cfg['thresholds'].get(cc,cfg['generic'])
        selected=[d for d in rank(r['labels'],dets[sid])[0]if d[0]>=cut]
        local=dict(r['labels'],front=[x['box']for x in gt])
        adopted=[d for d in rank(local,dets[sid])[0]if d[0]>=cut]
        ids=match(adopted,.5)
        used={i for i in ids if i is not None}
        out=[]
        if adopted:
            from rc12_signnet import RAW
            path=Path(gt[0]['path'])
            check(RAW in path.parents and path.resolve()==path and sha(path)==sid,'source mismatch')
            im=cv2.imdecode(np.frombuffer(path.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
            for (_,box,_),i in zip(adopted,ids):
                out.append((crop(im,box),dict(sha=sid,country=cc,box=box,code=gt[i]['code'] if i is not None else None,
                         number=gt[i]['number'] if i is not None else None)))
        missing=[dict(sha=sid,country=cc,code=g['code'],number=g['number'])for i,g in enumerate(gt)if i not in used]
        return out,missing,len(selected),len(gt),len(r['labels']['front'])
    matches=[]; missed=[]; pictures=[];total=np.zeros(3,dtype=int)
    with ThreadPoolExecutor(3) as pool:
        for start in range(0,len(data),128):
            for items,extra,n,ng,nref in pool.map(job,data[start:start+128]):
                total+=[n,ng,nref]
                for im,d in items:
                    pictures.append(im)
                    matches.append(d)
                missed.extend(extra)
            if start%1024==0:print('cache',start,len(data),flush=True)
    check(len({v['sha']for v in matches+missed})==6666,'missing site')
    np.save(S/'cache/site.npy',np.stack(pictures))
    write(S/'cache/site.json',dict(matched=matches,missed=missed,counts=total.tolist()))
    print('ready',len(matches),len(missed),total.tolist())


def evaluate(records,guesses,numeric,codes,extra=()):
    grouped=defaultdict(list)
    for i,r in enumerate(records):
        pair=(r,guesses[i],numeric[i])
        grouped['all'].append(pair);grouped[r['country']].append(pair)
    for r in extra:
        grouped['all'].append((r,None,None));grouped[r['country']].append((r,None,None))
    result={}
    for group,rows in grouped.items():
        stat={k:dict(tp=0,fp=0,fn=0,confusions=Counter())for k in codes}
        n=ok=0
        for r,pred,num in rows:
            truth=r['code']
            if truth and truth==pred:
                stat[truth]['tp']+=1
            else:
                if truth:
                    stat[truth]['fn']+=1
                    stat[truth]['confusions'][pred or 'missed']+=1
                if pred:
                    stat[pred]['fp']+=1
            if truth=='max_speed' and r['number'] is not None:
                n+=1
                ok+=int(truth==pred and r['number']==num)
        total={v:sum(stat[c][v]for c in codes if c not in ('Other','Hard_recog')) for v in ('tp','fp','fn')}
        result[group]=dict(frames=len({r['sha']for r,_,_ in rows}),classes=stat,number_n=n,number_ok=ok,
                           gt=total['tp']+total['fn'],**total)
    return result


def score():
    import torch
    torch.set_num_threads(4)
    done=read(S/'run/done.json')
    check(sha(S/'run/final.pt')==done['sha'] and sha(S/'run/scores.npy')==done['scores'],'weights')
    model=torch.load(S/'run/final.pt',weights_only=True,map_location='cpu')
    codes,speeds=done['codes'],done['speeds']
    n=len(codes)
    m=net(n,len(speeds))
    m.load_state_dict(model['weights']);m.eval()
    in_data=read(S/'cache/site.json')
    x=np.load(S/'cache/site.npy',mmap_mode='r')
    runs=[]
    with torch.inference_mode():
        for start in range(0,len(x),96):
            pred=m(normalize(torch.from_numpy(x[start:start+96].copy())))
            runs.append(torch.cat([pred[:,:n].softmax(1),pred[:,n:].softmax(1)],1).numpy())
    z=np.concatenate(runs)
    np.save(S/'run/site-scores.npy',z)
    panels={}
    for title,records,scores,extra in [('crop',read(S/'cache/val.json'),np.load(S/'run/scores.npy'),[]),
            ('end_to_end',in_data['matched'],z,in_data['missed'])]:
        check(len(records)==len(scores) and np.all(np.isfinite(scores)),'prediction coverage')
        panels[title]=evaluate(records,[codes[i]for i in scores[:,:n].argmax(1)],
                               [speeds[i]for i in scores[:,n:].argmax(1)],codes,extra)
        print(title,{k:v for k,v in panels[title]['all'].items() if k!='classes'})
    write(S/'run/report.json',dict(panels=panels,train_counts=read(S/'cache/ready.json')['inputs']['train']['counts'],
          taxonomy=read(S/'code/rc12_36.json')['classes'],checkpoint=done['sha'],site_counts=in_data['counts'],
          human_verified=False,role='validation_only'))


if __name__=='__main__':
    config()
    if sys.argv[1]=='site':site_cache()
    elif sys.argv[1]=='score':score()
