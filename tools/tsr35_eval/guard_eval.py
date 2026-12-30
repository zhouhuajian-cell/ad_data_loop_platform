from fit import *
def conservative(rows,model):
    out=[]
    for (b,q,old,label,p),(_,_,_,_,f) in zip(propose(rows,model),rows):
        if q is not None and old=='Other' and (f[15]<.5 or f[19]<5/6 or f[22]>.25):
            label='Other'
        out.append((b,q,old,label,p))
    return out
def score_one(raw,model):
    results={}
    for name,rule in [('original',base),('only_add',(.90,2,0)),('guarded',(.90,.60,0)),('review',(.80,.60,0))]:
        gains=[]
        data=[]
        for sha,c,g,rows in raw:
            candidates=conservative(rows,model) if name=='guarded' else propose(rows,model)
            data.append((sha,c,g,candidates))
            det,v=infer(candidates,*rule)
            before,v0=infer(candidates,*base)
            def evaluate(det,v):
                order,_=rank({'front':[u[0] for u in g['gt']],'ignore':g['ignore']},[dict(box=b,score=q)for b,q in det])
                matches=match(order,.5)
                return {i:v[tuple(b)] for i,(_,b,_) in zip(matches,order) if i is not None},sum(i is None and v[tuple(b)]!='Other' for i,(_,b,_) in zip(matches,order))
            prev,fp=evaluate(before,v0);latest,fpnew=evaluate(det,v)
            change=Counter(fp=fpnew-fp)
            for i,h in enumerate(g['gt']):
                a=prev.get(i,'miss');b=latest.get(i,'miss')
                if a==b:continue
                if b==h[1]:change['added' if a=='miss' else 'fixed']+=1
                elif b!='miss':change['wrong']+=1
                if a==h[1]:change['lost']+=1
            gains.append(change)
        stats=score(data,rule)
        stats['changes']=dict(sum(gains,Counter()))
        results[name]=stats
    return results
if __name__=='__main__':
 model=dict(np.load('model.npz'))
 for s in sys.argv[1:]:
    raw=read('hold')+read('auxiliary') if s=='cross' else read(s)
    if s not in ('cal','extended'):
        assert not {x[0] for x in raw}&{x[0] for k in ['cal','transfer'] for x in read(k)}
    results=score_one(raw,model)
    for k,r in results.items():
        print(s,k,metrics(r),r['changes'],flush=True)
    Path(s+'.json').write_text(json.dumps(results))
