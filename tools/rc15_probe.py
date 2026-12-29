"""Paired transfer on frozen visual features plus nearest crop support."""
from rc15_measure import *
from rc15_detect import setup
V=ROOT/'visual'


def train_arm(arm,path):
    import torch
    import torch.nn.functional as F
    X=torch.from_numpy(np.load(path/'train.npy')).cuda()
    meta=read(V/'labels.json')
    labels=np.array([CODES.index(r['code'])for r in meta])
    train=[i for i,v in enumerate(meta)if v['source']!='real']
    new=[i for i,v in enumerate(meta)if v['source']=='real']
    baseline=list(train)
    rng=np.random.default_rng(15)
    for i in new:
        choices=[k for k in train if labels[k]==labels[i] and meta[k]['source']=='train']
        baseline.append(int(rng.choice(choices)))
    # Mirror each new sample with its original class on the control arm.
    order=train+new if arm=='real' else baseline
    check((labels[order]==labels[baseline]).all(),'pairs')
    x=X[order]
    y=torch.tensor(labels[order],device='cuda')
    stats=x.mean(0)
    x=F.normalize(x-stats)*16
    torch.manual_seed(1515)
    model=torch.nn.Linear(x.size(1),36).cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=.012,weight_decay=.04)
    freq=torch.bincount(y,minlength=36)[y].float()
    wt=(freq/freq.mean()).pow(-.4).clamp(.65,7)
    for epoch in range(45):
        for idx in torch.multinomial(wt,len(x),replacement=True).split(512):
            opt.zero_grad(set_to_none=True)
            v=model(F.dropout(x[idx],.23,training=True))
            loss=F.cross_entropy(v,y[idx],label_smoothing=.015)
            loss.backward();opt.step()
        if epoch==29:
            for group in opt.param_groups:group['lr']=.0025
    model.eval()
    torch.save(dict(state=model.state_dict(),mean=stats,labels=CODES,arm=arm),path/('probe-'+arm+'.pt'))
    with torch.inference_mode():
        for split in ('site','cal','extended','transfer','hold','road','auxiliary'):
            Z=torch.from_numpy(np.load(path/(split+'.npy'))).cuda()
            v=F.normalize(Z-stats)*16
            z=model(v).softmax(1)
            neigh=[]
            for b in v.split(192):
                s,j=(b@x.T/256).topk(16)
                w=torch.exp((s-s[:,:1])*22)
                vote=torch.zeros((len(s),36),device='cuda').scatter_add_(1,y[j],w)/w.sum(1,keepdim=True)
                neigh.append(vote)
            np.savez(path/(arm+'-'+split+'.npz'),probe=z.cpu().numpy(),vote=torch.cat(neigh).cpu().numpy())
            print(split,arm,len(z))


if __name__=='__main__':
    setup()
    import torch
    from rc11_common import lease
    with lease():
        torch.backends.cuda.matmul.allow_tf32=False
        for a in ['control','real']:train_arm(a,V)
