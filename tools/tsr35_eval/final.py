from retrieval import *
from candidate import Candidate
test=Candidate('model.npz')
def check(s):
 tab=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
 changes=Counter();flags=[];cases=[]
 for source in (['hold','auxiliary'] if s=='cross' else [s]):
    rows,x=embed(source);off=0
    for (sha,c,t,rs),r in zip(read(source),rows):
        assert sha==r['sha']
        n=len(r['boxes'])
        result,review,fixed=test.decide(rs,r['boxes'],x[off:off+n]);off+=n
        det=[(b,q) for b,q,lab in result]
        labels={tuple(b):lab for b,q,lab in result}
        update(t,det,labels,tab[c],Counter())
        changes['review']+=len(review)
        changes['fixed']+=len(fixed)
        old={tuple(b):lab for b,q,lab,_,_ in rs if q is not None}
        changes['extra']+=len(det)-len(old)
        assert set(old)<=set(labels)
        for b,q,lab in result:
            if old.get(tuple(b))!=lab:cases.append([sha,c,b,old.get(tuple(b)),lab])
        for b,a,z in review:flags.append([sha,c,b,a,z])
    assert off==len(x)
 summary=summarize(tab)
 orig=load(s+'.json')['original']
 for k in CODES[:35]:
    a,b=orig['all']['all'][k],summary['all']['all'][k]
    assert a['gt']==b['gt']
 print(s,dict(changes),metrics(orig),metrics(summary),[k for k in CODES[:35] if orig['all']['all'][k]['tp_gt']>summary['all']['all'][k]['tp_gt']],flush=True)
 Path(s+'-final.json').write_text(json.dumps(dict(before=orig,after=summary,changes=changes)))
 Path(s+'-review.local').write_text(json.dumps(dict(changed=cases,review=flags)))
for s in sys.argv[1:]:check(s)
