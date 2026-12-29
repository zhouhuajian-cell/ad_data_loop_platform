"""AT/CZ local-field detector. Frozen RC10 train split only, no panel supervision."""
from pathlib import Path
import math, random, time
from rc11_common import (R, isolate, guard, lease, verified, BASE, WEIGHTS_SHA, read_train,
                         read_panel, read_real, check, save, digest, key)

OUT=R/'atcz'
SEED=20261230
SIZE=640


def sample(pair):
    import cv2, numpy as np
    row,seed=pair
    rng=random.Random(seed)
    raw,labels=read_real(row)
    im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
    h,w=im.shape[:2]
    targets=[]
    for x,y,a,b in labels:
        targets.append((x*w,y*h,a*w,b*h))
    good=[t for t in targets if min(t[2:])>=24]
    side=min(w,h,rng.choice([512,640,768,896,1024,1280]))
    if good and rng.random()<.87:
        x,y,_,_=rng.choice(good)
        l,t=[int(max(0,min(bound-side,q-rng.uniform(.16,.84)*side))) for q,bound in [(x,w),(y,h)]]
    else:
        l,t=rng.randint(0,w-side),rng.randint(0,h-side)
    view=cv2.resize(im[t:t+side,l:l+side],(SIZE,SIZE))
    flip=rng.random()<.5
    if flip:view=cv2.flip(view,1)
    view=cv2.convertScaleAbs(view,alpha=rng.uniform(.79,1.18),beta=rng.uniform(0,10))
    boxes=[]
    for x,y,a,b in targets:
        x-=l;y-=t
        x0,y0=max(0,x-a/2),max(0,y-b/2)
        x1,y1=min(side,x+a/2),min(side,y+b/2)
        if min(x1-x0,y1-y0)<3 or (x1-x0)*(y1-y0)<a*b*.45:continue
        cx=(x1+x0)/(2*side)
        boxes.append([1-cx if flip else cx,(y1+y0)/(2*side),(x1-x0)/side,(y1-y0)/side])
    return view[:,:,::-1],boxes,len(good)


def train():
    isolate()
    import torch, numpy as np
    from concurrent.futures import ThreadPoolExecutor
    import rc11_train as tr
    verified(BASE,WEIGHTS_SHA)
    rows,_=read_train()
    excluded={r['sha'] for s in ('native','external','site','calibration') for r in read_panel(s)}
    pool={}
    rng=random.Random(SEED)
    for cc in ('AT','CZ'):
        for kind in ('full','negative'):
            pool[cc,kind]=[r for r in rows.values() if r['country']==cc and r['kind']==kind
                           and not {r['sha'],r['image_sha']}&excluded]
    print({k:len(v) for k,v in pool.items()})
    order=[(rng.choice(pool[rng.choice(['AT','CZ']),'negative' if i%20==0 else 'full']),i+SEED)
           for i in range(4800)]
    stamp=dict(source=digest(OUT/'rc13_fit.py'),parent=WEIGHTS_SHA,seed=SEED,order=key(order))
    with lease(), ThreadPoolExecutor(4) as workers:
        tr.seed_everything(SEED)
        tr.HYP['ema_tau']=60
        model,ema,opt,scaler,args=tr.training_model(True)
        args.update(batch=4,imgsz=SIZE)
        start=time.monotonic()
        seen=0
        for i in range(0,len(order),4):
            pack=list(workers.map(sample,order[i:i+4]))
            seen+=sum(g>0 for _,_,g in pack)
            pixels=np.stack([x for x,b,g in pack])
            bx=[(n,box) for n,(_,boxes,_) in enumerate(pack) for box in boxes]
            batch=dict(img=torch.from_numpy(pixels).cuda().permute(0,3,1,2).contiguous().float()/255,
                       bboxes=torch.tensor([box for n,box in bx],device='cuda',dtype=torch.float32).reshape(-1,4),
                       cls=torch.zeros((len(bx),1),device='cuda'),
                       batch_idx=torch.tensor([n for n,box in bx],device='cuda',dtype=torch.float32))
            with torch.autocast(device_type='cuda'):
                loss,parts=model(batch)
            scaler.scale(loss.sum()).backward()
            if (i+4)%16:continue
            u=ema.updates
            for p in opt.param_groups:
                p['lr']=.00009*min(1,(u+1)/25)*(.6+.4*math.cos(math.pi*u/300))
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(model.parameters(),10.,error_if_nonfinite=True)
            scaler.step(opt);scaler.update();opt.zero_grad(set_to_none=True)
            ema.update(model)
            if (i+4)%320==0 or u==0:print(i+4,seen,round(time.monotonic()-start,2),loss.detach().tolist(),guard())
        result=tr.save_model(OUT/'focus.pt',ema,args,stamp)
        save(OUT/'fit.json',dict(stamp=stamp,weight=result,seen=seen,updates=ema.updates))
        print('done',result)


if __name__=='__main__':
    train()
