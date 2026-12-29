"""Fit a regularized candidate recheck on the non-target transfer panel only."""
from rc15_measure import *


def attrs(row,sc):
    lookup={tuple(b):i for i,b in enumerate(row['boxes'])}
    for b,q,feat in row['pool']:
        i=lookup[tuple(b)]
        data=[*feat,math.log((q+.0001)/(1.0001-q))]
        for k in ['base','whole']:
            z=sc[k][i]
            data.extend([float(z[0]),float(z.max()),float(np.sum(z*z))])
        data+=list(3.*sc['embedding'][i])
        yield b,data


def samples(name):
    x=np.load(ROOT/'visual'/(name+'.npy'))
    ptr=0
    for row,t,s in datasets(name):
        n=len(row['boxes'])
        s['embedding']=x[ptr:ptr+n]
        ptr+=n
        yield row,t,s
    check(ptr==len(x),'embedding count')


def fit():
    x=[];y=[]
    for row,t,sc in samples('transfer'):
        if t.get('missing') or t['bad'].get('invalid'):continue
        gt=[g[0]for g in t['gt']]
        for b,feat in attrs(row,sc):
            if short_side(b)<20:continue
            ov=max([iou(b,c)for c in gt]or[0])
            if any(iou(b,c)>.30 for c in t['ignore']):continue
            x.append(feat);y.append(int(ov>=.5))
    x=np.array(x);y=np.array(y)
    avg=x.mean(0);sigma=x.std(0).clip(.35)
    A=np.c_[np.ones(len(y)),(x-avg)/sigma]
    w=np.zeros(A.shape[1])
    reg=np.diag([0.]+[18.]*(len(w)-1))
    for _ in range(32):
        p=1/(1+np.exp(-np.clip(A@w,-26,26)))
        g=A.T@(p-y)+reg@w
        delta=np.linalg.solve(A.T@((p*(1-p))[:,None]*A)+reg,g)
        w-=delta
        if np.max(abs(delta))<1e-6:break
    coef=w[1:]/sigma
    return dict(n=len(y),weights=coef.tolist(),bias=float(w[0]-avg@coef))


def apply(row,sc,cfg):
    result=[]
    for b,x in attrs(row,sc):
        score=cfg['bias']+float(np.dot(x,cfg['weights']))
        result.append([b,1/(1+math.exp(-min(40,max(-40,score))))])
    return result


def proposed(row,threshold,method='D'):
    if method in ('M','J'):return row[method]
    small=[r for r in row['M'] if short_side(r[0])<24]
    pool=row['D'] if method=='D' else row['pool']
    return small+[[b,s] for b,s,*_ in pool if s>=threshold and short_side(b)>=24 and
                   all(iou(b,r)<.48 for r,_ in small)]


def stats(data):
    return ' '.join(brief(data['all']['combined'][c])for c in ['DETECT','BUSINESS','WARN','RARE'])


def calibrate():
    local()
    cfg=fit()
    save(ROOT/'visual-detector.json',cfg)
    modes={'M':('M',0),'J':('J',0)}
    for name in ('D','pool'):
        for i in range(20,96,5):modes[name+str(i)]=(name,i/100)
    scores=defaultdict(lambda:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))))
    choices=['base','RC14','speed','ensemble:0.5','blend:0.5','fullreal:0.50','fullextended:0.5','fullcontrol:0.5','fullprobe:0.5']
    for row,t,sc in samples('cal'):
        row['D']=apply(row,sc,cfg)
        y={k:dict(zip(map(tuple,row['boxes']),labels(sc,k,row['boxes'])))for k in choices}
        for k,(which,cut) in modes.items():
            det=proposed(row,cut,which)
            for route in (choices if k=='J' else ['speed']):
                update(t,det,y[route],scores[k+' '+route][row['country']],Counter())
    out={k:summarize(q) for k,q in scores.items()}
    save(ROOT/'visual-selection.json',out)
    for k,v in out.items():print(k,stats(v))


if __name__=='__main__':calibrate()
