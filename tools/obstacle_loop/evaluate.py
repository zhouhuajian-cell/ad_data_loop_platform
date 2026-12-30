from core import *
from pathlib import Path
import csv,sys,sqlite3,os
PIN='3df4ada6b4dad6d657868f2fdf7faecfb34dcfccf3a25c4b82079064718524c8'
INDEX=Path('/data/avsynth/state/visual-country-v1')
CATS=['pedestrian','rider','motorcycle','car','truck']
NAMES=['行人','骑行人','摩托车','汽车','卡车']
ARMS=['base','multi','strict']
def read(p):return json.loads(Path(p).read_bytes())
def save(p,v):
    data=json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)
    if p.exists():
        if p.read_text()!=data:raise ValueError('immutable artifact changed')
    else:
        with p.open('x') as f:f.write(data)
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,header,data):
    import io
    s=io.StringIO();w=csv.writer(s);w.writerow(header);w.writerows(data)
    raw=s.getvalue().encode('utf-8-sig')
    if not p.exists():
        with p.open('xb') as f:f.write(raw)
    elif p.read_bytes()!=raw:raise ValueError('report drift')
def freeze(path,ref,records,policy):
    versions={f:digest(f) for f in ['core.py','detect.py','evaluate.py','sample.py','more.py','panel.json','supp.json']}
    return dict(tool=versions,weight=PIN,model='YOLOv8x',resolution=[960,1280],iou=.50,review_source=policy,
                labels=digest(path),country_list=sorted(p.stem for p in (INDEX/'db').glob('??.sqlite')),
                taxonomy=CATS,arms=ARMS,frame_count=len(ref),scope='near-v1',outputs=key(records),
                runtime=dict(ultralytics='8.4.130',torch='2.4.1+cu121',device='cpu',precision='float32'))
def replay(path,policy='assistant_visual'):
    entries=read('panel.json')['rows']+read('supp.json')['rows']
    mapping={r['sha']:r for r in entries}
    if len(mapping)!=len(entries):raise ValueError('duplicate frame')
    ref=read(path)
    if not ref:raise ValueError('empty panel')
    data={};splits={};preds={}
    for sha,r in ref.items():
        row=mapping[sha]
        if not (r['source']==policy and r['scope']=='near-v1' and r['country']==row['country'] and r['id']==row['id'] and r['arm']==row['arm']):raise ValueError('binding')
        if not row['path'].startswith('/mnt/logs_new/') or '/'+r['country']+'/' not in row['path']:raise ValueError('source')
        if r['split'] not in ('dev','audit') or r['split']!=('audit' if 'random' in row['arm'] else 'dev'):raise ValueError('split')
        if splits.setdefault(row['segment'],r['split'])!=r['split']:raise ValueError('segment leakage')
        if digest(Path('images')/(sha+'.jpg'))!=sha:raise ValueError('image')
        if policy=='human' and (set(r['complete'])!=set(CATS) or not r['reviewer']):raise ValueError('human coverage')
        for c,b in r['gt']:
            if not scope(b,c):raise ValueError(('scope',r['id'],c,b))
        parts=[]
        for size in [960,1280]:
            p=Path('results')/(sha+'-'+str(size)+'.json')
            obj=read(p)
            if (obj['sha'],obj['imgsz'],obj['weights'])!=(sha,size,PIN):raise ValueError('cache')
            parts.append(obj['boxes'])
        preds[sha]=parts
    manifest=freeze(path,ref,preds,policy)
    run=key(manifest)[:16];root=Path('versions')/run;root.mkdir(parents=True,exist_ok=True)
    save(root/'manifest.json',manifest)
    rows=[];conf=[];events=[];dev={}
    for arm in ARMS:
        stats=defaultdict(Counter);cm=defaultdict(Counter)
        for sha,r in ref.items():
            gt=r['gt'];pp=predict(arm,*preds[sha])
            counts,matrix,errors=score_frame(CATS,gt,r['ignore'],pp)
            for group in ['all',r['split']]:
                for cc in [r['country'],'ALL']:
                    cm[group,cc].update(matrix)
                    for c,v in counts.items():
                        stats[group,cc,c].update(v);stats[group,cc,'ALL'].update(v)
            for e in errors:
                event=dict(run=run,sha=sha,country=r['country'],arm=arm,partition=r['split'],source=policy,
                           state='pending_review' if policy!='human' else 'confirmed',training_eligible=False,**e)
                # Even confirmed audit frames stay frozen. Training needs independent approval and a new snapshot.
                events.append([key(event),event])
        for group in ['all','dev','audit']:
            for cc in ['ALL']+manifest['country_list']:
                for c,name in zip(CATS+['ALL'],NAMES+['合计']):
                    v=stats[group,cc,c]
                    vals=lambda a:['' if n is None else round(n,6) for n in a]
                    n=v['frames']//(len(CATS) if c=='ALL' else 1)
                    rows.append([run,policy,arm,group,cc,c,name,n]+([v[x] for x in ('gt','pred','tp','fp','fn')]+vals(pr(v))+[v[x] for x in ('img_gt','img_pred','img_tp','empty_fp')]+vals(pr(v,'img_'))+[v['ignored']] if n else ['']*16))
                for (truth,output),count in sorted(cm[group,cc].items()):conf.append([run,arm,group,cc,truth,output,count])
            v=stats[group,'ALL','ALL']
            print(arm,group,v['gt'],v['pred'],v['tp'],v['fp'],v['fn'],pr(v),flush=True)
            if group=='dev':dev[arm]=(pr(v)[2] or 0,-v['fp'],-ARMS.index(arm))
    selected=max(dev,key=dev.get)
    save(root/'choice.json',dict(selected=selected,basis='dev_micro_f1_then_min_fp_then_base',published=False,train=False))
    write(root/'pr.csv',['版本','参考来源','策略','分组','国家','编码','类别','图片数','真值框','预测框','TP','FP','FN','框P','框R','框F1','正图','预测正图','命中正图','负图误报','图P','图R','图F1','忽略预测'],rows)
    write(root/'confusion.csv',['版本','策略','分组','国家','真值','预测','数量'],conf)
    save(root/'errors.local',events)
    save(root/'checksums.json',{p.name:digest(p) for p in sorted(root.iterdir()) if p.name!='checksums.json'})
    print(run,selected,len(events));return run
if __name__=='__main__':replay('review/v1.local')
