"""Additional rare-only crop diagnostic, paired negatives plus same independent validation."""
from rc15_contrast import *
from rc15_learn import load_model,OUT as FIT
from rc15_repr import trainset


def experiment():
    setup()
    import torch
    from torch.nn import functional as F
    from rc11_common import lease
    from rc12_signnet import normalize
    dest=ROOT/'separate'
    dest.mkdir()
    xx,local_data=trainset()
    labels=local_data+read(OUT/'train.json')
    x=np.concatenate([xx,np.load(OUT/'train.npy')])
    ids=np.array([CLASSES.index(t['code']) if t['code'] in CLASSES else 0 for t in labels])
    y=torch.tensor(ids).long()
    f=Counter(ids)
    print('train',len(x),f)
    # Sample 25 percent positives per batch, the remainder other signs or backgrounds.
    groups=[np.flatnonzero(ids==k) for k in range(4)]
    arrays={}
    with lease():
        torch.backends.cudnn.allow_tf32=False
        torch.backends.cuda.matmul.allow_tf32=False
        for seed in [1501,1502,1503]:
            torch.manual_seed(seed);rng=np.random.default_rng(seed)
            src=FIT/('extended%d'%seed)
            classifier=load_model(src/'model.pt',read(src/'done.json')['sha'])
            classifier[-1]=torch.nn.Linear(192,4)
            model=classifier.train().cuda()
            opt=torch.optim.AdamW(model.parameters(),lr=.0002,weight_decay=.009)
            steps=1000
            lr=torch.optim.lr_scheduler.OneCycleLR(opt,.00028,total_steps=steps,pct_start=.12)
            for step in range(steps):
                pick=np.concatenate([rng.choice(g,n,replace=True) for g,n in zip(groups,[126,14,14,14])])
                a=normalize(torch.from_numpy(x[pick]).cuda())
                theta=torch.zeros(len(pick),2,3,device='cuda')
                theta[:,0,0]=.76+torch.rand(len(pick),device='cuda')*.57
                theta[:,1,1]=.76+torch.rand(len(pick),device='cuda')*.57
                theta[:,:,2]=torch.rand(len(pick),2,device='cuda')*.30-.15
                a=F.grid_sample(a,F.affine_grid(theta,a.shape,align_corners=False),padding_mode='border',align_corners=False)
                a=a*(.66+.60*torch.rand(len(pick),1,1,1,device='cuda'))+.35*torch.rand(len(pick),1,1,1,device='cuda')-.175
                if step%4==0:a=F.avg_pool2d(a,3,1,1)
                opt.zero_grad(set_to_none=True)
                output=model(a)
                loss=F.cross_entropy(output,y[pick].cuda(),label_smoothing=.01)
                loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),4.,error_if_nonfinite=True)
                opt.step();lr.step()
                if (step+1)%250==0:
                    print(seed,step+1,float(loss));check(torch.cuda.mem_get_info()[0]>>20>=3200,'memory')
            model.eval()
            torch.save(dict(weights=model.state_dict(),labels=CLASSES,usage='research_only',seed=seed),dest/('%d.pt'%seed))
            with torch.inference_mode():
                for split in ('val','site','extended','cal'):
                    a=np.load(OUT/'val.npy' if split=='val' else ROOT/'cache'/split/'crop.npy',mmap_mode='r')
                    probs=np.concatenate([model(normalize(torch.from_numpy(a[j:j+192].copy()).cuda())).softmax(1).cpu().numpy() for j in range(0,len(a),192)])
                    check(np.isfinite(probs).all(),'invalid')
                    arrays.setdefault(split,[]).append(probs)
            del model,opt,classifier
    report={}
    for split,parts in arrays.items():
        z=np.mean(parts,axis=0)
        if split=='val':
            tr=[r['code'] for r in read(OUT/'val.json')]
            records=list(zip(tr,z))
        else:
            records=[];pos=0
            for row,t,s in datasets(split):
                ranked,_=rank(dict(front=[g[0] for g in t['gt']],ignore=t['ignore']),[dict(box=b,score=v)for b,v in row['J']])
                ids=match(ranked,.5)
                assigned={}
                for (_,b,_),i in zip(ranked,ids):
                    v=z[pos+row['boxes'].index(b)]
                    if i is not None:assigned[i]=v
                    if short_side(b)>=24 and (i is None or t['gt'][i][1] not in WEAK):records.append(('outside',v))
                for i,g in enumerate(t['gt']):
                    if short_side(g[0])>=24 and g[1] in WEAK:records.append((g[1],assigned.get(i,np.zeros(4))))
                pos+=len(row['boxes'])
            check(pos==len(z),'aligned')
        report[split]={}
        for cutoff in (.5,.9):
            totals=defaultdict(Counter)
            for truth,v in records:
                p=CLASSES[int(v.argmax())] if v.max()>=cutoff else 'outside'
                if truth in WEAK:
                    totals[truth]['gt']+=1
                    totals[truth]['tp']+=int(p==truth)
                if p in WEAK:totals[p]['pred']+=1
            print(split,cutoff,[(k[7:10],totals[k]['gt'],totals[k]['tp'],totals[k]['pred'])for k in CLASSES[1:]])
            report[split][str(cutoff)]=totals
    save(dest/'result.json',report)


if __name__=='__main__':experiment()
