from fit import *
from pathlib import Path
def embed(s):
    if s=='unseen':
        ids=splits()
        return [r for r in index('unseen_atcz') if r['sha'] in ids],np.load('unseen.npz')['features']
    if s=='stratified':
        ids=set(load('selected.json'));rows=index('site')
        good=np.repeat([r['sha'] in ids for r in rows],[len(r['boxes']) for r in rows])
        return [r for r in rows if r['sha'] in ids],np.load(ROOT/'detail/site-crop.npy',mmap_mode='r')[good]
    return index(s),np.load(ROOT/'detail'/(s+'-crop.npy'),mmap_mode='r')
def features(s):
    refs=np.load(ROOT/'detail/train-crop.npy')
    labels=load(ROOT/'detail/labels.json')
    ok=np.array([z['source']=='train' for z in labels])
    cats=np.array([CODES.index(z['code']) for z in labels])[ok]
    refs=refs[ok]
    r,x=embed(s)
    cent=refs.mean(0)
    def norm(z):
        y=z-cent
        return y/np.maximum(np.linalg.norm(y,axis=1,keepdims=True),1e-6)
    train=norm(refs)
    target=norm(x)
    out=np.zeros((len(x),4),np.float32)
    for start in range(0,len(x),128):
        sim=target[start:start+128]@train.T
        ix=np.argpartition(-sim,7,axis=1)[:,:7]
        values=np.take_along_axis(sim,ix,axis=1)
        for j,(scores,cs) in enumerate(zip(values,cats[ix])):
            votes=np.bincount(cs,weights=np.exp(12*(scores-scores.max())),minlength=36)
            k=int(votes.argmax())
            out[start+j]=[k,np.sum(cs==k),votes[k]/votes.sum(),scores[cs==k].max()]
    np.save(s+'-knn.npy',out)
def validated(s,model):
    a=prep(read(s),model)
    rows,_=embed(s);out=np.load(s+'-knn.npy')
    ptr=0;data=[]
    for (sha,c,t,rs),row in zip(a,rows):
        assert sha==row['sha']
        preds=[]
        for b,q,old,label,p in rs:
            k,v,ratio,mx=out[ptr+row['boxes'].index(b)]
            if q is not None and old=='Other':
                if not (k==CODES.index(label) and v>=5 and ratio>=.80 and mx>.35 and p>=.45):label='Other'
            preds.append((b,q,old,label,p))
        data.append((sha,c,t,preds));ptr+=len(row['boxes'])
    assert ptr==len(out) and len(data)==len(a)
    return data
if __name__=='__main__':
 model=dict(np.load('model.npz'))
 for s in sys.argv[1:]:
    subsets=['hold','auxiliary'] if s=='cross' else [s]
    a=[]
    for sub in subsets:
        if not Path(sub+'-knn.npy').exists():features(sub)
        a.extend(validated(sub,model))
    z=load(s+'.json')
    before=z['only_add']
    after=score(a,(.90,0,0));z['support']=after
    print(s,metrics(before),metrics(after),[(k,after['all']['all'][k]['tp_gt']-before['all']['all'][k]['tp_gt'],after['all']['all'][k]['pred']-before['all']['all'][k]['pred']) for k in CODES[:35] if after['all']['all'][k]!=before['all']['all'][k]],flush=True)
    Path(s+'.json').write_text(json.dumps(z))
