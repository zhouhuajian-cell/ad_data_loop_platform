"""Refit the chosen kernel on both non-target development panels. No AT/CZ labels."""
from rc16_rank import *


def cal_y():
    rows=read(ROOT/'cache/cal/index.json')
    gt=read(ROOT/'locked/cal.json')
    check(sha((ROOT/'locked/cal.json').read_bytes())=='ace1870ea8220a4c8b5b138bc8ffd5b9fbab2db605903998578f037f981b6e99','cal')
    y=[]
    for r,t in zip(rows,gt):
        check(t['sha']==r['sha'] and r['country'] in ('BE','FI','HR','PT'),'separation')
        for b,*_ in r['pool']:
            skip=t['bad'].get('invalid') or t['missing'] or any(iou(b,w)>.3 for w in t['ignore'])
            y.append(-1 if skip else int(any(iou(b,g[0])>=.5 for g in t['gt'])))
    return np.asarray(y)


def kernel(x,train):
    import torch
    answer=torch.empty((len(x[0]),len(train[0])),device='cuda')
    for n in range(0,len(x[0]),256):
        answer[n:n+256]=product([q[n:n+256]for q in x],train)[1]
    return answer


def main():
    setup()
    from rc11_common import lease,guard
    import torch
    with lease(),torch.inference_mode():
        torch.backends.cuda.matmul.allow_tf32=False
        y=np.concatenate([targets(),cal_y()])
        train,stat=prepare([np.concatenate([a,b])[y>=0]for a,b in zip(datasets16('transfer'),datasets16('cal'))])
        z=torch.tensor(y[y>=0],dtype=torch.float32,device='cuda')
        K=kernel(train,train)
        check((K-K.T).abs().max().item()<.001,'not symmetric')
        coeff=[]
        pri=z.mean()
        for reg in (.16,.72):
            k=K.clone()
            k.diagonal().add_(reg)
            coeff.append(torch.cholesky_solve((z-pri)[:,None],torch.linalg.cholesky(k)))
            del k
        del K
        print('fit',len(z),pri.item(),guard())
        for name in ('road','hold','extended','auxiliary'):
            test,_=prepare(datasets16(name),stat)
            scores=(kernel(test,train)@torch.cat(coeff,1)+pri).cpu().numpy()
            check(np.isfinite(scores).all(),'numeric')
            f=D/(name+'-refit.npy')
            with f.open('xb')as stream:np.save(stream,scores)
            print(name,scores.shape,sha(f.read_bytes()),guard())


if __name__=='__main__':main()
