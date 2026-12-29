"""Train-only semantic adaptation with crop jitter, frozen base for control."""
import sys,time
from collections import Counter
from rc14_infer import S,X,D,config,classifier,PIN,read,sha,check


def main(repair=False):
    config()
    import torch,numpy as np
    from torch.nn import functional as F
    sys.path.insert(0,str(X.parent/'v3-ro-20261226'))
    from tsr_training_guard import training_lease
    torch.set_num_threads(2)
    torch.manual_seed(1401)
    dst=D/('whole.pt' if repair else 'adapt.pt')
    path=S/'run/final.pt'
    check(sha(path)==PIN and D.resolve()==D and not dst.exists(),'snapshot')
    model=classifier(path)
    codes=read(S/'run/done.json')['codes']
    meta=read(S/'cache/ready.json')['inputs']
    for name in ('train','val'):
        check(sha(S/'cache'/(name+'.json'))==meta[name]['boxes'],'train label drift')
    items=read(S/'cache/train.json')
    val=read(S/'cache/val.json')
    for key in ('sha','group'):
        check(not {r[key] for r in items}.intersection(r[key] for r in val),'leakage')
    counts=Counter(r['code'] for r in items)
    labels=torch.tensor([codes.index(r['code']) for r in items])
    weights=torch.tensor([(2.7 if r['code'].lower().startswith('warning') else 1.)/
                          counts[r['code']]**.46 for r in items])
    weights=(weights/weights.mean()).clamp(.25,7.)
    x=np.load(S/'cache/train.npy',mmap_mode='r')
    check(len(x)==len(items),'sizes')
    if repair:
        fixes=np.load(D/'corrections.npz')
        x=np.load(S/'cache/train.npy',mmap_mode='c')
        x[fixes['ids']]=fixes['pixels']
        print('recropped',len(fixes['ids']))
    batch=160
    steps=600
    sample=torch.multinomial(weights,batch*steps,replacement=True)
    start=time.monotonic()
    with training_lease():
        check(torch.cuda.mem_get_info()[0]>>20>8600,'headroom')
        torch.cuda.set_per_process_memory_fraction(.4)
        model.train().cuda()
        opt=torch.optim.AdamW(model.parameters(),lr=.00015,weight_decay=.01)
        schedule=torch.optim.lr_scheduler.OneCycleLR(opt,.00018,total_steps=steps,pct_start=.12)
        for i,idx in enumerate(sample.split(batch)):
            img=torch.from_numpy(x[idx.numpy()]).cuda().permute(0,3,1,2).float()/127.5-1
            theta=torch.zeros((batch,2,3),device='cuda')
            theta[:,0,0]=.81+torch.rand(batch,device='cuda')*.33
            theta[:,1,1]=.81+torch.rand(batch,device='cuda')*.33
            theta[:,:,2]=torch.rand((batch,2),device='cuda')*.22-.11
            grid=F.affine_grid(theta,img.shape,align_corners=False)
            z=F.grid_sample(img,grid,padding_mode='border',align_corners=False)
            if i%4==0:z=F.avg_pool2d(z,3,1,1)
            z=z*(.8+.4*torch.rand(batch,1,1,1,device='cuda'))
            opt.zero_grad(set_to_none=True)
            out=model(z)[:,:36]
            loss=F.cross_entropy(out,labels[idx].cuda(),label_smoothing=.015)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(),4.,error_if_nonfinite=True)
            opt.step();schedule.step()
            if (i+1)%100==0:
                print(i+1,round(time.monotonic()-start,1),loss.item())
                check(torch.cuda.mem_get_info()[0]>>20>3200,'reserve')
        model.eval()
        torch.save(dict(weights=model.state_dict(),codes=codes,parent=PIN,seed=1401,
                        usage='classification only, do not use numeric head'),dst)
        print('done',sha(dst))


def score(repair=False):
    config()
    import torch,numpy as np
    from rc12_signnet import normalize,net
    st=torch.load(D/('whole.pt' if repair else 'adapt.pt'),map_location='cpu',weights_only=True)
    m=net(36,len(read(S/'run/done.json')['speeds']))
    m.load_state_dict(st['weights']);m.eval()
    torch.set_num_threads(3)
    arr=np.load(D/'first.npy',mmap_mode='r')
    preds=[]
    with torch.inference_mode():
        for i in range(0,len(arr),128):
            z=m(normalize(torch.from_numpy(arr[i:i+128].copy())))
            preds.append(z[:,:36].softmax(1).numpy())
    y=np.concatenate(preds)
    check(np.isfinite(y).all(),'probabilities')
    if repair:
        import gzip
        base=np.load(D/'views.npy')
        a=.5*base[:,0]+.5*y
        b=.5*base.mean(axis=1)+.5*y
        result=np.stack([y.argmax(1),a.argmax(1),b.argmax(1)],axis=1).astype(np.uint8)
        with gzip.open(D/'whole.gz','wb') as f:f.write(result.tobytes())
        print('whole scores',len(y),sha(D/'whole.gz'))
        return
    np.save(D/'adapt.npy',y)
    print('scored',len(y),sha(D/'adapt.npy'))


if __name__=='__main__':
    if sys.argv[1]=='repair':
        main(True)
        score(True)
    else:{'fit':main,'score':score}[sys.argv[1]]()
