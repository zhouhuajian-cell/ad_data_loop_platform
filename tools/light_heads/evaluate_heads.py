import csv,sys
from train import *
from heads import metrics
def evaluate(version):
    panel,x,text=data()
    root=V/version
    meta,model=restore(root,panel['version'])
    cfg=meta['manifest']
    if any(digest(D/f)!=v for f,v in cfg['inputs'].items()):raise ValueError('panel changed')
    if any(digest(f)!=v for f,v in cfg['files'].items()):raise ValueError('source changed')
    ids,y=labeled(panel,load(D/'test.json'),'test')
    out=[];events=[];totals={}
    for arm,variant in enumerate(meta['variants']):
        scores=predict(x[ids],model,arm)
        for cc in ['ALL']+sorted({panel['rows'][i]['cc'] for i in ids}):
            choose=np.array([cc=='ALL' or panel['rows'][i]['cc']==cc for i in ids])
            for j,c in enumerate(panel['classes']):
                mask=choose & (y[:,j]>=0)
                t=model[j,arm,-1]
                m=metrics(y[mask,j],scores[mask,j],t)
                out.append(dict(country=cc,category=c,variant=variant,unknown=int(choose.sum()-mask.sum()),**m))
                if cc=='ALL':
                    print(variant,c,m['positives'],m['hits'],m['budget'],round(m['ap'],3) if m['ap'] else None)
                    if arm==2 and np.isfinite(t):
                        for i,label,s in zip(ids[mask],y[mask,j],scores[mask,j]):
                            if label!=int(s>=t):
                                r=panel['rows'][i]
                                events.append(dict(sha=r['h'],category=c,country=r['cc'],kind='FP' if s>=t else 'FN',score=float(s),
                                              threshold=float(t),scope='image',training_eligible=False,source='assistant_visual',split='test'))
            rows=[r for r in out if r['country']==cc and r['variant']==variant]
            z={k:sum(r.get(k,0) for r in rows) for k in ['n','positives','budget','hits','tp','fp','fn','unknown']}
            z['macro_ap']=float(np.mean([r['ap'] for r in rows if r['ap'] is not None]))
            totals[cc,variant]=z
    for (cc,v),s in totals.items():print(cc,v,s)
    fields=['country','category','variant','n','unknown','positives','ap','budget','hits','recall_at_budget','tp','fp','fn','precision','recall','f1']
    buf=io.StringIO()
    writer=csv.DictWriter(buf,fieldnames=fields);writer.writeheader();writer.writerows(out)
    put(root/'metrics.csv',buf.getvalue().encode('utf-8-sig'))
    save(root/'review.local',events)
    save(root/'evaluation.json',dict(version=version,test_n=len(ids),test_sha=digest(D/'test.json'),
        model_sha=digest(root/'model.json'),evaluation_code=digest(__file__),summary={cc+'_'+v:s for (cc,v),s in totals.items()},
        report_sha=digest(root/'metrics.csv'),review_sha=digest(root/'review.local'),review_count=len(events)))
if __name__=='__main__':evaluate(sys.argv[1])
