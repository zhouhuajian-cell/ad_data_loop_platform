"""Fit from the original train split only. Do not select epochs on site validation."""
import json
import time
import sys

import numpy as np
import torch
from torch.nn import functional as F

from rc15_weak_data import LABELS, OUT, SEED, check_host, digest, check
from rc15_weak import model, tensors


def main(secondary=False):
    check_host()
    torch.set_num_threads(3)
    torch.set_num_interop_threads(1)
    seed=SEED+int(secondary)
    torch.manual_seed(seed)
    train=json.loads((OUT/'train.json').read_bytes())
    data=np.load(OUT/'train.npy',mmap_mode='r')
    check(len(train)==len(data),'coverage')
    extra=None
    if secondary:
        extra=json.loads((OUT/'distractors.json').read_bytes())
        check(len(extra)==7200 and all(t['code']=='Other' for t in extra),'distractor manifest')
        data=np.concatenate((data,np.load(OUT/'distractors.npy',mmap_mode='r')),axis=0)
        train+=extra
        check(len(train)==len(data),'merged coverage')
    y=torch.tensor([LABELS.index(t['code']) if t['code'] in LABELS else 0 for t in train])
    counts=torch.bincount(y)
    check((counts>0).all().item(),'missing class')
    weights=counts[y].float().pow(-.35 if secondary else -.46)
    weights=(weights/weights.mean()).clamp(.4,7.)
    net=model().to(memory_format=torch.channels_last)
    opt=torch.optim.AdamW(net.parameters(),lr=.001,weight_decay=.012)
    batch=128
    steps=180 if secondary else 128
    epochs=16 if secondary else 14
    scheduler=torch.optim.lr_scheduler.OneCycleLR(opt,.003,steps_per_epoch=steps,epochs=epochs,pct_start=.14)
    print('training',len(y),counts.tolist(),flush=True)
    start=time.monotonic()
    for epoch in range(epochs):
        net.train()
        total=losses=0
        order=torch.multinomial(weights,batch*steps,replacement=True)
        for step,idx in enumerate(order.split(batch)):
            labels=y[idx]
            x=tensors(data[idx.numpy()],augment=True,weak_targets=(labels==3)|(labels==4))
            logits=net(x)
            loss=F.cross_entropy(logits,labels,label_smoothing=.012)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(),4.,error_if_nonfinite=True)
            opt.step()
            scheduler.step()
            total+=int((logits.argmax(1)==labels).sum())
            losses+=loss.item()
            if epoch==0 and step in (0,15,63):
                print('step',step,round(time.monotonic()-start,2),loss.item())
        print('epoch',epoch+1,round(time.monotonic()-start,2),losses/steps,total/len(order),flush=True)
    out=OUT/('second.pt' if secondary else 'weak.pt')
    with out.open('xb') as f:
        torch.save(dict(weights=net.eval().state_dict(),labels=LABELS,seed=seed,
                        extra=digest(OUT/'distractors.json') if secondary else None,
                        manifest=digest(OUT/'train.json'),epochs=epochs,validation_only=True),f)
    print('done',digest(out),flush=True)


if __name__=='__main__':
    check(sys.argv[1:] in ([],['second']),'argument')
    main(bool(sys.argv[1:]))
