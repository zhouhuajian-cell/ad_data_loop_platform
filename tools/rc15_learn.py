"""Paired real-crop intervention, identical optimizer schedule and all non-intervention examples."""
import sys,time,io,json
from pathlib import Path
from tsr_review_indices import load_indices as _private_indices
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from rc15_freeze import ROOT,check,local,save,read,sha,M,SIGN
from rc15_detect import setup
from rc15_samples import WEAK
from rc15_joint import SIGNS,TOP,image
NEW='0bb3a4dc7a6d4bdc1eb992958f7b4a04693138825eb7fc5f5077e5088e1ef1af'
WHOLE='7bfce8ad239e0ba0bb68192e3e408415f1178de733a5156cf2099b9a980be12c'
INIT='74460bfa62b33b0f571658751c90ae34253fc8813f7cfc713fb2a6fcdbe9a840'
OUT=ROOT/'learn'



def prepare():
    from rc12_signnet import crop
    import cv2
    cv2.setNumThreads(1)
    check(OUT.resolve()==OUT,'outputs')
    OUT.mkdir(exist_ok=True)
    images=read(ROOT/'locked/transfer.json')
    rows=read(ROOT/'real/selected.json')
    check(sha((ROOT/'real/selected.json').read_bytes())==NEW,'training approval')
    protected=set()
    for k in ('cal','hold','road','auxiliary','extended'):
        protected.update(t['sha'] for t in read(ROOT/'locked'/(k+'.inputs')))
    held=read(SIGNS/'cache/val.json')
    protected.update(t['sha'] for t in held)
    groups={t['group']for t in held}
    base=read(SIGNS/'cache/train.json')
    check(not groups.intersection(t['group'] for t in base),'group overlap')
    check(not protected.intersection(t['sha'] for t in base+images+rows),'validation overlap')
    def acquisition(t):
        im=image(t)
        items=[]
        if 'gt' in t:
            for box,c,*_ in t['gt']:
                if min(box[2]-box[0],box[3]-box[1])<14:continue
                items.append((crop(im,box),dict(code=c,sha=t['sha'],source='transfer',country=t['country'])))
        else:
            items.append((crop(im,t['box']),dict(code=t['code'],sha=t['sha'],source='real',country=t['country'],event=t['event'])))
        return items
    with ThreadPoolExecutor(3) as pool:
        out=[z for batch in pool.map(acquisition,images+rows) for z in batch]
    meta=[t for _,t in out]
    save(OUT/'labels.json',meta)
    with (OUT/'add.npy').open('xb')as f:np.save(f,np.stack([a for a,_ in out]))
    pins={k:sha((OUT/k).read_bytes())for k in ('labels.json','add.npy')}
    save(OUT/'prepared.json',dict(pins=pins,base=len(base),transfer=len(meta)-len(rows),real=len(rows),groups=len(groups)))
    print('done',len(base),len(meta),len(rows),Counter(t['code']for t in meta if t['source']=='real'))


def load_model(path,pin):
    import torch
    from rc12_signnet import net
    check(sha(path.read_bytes())==pin,'classifier pin')
    state=torch.load(path,map_location='cpu',weights_only=True)
    info=read(SIGNS/'run/done.json')
    check(state['codes']==info['codes'],'taxonomy')
    model=net(len(info['codes']),len(info['speeds']))
    model.load_state_dict(state['weights'])
    return model.eval()


def fit(with_extra,seed,panorama=False):
    import torch
    import torch.nn.functional as F
    from rc12_signnet import normalize
    arm='extended' if panorama else ('real' if with_extra else 'control')
    meta=read(OUT/'prepared.json')
    for k,pin in meta['pins'].items():check(sha((OUT/k).read_bytes())==pin,'add cache')
    d=OUT/(arm+str(seed))
    d.mkdir()
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng=np.random.default_rng(seed)
    main=read(SIGNS/'cache/train.json')
    addition=read(OUT/'labels.json')
    base=np.load(SIGNS/'cache/train.npy',mmap_mode='c')
    corr=np.load(TOP/'corrections.npz')
    base[corr['ids']]=corr['pixels']
    add=np.load(OUT/'add.npy')
    codes=read(SIGNS/'run/done.json')['codes']
    y=torch.tensor([codes.index(t['code'])for t in main+addition])
    counts=Counter(t['code']for t in main)
    weights=np.array([1/counts[t['code']]**.5 for t in main])
    weights=np.clip(weights/weights.mean(),.2,9);weights/=weights.sum()
    # Draw an event-balanced subset of the reviewed tracks, paired with the same class in control.
    classes=sorted(WEAK)
    pairs=[]
    for k in classes:
        train=[i for i,t in enumerate(main) if t['code']==k]
        events=sorted({t['event'] for t in addition if t['code']==k and t['source']=='real'})
        check(train and events,'empty specialist class')
        for event in events:
            ids=[len(main)+i for i,t in enumerate(addition) if t.get('event')==event]
            pairs.append((k,ids,train))
    steps=900
    order=rng.choice(len(main),size=(steps,112),p=weights)
    other=rng.integers(len(main),len(main)+meta['transfer'],size=(steps,36))
    controls=[];reals=[]
    if panorama:
        extra=ROOT/'extra'
        check(sha((extra/'source.json').read_bytes())=='3243f22e2d0bfece07569aafdff45d7d7314ac179307dfcb0bbb420e08679950','catalogue')
        # Exclude mixed moped symbols, large obstructions and unclear auxiliary plates.
        reject=_private_indices("rc15_learn_extra")
        info=read(extra/'source.json')['samples']
        ix=[i for i in range(len(info)) if i not in reject]
        newlabels=np.array([codes.index(info[i]['code']) for i in ix])
        poolids={k:np.where(newlabels==codes.index(k))[0]+len(main)+len(add) for k in classes}
        save(d/'external.json',dict(used=ix,source=sha((extra/'source.json').read_bytes())))
        print('additional crops', {k:len(v) for k,v in poolids.items()})
        y=torch.cat([y,torch.tensor(newlabels)])
        add=np.concatenate([add,np.load(extra/'x.npy')[ix]])

    for n in range(steps):
        a=[];b=[]
        for k in classes:
            valid=[z for z in pairs if z[0]==k]
            for j in rng.integers(len(valid),size=4):
                _,ids,train=valid[j]
                a.append(rng.choice(train));b.append(rng.choice(ids))
        controls.append(a);reals.append(b)
    if panorama:
        for i,row in enumerate(reals):
            for j,k in enumerate(classes):
                for pos in range(2):row[4*j+pos]=int(rng.choice(poolids[k]))
    plan=np.c_[order,other,reals if with_extra else controls]
    check((y[np.array(reals)]==y[np.array(controls)]).all().item(),'unpaired labels')
    model=load_model(TOP/'whole.pt',WHOLE).train().cuda()
    opt=torch.optim.AdamW(model.parameters(),lr=.0001,weight_decay=.01)
    schedule=torch.optim.lr_scheduler.OneCycleLR(opt,.00022,total_steps=steps,pct_start=.1)
    start=time.monotonic()
    for i,ids in enumerate(plan):
        arr=np.empty((len(ids),64,64,3),dtype=np.uint8)
        keep=ids<len(main)
        arr[keep]=base[ids[keep]];arr[~keep]=add[ids[~keep]-len(main)]
        x=normalize(torch.from_numpy(arr).cuda())
        n=len(x)
        theta=torch.zeros(n,2,3,device='cuda')
        theta[:,0,0]=.83+.32*torch.rand(n,device='cuda')
        theta[:,1,1]=.83+.32*torch.rand(n,device='cuda')
        theta[:,:,2]=torch.rand(n,2,device='cuda')*.22-.11
        x=F.grid_sample(x,F.affine_grid(theta,x.size(),align_corners=False),padding_mode='border',align_corners=False)
        x=x*(.7+.6*torch.rand(n,1,1,1,device='cuda'))+(torch.rand(n,1,1,1,device='cuda')-.5)*.33
        if i%3==1:x=F.avg_pool2d(x,3,1,1)
        opt.zero_grad(set_to_none=True)
        logits=model(x)[:,:36]
        loss=F.cross_entropy(logits,y[ids].cuda(),label_smoothing=.025)
        loss.backward();torch.nn.utils.clip_grad_norm_(model.parameters(),4.,error_if_nonfinite=True)
        opt.step();schedule.step()
        if (i+1)%150==0:
            print(arm,seed,i+1,round(time.monotonic()-start,1),float(loss))
            check(torch.cuda.mem_get_info()[0]>>20>=3200,'memory reserve')
    torch.save(dict(weights=model.eval().state_dict(),codes=codes,seed=seed,training_only=True,parent=WHOLE),d/'model.pt')
    save(d/'done.json',dict(sha=sha((d/'model.pt').read_bytes()),meta=meta,seed=seed,arm=arm,
         steps=steps,labels=sha(y[plan].numpy().tobytes()),order=sha(plan.tobytes()),base_order=sha(plan[:,:148].tobytes())))


def main():
    setup()
    if sys.argv[1]=='prepare':return prepare()
    import torch
    from rc11_common import lease
    with lease():
        torch.backends.cuda.matmul.allow_tf32=False
        torch.backends.cudnn.allow_tf32=False
        for s in map(int,sys.argv[2:]):
            if sys.argv[1]=='extended':fit(True,s,True)
            else:
                for mode in [False,True]:fit(mode,s)
    print('all trained')


if __name__=='__main__':main()
