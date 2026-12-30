"""Train only on the separately approved, exhaustive human review pool."""
import re,sys,contextlib,csv
from train import *
from heads import metrics
P=Path('/data/avsynth/experiments/obstacle-loop-20261230')
def partition(records,approvals,classes):
    reserved={group(r['segment']) for r in records.values() if 'random' in r['arm']}
    by={}
    for a in approvals:
        h=a['sha']
        if h in by:raise ValueError('duplicate approval')
        by[h]=a
    data=[]
    for h,r in sorted(records.items()):
        if r.get('withdrawn') or r['source']!='human' or not r['reviewer'].strip():continue
        if r['sha']!=h or set(r['complete'])!=set(classes) or r['scope']!='near-v1' or r['ignore']:continue
        g=group(r['segment'])
        if 'random' in r['arm']:s='test'
        elif g in reserved:continue
        elif int(key(g)[:8],16)%4==0:s='dev'
        else:
            a=by.get(h)
            if not a or r.get('approve_training') is not True:continue
            if any(r[k]!=a[k] for k in ('gt','segment','country','revision')):raise ValueError('approval drift')
            s='train'
        present=set(k for k,b in r['gt'])
        if not present<=set(classes):raise ValueError('unknown class')
        data.append((h,r['country'],s,[int(c in present) for c in classes]))
    return data

def approved():
    from rank_heads import connect,VER,stamp,checkpath
    cfg=load('protocol.json')
    revision=load(P/'human/current.json')['version']
    if not re.fullmatch('[a-f0-9]{64}',revision):raise ValueError('human revision')
    folder=P/'human'/revision
    m=load(folder/'manifest.json')
    if revision!=m['revision']:raise ValueError('review version')
    cfg.update(schema='near-v1-image-presence',review='human',labels='presence from complete near-v1 boxes; ignored images excluded')
    sources={}
    for f in [P/'panel.json',P/'supp.json',*sorted((P/'batches').glob('*.json'))]:
        for row in load(f)['rows']:
            if row['sha'] in sources:raise ValueError('duplicate panel frame')
            sources[row['sha']]=row
    for h,r in m['accepted'].items():
        src=sources[h]
        if (src['segment'],src['country'])!=(r['segment'],r['country']):raise ValueError('source mismatch')
        r['arm']=src['arm']
    trainset=partition(m['accepted'],load(folder/'approved.local'),cfg['classes'])
    if not trainset:return dict(state='blocked_no_eligible_reviews',published=False)
    reserved={group(row['segment']) for row in sources.values() if 'random' in row['arm']}
    trainset=[t for t in trainset if t[2]=='test' or group(sources[t[0]]['segment']) not in reserved]
    if not trainset:return dict(state='blocked_incomplete_splits',published=False)
    x=[];y=[];splits=[];ids=[]
    with contextlib.ExitStack() as stack:
        dbs={}
        for h,cc,s,labels in trainset:
            if cc not in dbs:dbs[cc]=stack.enter_context(contextlib.closing(connect(cc)))
            r=m['accepted'][h]
            row=dbs[cc].execute('select path,stamp,vector from frames where sha=? and segment=? and vector is not null limit 1',(h,r['segment'])).fetchone()
            if not row or stamp(checkpath(row[0]))!=row[1]:return dict(state='blocked_missing_or_stale_vector',published=False)
            import visual_sq8
            db=dbs[cc]
            if visual_sq8.get(db):
                try:raw=visual_sq8.training_vector(db,h)
                except ValueError:return dict(state='blocked_missing_original_fp16',published=False)
            else:raw=row[2]
            x.append(np.frombuffer(raw,dtype='<f2').astype('f'))
            y.append(labels);splits.append(s);ids.append(h)
    x=np.stack(x);y=np.asarray(y);s=np.asarray(splits)
    if set(s)!=set(['train','dev','test']):return dict(state='blocked_incomplete_splits',published=False)
    text=np.load(P/'prompts.npz',allow_pickle=False)
    if str(text['model'])!=VER or digest(P/'prompts.npz')!='7f2e8a950e7d637f216d207973c2821ae5e0087596b2aa1c44a5bfa193ec1f32':raise ValueError('prompt contract')
    tr=s=='train';dev=s=='dev';test=s=='test'
    w,report=fit(x[tr],y[tr],x[dev],y[dev],text['text'],cfg)
    if not any(c['trained'] and c['calibrated'] for c in report):return dict(state='blocked_class_support',published=False)
    manifest=dict(encoder=VER,protocol=cfg,human_revision=revision,labels=key(trainset),features=sha(x.tobytes()),
                  source_model=m['run'],counts={a:int((s==a).sum()) for a in sorted(set(s))},
                  files={p:digest(p) for p in ['heads.py','approved.py','train.py']},numpy=np.__version__)
    version=key(manifest)[:16];d=V/version;d.mkdir(exist_ok=True,parents=True)
    buf=io.BytesIO();np.save(buf,w,allow_pickle=False);put(d/'weights.npy',buf.getvalue())
    save(d/'model.json',dict(version=version,sha256=digest(d/'weights.npy'),manifest=manifest,selection=report,
          variants=['text','ridge','selected'],published=False))
    evals=[]
    for arm,v in enumerate(['text','ridge','selected']):
        scores=predict(x[test],w,arm)
        countries=np.asarray([r[1] for r in trainset])[test]
        for cc in ['ALL']+sorted(set(countries)):
            z=(countries==cc) if cc!='ALL' else np.ones(test.sum(),dtype=bool)
            for j,c in enumerate(cfg['classes']):
                evals.append(dict(country=cc,category=c,variant=v,**metrics(y[test,j][z],scores[z,j],w[j,arm,-1])))
    save(d/'human_evaluation.json',evals)
    return dict(version=version,state='candidate',published=False)
if __name__=='__main__':print(approved())
