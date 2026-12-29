"""Fit only the historical train split and approved non-target transfer split."""
import os
from pathlib import Path
import json,hashlib,time
from collections import Counter,defaultdict
import numpy as np
from rc16_release import ROOT,CLASSES,model,tensor
SEED=16007


def verify(path,sha):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise ValueError(path)


def build():
    s=ROOT.parents[1]/'rc12_small_20261229'
    src=s/'sign/cache/train.json'
    fix=s/'joint14/corrections.npz'
    files=ROOT.parent/'learn'
    verify(src,'77c2978db31a35c12dcf6ba58b7d6190a5bc222aa11640b8ee08c552d9e2d527')
    verify(fix,'02a22fc44ecbc66efe468569a1c7381905de33920ceec1d55f0df944c581985b')
    verify(files/'add.npy','8058cbe4df349a161b218a9feaf1c87ca5cb786ebcd9c14110a8096a442da89a')
    verify(files/'labels.json','2589af603557bb5449abb3a7aaf1af2474b2c7afaf3907dc7f1707929085a1a5')
    verify(src.with_suffix('.npy'),'288e7175a930b5ee33293c9a86127ef5b59ae2fb98ab3aa9fb6ae4dad772c094')
    meta=json.loads(src.read_bytes())
    data=np.load(src.with_suffix('.npy'),mmap_mode='c')
    corrected=np.load(fix)
    data[corrected['ids']]=corrected['pixels']
    pool=defaultdict(list)
    for i,r in enumerate(meta):
        if r['country'] not in ('AT','CZ','DE','RU','SK'):continue
        x,y,u,v=r['box']
        if min(u-x,v-y)<14:continue
        pool[r['code']].append(i)
    rng=np.random.default_rng(SEED)
    indices=[]
    for code,items in sorted(pool.items()):
        cap=5000 if code=='Other' else 1600 if code=='max_speed' else 800 if code in CLASSES or code.startswith('E_SIGN_') else 130
        indices.extend(rng.choice(items,size=min(len(items),cap),replace=False).tolist())
    ext=json.loads((files/'labels.json').read_bytes())
    news=[i for i,r in enumerate(ext) if r['source']=='transfer']
    if any(ext[i]['country']in ('AT','CZ','RO','NL','SE')for i in news):raise ValueError('non-transfer')
    x=np.concatenate([data[indices],np.load(files/'add.npy')[news]])
    codes=[meta[i]['code']for i in indices]+[ext[i]['code'] for i in news]
    y=np.array([CLASSES.index(c) if c in CLASSES else 0 for c in codes])
    print(len(indices),len(news),Counter(y.tolist()))
    return x,y


def train():
    if Path.cwd()!=ROOT or ROOT.resolve()!=ROOT or (ROOT/'release.pt').exists():raise ValueError('fresh isolated output')
    os.sched_setaffinity(0,sorted(os.sched_getaffinity(0))[:3])
    os.umask(0o077)
    import torch
    from torch.nn import functional as F
    torch.set_num_threads(3);torch.set_num_interop_threads(1)
    torch.manual_seed(SEED)
    x,y=build();g=np.random.default_rng(SEED)
    groups=[np.flatnonzero(y==i)for i in range(4)]
    net=model().train().to(memory_format=torch.channels_last)
    opt=torch.optim.AdamW(net.parameters(),lr=.002,weight_decay=.01)
    steps=1250
    scheduler=torch.optim.lr_scheduler.OneCycleLR(opt,.003,total_steps=steps,pct_start=.10)
    start=time.monotonic()
    for j in range(steps):
        ids=np.concatenate([g.choice(a,n,replace=True) for a,n in zip(groups,[90,18,18,18])])
        image=tensor(x[ids]);n=len(ids)
        theta=torch.zeros(n,2,3)
        theta[:,0,0]=.80+.40*torch.rand(n)
        theta[:,1,1]=.81+.39*torch.rand(n)
        theta[:,:,2]=.27*torch.rand(n,2)-.135
        image=F.grid_sample(image,F.affine_grid(theta,image.shape,align_corners=False),padding_mode='border',align_corners=False)
        contrast=.40+torch.rand(n,1,1,1)*.95
        offset=(torch.rand(n,1,1,1)-.5)*.6
        image=image*contrast+offset+torch.randn_like(image)*.035
        if j%3==0:image=F.avg_pool2d(image,3,1,1)
        opt.zero_grad(set_to_none=True)
        z=net(image.to(memory_format=torch.channels_last))
        loss=F.cross_entropy(z,torch.from_numpy(y[ids]),label_smoothing=.01)
        loss.backward();torch.nn.utils.clip_grad_norm_(net.parameters(),4.,error_if_nonfinite=True)
        opt.step();scheduler.step()
        if j%100==0:print(j,float(loss),round(time.monotonic()-start,1))
    torch.save(dict(classes=CLASSES,weights=net.eval().state_dict(),seed=SEED),ROOT/'release.pt')
    print(hashlib.sha256((ROOT/'release.pt').read_bytes()).hexdigest())


if __name__=='__main__':train()
