from retrieval import *
def augment_checked(s,model,limit=.8,votes=5):
    raw=prep(read(s),model)
    rows,_=embed(s)
    nn=np.load(s+'-knn.npy')
    offset=0;data=[]
    for (sha,c,t,rs),r in zip(raw,rows):
        assert sha==r['sha']
        det=[]
        for b,q,old,label,p in rs:
            if q is None:
                k,v,ratio,mx=nn[offset+r['boxes'].index(b)]
                if label!=CODES[int(k)] or v<votes or ratio<.70 or p<limit:continue
            det.append((b,q,old,label,p))
        data.append((sha,c,t,det));offset+=len(r['boxes'])
    assert offset==len(nn)
    return data
if __name__=='__main__':
 model=dict(np.load('model.npz'))
 for s in sys.argv[1:]:
    x=load(s+'.json')
    sets=['hold','auxiliary'] if s=='cross' else [s]
    for p,n in [(.8,5),(.85,6),(.75,4)]:
        data=[]
        for sub in sets:data.extend(augment_checked(sub,model,p,n))
        result=score(data,(0,2,0))
        key='checked'+str(n)
        x[key]=result
        print(s,key,metrics(result),metrics(result,'combined'),flush=True)
    Path(s+'.json').write_text(json.dumps(x))
