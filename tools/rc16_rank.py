"""Candidate evidence from two contextual views and frozen proposal features."""
from rc15_accept import *
from rc16_context import D
from rc15_detect import setup
from rc15_route import attrs
from rc15_rank import features
from scipy.optimize import minimize
from scipy.special import expit
from pathlib import Path

FIELDS16=['tight','mid','wide','local','meta']


def datasets16(name):
    # Load and align *without* opening any held-out XML.
    ix=read(ROOT/'cache'/name/'index.json')
    p=ROOT/'cache'/name
    check(sha((p/'eval.npz').read_bytes())==read(p/'verified.json')['digest'],'scores')
    a=np.load(p/'eval.npz')
    vis={k:np.load(loc,mmap_mode='r') for k,loc in [
        ('crop',PATH/(name+'-crop.npy')),('wide',PATH/(name+'-wide.npy')),
        ('embedding',ROOT/'visual'/(name+'.npy')),('giant',G/(name+'.npy'))]}
    c=np.load(D/(name+'-context.npy'),mmap_mode='r')
    base=a['base'];whole=a['whole']
    offset=0;n=0;meta=[];indices=[]
    for row in ix:
        nb=len(row['boxes'])
        part=slice(offset,offset+nb)
        scores={k:v[part] for k,v in vis.items()}
        scores.update(base=base[part],whole=whole[part])
        for b,i,v in features(row,scores):
            indices.append(offset+i)
            meta.append(v[:36])
            n+=1
        offset+=nb
    check(n==len(c) and offset==len(base),'coverage')
    return [vis['giant'][indices],c[:,0],c[:,1],np.hstack([vis[k][indices] for k in ('crop','wide','embedding')]),np.array(meta,dtype='f')]


def targets():
    # Use the exact membership of the previous non-target transfer partition.
    rows=read(ROOT/'cache/transfer/index.json')
    gt=read(ROOT/'locked/transfer.json')
    check(sha((ROOT/'locked/transfer.json').read_bytes())=='70a77ab1b651c4ebfd9271b8835d0fc43c254b5a3ed36b20ccdb4234eef1079e','transfer')
    check(len(rows)==len(gt)==1200,'transfer size')
    y=[]
    for r,t in zip(rows,gt):
        check(t['sha']==r['sha'] and r['country'] not in ('AT','CZ'),'hold leakage')
        for b,*_ in r['pool']:
            unknown=t['bad'].get('invalid') or t['missing'] or any(iou(b,w)>.3 for w in t['ignore'])
            nearest=max([iou(b,g[0]) for g in t['gt']]+[0])
            y.append(-1 if unknown else int(nearest>=.5))
    return np.array(y)


def prepare(x,stat=None):
    import torch
    cols=[torch.tensor(a,dtype=torch.float32,device='cuda') for a in x]
    if stat is None:stat=[(v.mean(0),v.std(0).clamp_min(.25)) for v in cols]
    data=[]
    for i,(v,(mu,sigma)) in enumerate(zip(cols,stat)):
        if i==4:
            data.append(((v-mu)/sigma).clamp(-5,5)/6)
        else:data.append(torch.nn.functional.normalize(v-mu,dim=1))
    return data,stat


def product(x,t):
    import torch
    m=[a@b.T for a,b in zip(x,t)]
    base=.43*m[0]+.25*m[1]+.16*m[2]+.16*m[3]
    lin=base+.3*m[4]
    texture=sum(w*z.square()for w,z in zip([.43,.25,.16,.16],m))
    nonlinear=.4*lin+.6*texture+.22*base*m[4]
    local=torch.exp((base-1)*3.5)+.2*lin
    return (lin,nonlinear,local)


def fit(train,Y):
    import torch
    kernels=product(train,train)
    pri=Y.mean()
    alphas=[]
    for k in kernels:
        w=[]
        k=(k+k.T)/2
        for reg in (.16,.72):
            matrix=k.clone()
            matrix.diagonal().add_(reg)
            coef=torch.cholesky_solve((Y-pri)[:,None],torch.linalg.cholesky(matrix))
            w.append(coef[:,0])
        alphas.append(torch.stack(w,1))
    return alphas,pri


def main(names):
    setup()
    from rc11_common import lease,guard
    import torch
    with lease(),torch.inference_mode():
        torch.backends.cuda.matmul.allow_tf32=False
        Y=targets()
        train,stat=prepare([v[Y>=0] for v in datasets16('transfer')])
        label=torch.tensor(Y[Y>=0],dtype=torch.float32,device='cuda')
        weights,pri=fit(train,label)
        print('trained',len(label),int(label.sum()),guard())
        for name in names:
            test,_=prepare(datasets16(name),stat)
            parts=[]
            for i in range(0,len(test[0]),256):
                kernels=product([v[i:i+256] for v in test],train)
                parts.append(torch.cat([k@a+pri for k,a in zip(kernels,weights)],1).cpu().numpy())
            result=np.concatenate(parts)
            check(np.isfinite(result).all(),'finite')
            dest=D/(name+'-scores.npy')
            with dest.open('xb') as f:np.save(f,result)
            print('scored',name,len(result),sha(dest.read_bytes()),guard())


if __name__=='__main__':main(sys.argv[1:])
