"""Train proposal and category rankers on the non-target development sources only."""
from rc15_route import *
from scipy.optimize import minimize
from scipy.special import expit

PATH=ROOT/'detail'


def streams(split):
    crop=np.load(PATH/(split+'-crop.npy'),mmap_mode='r')
    wide=np.load(PATH/(split+'-wide.npy'),mmap_mode='r')
    offset=0
    for row,t,sc in samples(split):
        n=len(row['boxes'])
        sc.update(crop=crop[offset:offset+n],wide=wide[offset:offset+n])
        yield row,t,sc
        offset+=n
    check(offset==len(crop)==len(wide),'alignment')


def features(row,sc):
    idx={tuple(b):i for i,b in enumerate(row['boxes'])}
    for b,vector in attrs(row,sc):
        i=idx[tuple(b)]
        a=sc['crop'][i];c=sc['wide'][i]
        h=np.array(vector[:36])
        yield b,i,np.concatenate([h,sc['embedding'][i]*4,a*4,c*4])


def fit_model():
    x=[];y=[]
    for row,t,sc in streams('transfer'):
        if t.get('missing') or t['bad'].get('invalid'):continue
        for b,i,v in features(row,sc):
            if any(iou(b,c)>.3 for c in t['ignore']):continue
            q=max([iou(b,g[0]) for g in t['gt']]+[0])
            x.append(v);y.append(int(q>=.5))
    X=np.array(x);y=np.array(y)
    mu=X.mean(0);sd=X.std(0).clip(.32)
    A=(X-mu)/sd
    def solve(a,b,l2):
        def obj(w):
            z=a@w[:-1]+w[-1]
            diff=expit(z)-b
            loss=(np.logaddexp(0,z)-z*b).sum()+l2*(w[:-1]@w[:-1])/2
            return loss,np.r_[a.T@diff+l2*w[:-1],diff.sum()]
        out=minimize(obj,np.zeros(a.shape[1]+1),method='L-BFGS-B',jac=True,options={'maxiter':160})
        print('fit',out.fun,out.nit,out.success)
        return out.x
    weights=[]
    for norm in (10,75,400):
        z=solve(A,y,norm)
        weights.append(z)
    f=PATH/'detectors.npz'
    with f.open('xb')as stream:np.savez(stream,weights=np.stack(weights),mu=mu,sd=sd)


def apply_rank(rows,cfg):
    for row,t,sc in rows:
        meta=list(features(row,sc))
        if not meta:
            row['rank']=[]
        else:
            a=np.stack([v for b,i,v in meta])
            z=(a-cfg['mu'])/cfg['sd']
            W=cfg['weights']
            q=expit(z@W[:,:-1].T+W[:,-1])
            row['rank']=[[b,*p]for (b,i,v),p in zip(meta,q)]
        yield row,t,sc


def dets(row,mode,cut=0.5):
    if mode in ('M','J'):return row[mode]
    small=[r for r in row['M'] if short_side(r[0])<24]
    p=[]
    for k,(b,*scores) in enumerate(row['rank']):
        if mode=='pool':v=row['pool'][k][1]
        elif mode=='avg':v=sum(scores)/3
        else:v=scores[int(mode)]
        if v>=cut and short_side(b)>=24 and all(iou(b,r)<.48 for r,_ in small):p.append([b,float(v)])
    return small+p


def score():
    cfg=dict(np.load(PATH/'detectors.npz'))
    table={}
    for mode in ['0','1','2','avg','pool']:
        table[mode]=[]
        for t in range(25,96,5):
            table[mode].append([t,defaultdict(lambda:defaultdict(Counter))])
    for row,t,sc in apply_rank(streams('cal'),cfg):
        pred=dict(zip(map(tuple,row['boxes']),labels(sc,'blend:0.5',row['boxes'])))
        for name,rows in table.items():
            for cut,stat in rows:
                update(t,dets(row,name,cut/100),pred,stat,Counter())
    summary={}
    for name,rows in table.items():
        summary[name]=[]
        for cut,v in rows:
            c=summarize({'cal':v})['all']['combined']
            dt=pr(c['DETECT']);biz=pr(c['BUSINESS'])
            summary[name].append(dict(threshold=cut,det=dt,business=biz,
                                 objective=min(dt[0]/95,dt[1]/90)))
        print(name,max(summary[name],key=lambda q:q['objective']))
    save(PATH/'calibration.json',summary)


if __name__=='__main__':
    local()
    fit_model()
    score()
