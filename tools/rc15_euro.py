"""Train a regional proposal verifier/detector on the country-disjoint transfer split + replay."""
from rc15_detect import *
from rc15_freeze import read
import math,random

O=ROOT/'euro'


def crop(args):
    import cv2,numpy as np
    from rc11_common import read_real
    row,seed=args
    rng=random.Random(seed)
    if row.get('kind'):
        raw,a=read_real(row)
        im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
        h,w=im.shape[:2]
        gt=[[(x-b/2)*w,(y-d/2)*h,(x+b/2)*w,(y+d/2)*h] for x,y,b,d in a]
    else:
        p=Path(row['path'])
        raw=p.read_bytes()
        check(sha(raw)==row['sha'],'source')
        im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
        h,w=im.shape[:2]
        gt=[g[0] for g in row['gt']]
    size=768
    side=min(w,h,rng.choice([640,800,1024,1184,1344]))
    if gt and rng.random()<.88:
        b=rng.choice(gt)
        x,y=(b[0]+b[2])/2,(b[1]+b[3])/2
        l=max(0,min(w-side,int(x-side*rng.uniform(.12,.88))))
        t=max(0,min(h-side,int(y-side*rng.uniform(.12,.88))))
    else:l,t=rng.randint(0,w-side),rng.randint(0,h-side)
    out=cv2.resize(im[t:t+side,l:l+side],(size,size))
    if rng.random()<.3:out=cv2.GaussianBlur(out,(3,3),.7)
    flip=rng.random()<.5
    out=cv2.convertScaleAbs(out,alpha=rng.uniform(.75,1.18),beta=rng.uniform(0,18))
    if flip:out=cv2.flip(out,1)
    labels=[]
    for x,y,r,b in gt:
        x0,y0=max(0,x-l),max(0,y-t)
        x1,y1=min(side,r-l),min(side,b-t)
        if min(x1-x0,y1-y0)<4 or (x1-x0)*(y1-y0)<(r-x)*(b-y)*.45:continue
        cx=(x0+x1)/(2*side)
        labels.append([1-cx if flip else cx,(y0+y1)/(2*side),(x1-x0)/side,(y1-y0)/side])
    return out[:,:,::-1],labels


def train():
    setup()
    import numpy as np,torch
    from rc11_common import lease,guard,verified,read_train,BASE,WEIGHTS_SHA,key
    import rc11_train as tr
    verified(BASE,WEIGHTS_SHA)
    p=ROOT/'locked/transfer.json'
    check(sha(p.read_bytes())==read(ROOT/'locked/manifest.json')['transfer']['gt'],'drift')
    transfer=[t for t in read(p) if not t['missing'] and not t['ignore'] and not t['bad'].get('invalid')]
    check(all(t['country'] not in ('AT','CZ','RO','NL','SE')for t in transfer),'holdout')
    rows,_=read_train()
    replay=[v for v in rows.values() if v['kind']=='full' and v['country'] in ('CZ','DE','AT','SK')]
    excluded={r['sha'] for k in ('hold','road','cal','auxiliary','extended') for r in read(ROOT/'locked'/(k+'.inputs'))}
    check(not excluded.intersection(v['sha'] for v in transfer+replay),'overlap')
    rng=random.Random(1504)
    order=[]
    for epoch in range(4):
        pack=list(transfer)+rng.choices(replay,k=1536-len(transfer))
        rng.shuffle(pack);order.extend(pack)
    stamp=dict(source=sha(Path(__file__).resolve().read_bytes()),order=key(order),seed=1504,base=WEIGHTS_SHA)
    O.mkdir()
    with lease(),ThreadPoolExecutor(4) as pool:
        tr.seed_everything(1504)
        tr.HYP['ema_tau']=65
        model,ema,opt,scaler,args=tr.training_model(True)
        args.update(batch=4,imgsz=768)
        start=time.monotonic()
        for n in range(0,len(order),4):
            batch=list(pool.map(crop,[(r,1504+n+j)for j,r in enumerate(order[n:n+4])]))
            pixels=np.stack([z for z,q in batch])
            bx=[(k,v)for k,(_,labels)in enumerate(batch) for v in labels]
            data=dict(img=torch.from_numpy(pixels).cuda().permute(0,3,1,2).contiguous().float()/255,
                      bboxes=torch.tensor([v for k,v in bx],device='cuda',dtype=torch.float32).reshape(-1,4),
                      batch_idx=torch.tensor([k for k,v in bx],device='cuda',dtype=torch.float32),
                      cls=torch.zeros((len(bx),1),device='cuda'))
            with torch.autocast(device_type='cuda'):loss,_=model(data)
            scaler.scale(loss.sum()).backward()
            if (n+4)%16:continue
            step=ema.updates
            for group in opt.param_groups:group['lr']=.00009*min(1,(step+1)/24)*(.6+.4*math.cos(math.pi*step/384))
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(),10.,error_if_nonfinite=True)
            scaler.step(opt);scaler.update();opt.zero_grad(set_to_none=True);ema.update(model)
            if not step or (n+4)%512==0:print(n+4,round(time.monotonic()-start,1),guard())
        digest=tr.save_model(O/'candidate.pt',ema,args,stamp)
        save(O/'fit.json',dict(stamp=stamp,assets=len(transfer),weight=digest))
        print('done',digest)


if __name__=='__main__':train()
