"""Development-only secondary rankers with the independent higher capacity visual encoder."""
from rc15_choose import *
from scipy.optimize import minimize
G=ROOT/'giant'


def visual_rows(name):
    giant=np.load(G/(name+'.npy'),mmap_mode='r')
    ptr=0
    for row,t,s in streams(name):
        n=len(row['boxes'])
        s['giant']=giant[ptr:ptr+n].astype('f')
        ptr+=n
        yield row,t,s
    check(len(giant)==ptr,'embedding correspondence')


def matrix(row,s):
    vals=[]
    for b,i,v in features(row,s):
        # Preserve regional proposal features and both visual families. No GT or country.
        vals.append(np.r_[v[:36],v[36:]*.6,s['giant'][i]*6])
    return np.asarray(vals,dtype='f')


def train():
    data=[];labels=[]
    for row,t,s in visual_rows('transfer'):
        if not row['pool'] or t['bad'].get('invalid') or t['missing']:continue
        X=matrix(row,s)
        for xi,(b,*_) in zip(X,row['pool']):
            if any(iou(b,c)>.3 for c in t['ignore']):continue
            v=max([iou(b,r[0])for r in t['gt']]+[0])
            data.append(xi);labels.append(int(v>=.5))
    X=np.stack(data);labels=np.array(labels,dtype='f')
    m=X.mean(0);scale=X.std(0).clip(.4)
    X=(X-m)/scale
    params=[]
    for reg in [45,200]:
        def obj(w):
            a=w.astype('f')
            z=X@a[:-1]+a[-1]
            v=expit(z)-labels
            loss=(np.logaddexp(0.,z.astype('d'))-labels*z).sum()+reg*np.dot(a[:-1],a[:-1])/2
            return loss,np.r_[X.T@v+reg*a[:-1],v.sum()].astype('d')
        z=minimize(obj,np.zeros(X.shape[1]+1),jac=True,method='L-BFGS-B',options={'maxiter':100})
        check(np.isfinite(z.fun),'fit')
        print('fitted',z.success,z.nit,round(z.fun,2))
        params.append(z.x.astype('f'))
    with (G/'params.npz').open('xb')as f:np.savez(f,weights=np.stack(params),mean=m,scale=scale)


def scored(name):
    ranker=dict(np.load(PATH/'detectors.npz'))
    big=dict(np.load(G/'params.npz'))
    region=read(CAB/(name+'.json'))
    weights=big['weights']
    for row,t,s in apply_rank(visual_rows(name),ranker):
        revise(row,region[row['sha']])
        if row['pool']:
            xy=(matrix(row,s)-big['mean'])/big['scale']
            vals=expit(xy@weights[:,:-1].T+weights[:,-1])
            row['scores']=[]
            for (_,orig,adj,support),v in zip(row['geo'],vals):
                d=float(v.mean())
                full=.45*orig+.55*d
                row['scores'].append(dict(small=(orig+adj)/2,large=d,hybrid=full,
                                            context=(full+adjust(full,support))/2))
        else:row['scores']=[]
        yield row,t,s


def take(row,kind,threshold):
    if kind in ('J','M'):return row[kind]
    small=[r for r in row['M'] if short_side(r[0])<24]
    kept=[]
    for p,(b,*_) in zip(row['scores'],row['pool']):
        if short_side(b)>=24 and p[kind]>=threshold and all(iou(b,s)<.48 for s,_ in small):
            kept.append([b,p[kind]])
    return small+kept


def calibrate_all():
    table=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))))
    for row,t,s in scored('cal'):
        lab=dict(zip(map(tuple,row['boxes']),recognize(s,row['boxes'],'fusion-guard')))
        for name in ['small','large','hybrid','context']:
            for k in range(50,90,2):
                ds=take(row,name,k/100)
                update(t,ds,lab,table[name+str(k)][row['country']],Counter())
    scores=[]
    for k,grp in table.items():
        v=summarize(grp)['all']['combined']
        a=pr(v['DETECT']);b=pr(v['BUSINESS'])
        scores.append(dict(name=k,det=a,biz=b,metric=min(a[0]/95,a[1]/90)))
    scores.sort(key=lambda q:q['metric'],reverse=True)
    for kind in ['small','large','hybrid','context']:print(next(q for q in scores if q['name'].startswith(kind)))
    save(G/'bench.json',scores)


if __name__=='__main__':
    local()
    if not (G/'params.npz').exists():train()
    calibrate_all()
