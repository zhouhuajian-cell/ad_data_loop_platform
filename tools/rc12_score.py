"""Score two training-matched arms and the immutable RC10M reference."""
from pathlib import Path
import json,sys,argparse,csv
import numpy as np
from rc11_common import check,digest,key,WEIGHTS_SHA,POLICY_SHA,PANEL_SHA,save
from rc11_collect import fetch
from rc11_metrics import run
from rc11_first_contrast import comparison

R=Path('/data/models/tsr_sign_global/runs/rc12_small_20261229/seed20261229')
LABELS=dict(AT='奥地利',BR='巴西',CZ='捷克',DE='德国',ID='印度尼西亚',RO='罗马尼亚',RU='俄罗斯',SK='斯洛伐克',TH='泰国',micro='九国合计')
def read(p):
    return json.loads(p.read_bytes())

def collect(private,arm,panels,host):
    root=private/'rc12'
    m=private/'metrics'
    if arm=='M':
        return m/'ref-v2'
    folder=root/'evidence'/arm
    raw=folder/'predictions'
    if host:
        fetch(host,R/arm,['done.json','identity.json','final.pt'],folder)
        fetch(host,R/arm/'predictions',['identity.json']+[k+s for k in panels for s in ('.jsonl','.done.json')],raw)
    identity=read(folder/'identity.json')
    done=read(folder/'done.json')
    pred=read(raw/'identity.json')
    stats=done['stats']
    check(identity['parent']==WEIGHTS_SHA and identity['arm']==pred['arm']==arm and
          identity['mode']=='fit' and done['stamp']==key(identity) and pred['weight']==done['weight']==digest(folder/'final.pt')
          and stats['samples']==stats['total']==12288 and stats['updates']==384 and stats['counts']['negative']==258
          and stats['counts']['sim']==(2600 if arm=='S' else 0) and not pred['smoke'] and
          pred['panel']==PANEL_SHA and pred['policy']==POLICY_SHA,'unexpected training')
    for p in panels:
        meta=read(raw/(p+'.done.json'))
        check(meta['identity']==key(pred) and meta['sha']==digest(raw/(p+'.jsonl')),'prediction drift')
    target=root/('scores-'+str(len(panels)))/arm
    if not target.exists():
        run(m/'panels1',m/'config/countries.json',raw,target,selected_panels=panels)
    summary=read(target/'summary.json')
    check(all(digest(target/f)==d for f,d in summary['files'].items()),'score drift')
    for p in panels:
        check(summary['panels'][p]['predictions_sha256']==digest(raw/(p+'.jsonl')),'stale score')
        group=summary['panels'][p]['micro']
        print(p,arm,*[round(group[k][v]*100,3) for k,v in (('image','p'),('image','r'),('box','p'),('box','r'),('small24','r'))],group['box']['fp'])
    return target

def report(private,inputs,out,panels):
    groups=read(private/'check/split-v2.json')['panel_groups']
    summaries={a:read(p/'summary.json')['panels'] for a,p in inputs.items()}
    rows={a:[json.loads(l)for l in (p/'frames.jsonl').read_bytes().splitlines()]for a,p in inputs.items()}
    csvrows=[]; intervals={}
    fmt=lambda x: None if x is None else round(100*x,4)
    for p in panels:
        by={k:{x['sha']:x for x in rows[a]if x['panel']==p} for k,a in zip('MAC','MHS')}
        ids=groups[p] or {s:s for s in by['M']}
        intervals[p]=comparison(by,ids)
        for cc in LABELS:
            def get(a):
                r=summaries[a][p]
                return r['micro'] if cc=='micro' else r['countries'][cc]
            for arm in 'MHS':
                z=get(arm)
                for k in ('image','box'):
                    r=z[k]
                    def d(ref,v):
                        other=get(ref)[k][v]
                        return fmt(r[v]-other) if r[v] is not None and other is not None else None
                    csvrows.append([p,cc,LABELS[cc],z['n'],arm,k,r['tp'],r['fp'],r['fn'],fmt(r['p']),fmt(r['r']),
                                    d('M','p'),d('M','r'),d('H','p'),d('H','r'),fmt(z['small16']['r']),fmt(z['small24']['r']),
                                    z['small24']['fp'],z['empty_fp']])
    out.mkdir(parents=True,exist_ok=False)
    save(out/'summary.json',dict(panels={p:{a:summaries[a][p] for a in 'MHS'}for p in panels},intervals=intervals))
    with (out/'九国对照.csv').open('x',encoding='utf-8-sig',newline='')as f:
        w=csv.writer(f)
        w.writerow(['面板','国家','名称','图数','组','层级','TP','FP','FN','P%','R%','P较原版百分点','R较原版百分点','P较H百分点','R较H百分点','小于16像素召回%','小于24像素召回%','小于24误框','空帧误报'])
        w.writerows(csvrows)

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('private',type=Path)
    ap.add_argument('--arms',default='MHS')
    ap.add_argument('--host')
    ap.add_argument('--native',action='store_true')
    ap.add_argument('--out',type=Path)
    a=ap.parse_args()
    panels=['native'] if a.native else ['native','external']
    check(set(a.arms)<=set('MHS'),'invalid arm')
    paths={t:collect(a.private,t,panels,a.host)for t in a.arms}
    if a.out:report(a.private,paths,a.out,panels)
