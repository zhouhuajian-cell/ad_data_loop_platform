"""Count sign and OCR losses by source size and separate location from semantics."""
from rc12_signnet import S,DATA,read,write,check,sha,config
from rc11_metrics import match,rank,pinned,COUNTRY_SHA,PANEL_SHA,checked
from collections import defaultdict,Counter
import numpy as np
import json
def band(box):
    edge=min(box[2]-box[0],box[3]-box[1])
    return 'near' if edge>=48 else 'medium' if edge>=24 else 'far'

def main():
    config()
    done=read(S/'run/done.json')
    codes=done['codes']
    numbers=done['speeds']
    truth=defaultdict(list)
    for t in read(S/'cache/val.json'):
        truth[t['sha']].append(t)
    source=S.parent.parent/'tsr-recovery-rc8-20261227/panels1'
    panel=pinned(source/'panels.json',PANEL_SHA)
    cfg=pinned(S/'code/countries.json',COUNTRY_SHA)
    targets=list(map(json.loads,checked(source/'site.jsonl',panel['panels']['site'])[0].splitlines()))
    dets={x['sha']:x['detections']for x in map(json.loads,(S/'code/site.jsonl').read_bytes().splitlines())}
    scores=np.load(S/'run/site-scores.npy')
    meta=read(S/'cache/site.json')['matched']
    position=0
    accum=defaultdict(Counter)
    cats=defaultdict(Counter)
    business=set(codes)-{'Other','Hard_recog'}
    for row in targets:
        cc=row['country']
        sid=row['sha']
        gt=truth[sid]
        cut=cfg['thresholds'].get(cc,cfg['generic'])
        labels=dict(row['labels'],front=[t['box'] for t in gt])
        keep=[d for d in rank(labels,dets[sid])[0]if d[0]>=cut]
        ids=match(keep,.50)
        located={}
        for d,k in zip(keep,ids):
            entry=meta[position]
            check(entry['sha']==sid and entry['box']==d[1] and entry['code']==(gt[k]['code']if k is not None else None),'order')
            prob=scores[position]
            pred=codes[int(np.argmax(prob[:len(codes)]))]
            value=numbers[int(np.argmax(prob[len(codes):]))]
            position+=1
            if k is not None: located[k]=(pred,value)
            if pred not in business:continue
            for group in ('all',cc):
                cell=accum[(group,band(d[1]))]
                cell['pred']+=1
                cell['tp_pred']+=int(k is not None and gt[k]['code']==pred)
        for k,t in enumerate(gt):
            if t['code'] not in business:continue
            a,b=located.get(k,(None,None))
            for group in ('all',cc):
                cell=accum[(group,band(t['box']))]
                cell['gt']+=1
                cell['located']+=int(a is not None)
                cell['tp_gt']+=int(a==t['code'])
                if t['code']=='max_speed' and t['number'] is not None:
                    cell['speed']+=1
                    cell['speed_ok']+=int(a==t['code'] and b==t['number'])
            if band(t['box'])!='far':
                cell=cats[t['code']]
                cell['gt']+=1;cell['located']+=int(a is not None);cell['correct']+=int(a==t['code'])
    check(position==len(scores),'coverage')
    total=sum([v for (c,b),v in accum.items()if c=='all'],Counter())
    ref=read(S/'run/report.json')['panels']['end_to_end']['all']
    check(total['tp_gt']==total['tp_pred']==ref['tp'] and total['gt']==ref['gt'],'report drift')
    result={cc:{k:dict(accum[(cc,k)])for k in ('near','medium','far')}for cc in sorted({c for c,b in accum})}
    write(S/'run/bands.json',dict(group=result,classes=dict(cats),reference=sha(S/'run/report.json')))
    print(result['all'])
if __name__=='__main__':main()
