"""Controlled RC11 training. Only one known object contributes loss on a target slot."""
from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace

from rc11_common import (R, BASE, PACKAGE, WEIGHTS_SHA, check, digest, guard, isolate, key, lease,
                         read_real, read_ro, read_train, save, verified)
from rc11_schedule import PER_PASS, SEEDS, STEPS
from rc11_pair import ARMS, register, apply_patch

ACCUM = 32
LR = 3.0e-5
SOURCE = Path(__file__).resolve()
HYP = dict(optimizer='AdamW',lr0=LR,lrf=.14,momentum=.937,weight_decay=.0005,
           accumulation=ACCUM,epochs=3,imgsz=1536,warmup_updates=96,box=9.,cls=.5,dfl=2.,
           negatives=.33,weak=.25,mask='positive_targets_only',ema_tau=2000)


def rate(step):
    warm = HYP['warmup_updates']
    if step < warm:
        return LR * (step+1) / warm
    progress = (step-warm) / (3*STEPS-warm-1)
    return LR * (.14+.86*(1+math.cos(math.pi*progress))/2)


class PartialBCE:
    """YOLO calls BCE on every anchor. Explicitly remove unassigned locations from the graph."""
    def __init__(self, base):
        self.base = base
        self.assigned = None

    def __call__(self, logits, target):
        check(logits.shape[0]==1 and logits.shape[-1]==1 and logits.shape==target.shape,
              'single frame and class required')
        mask = target > 0
        self.assigned = mask.sum()
        return self.base(logits, target).masked_fill(~mask,0.)


def read(row, idx, slot):
    if row['kind'] in ('sim','restored'):
        check(idx==0 and slot=='target', 'synthetic context cannot be background supervision')
        return verified(PACKAGE/(row['sha']+'.jpg'),row['image_sha']),[row['bbox']]
    raw,labels = read_real(row)
    if slot=='target':
        check(0<=idx<len(labels), 'missing matched real target')
        labels = [labels[idx]]
    else:
        check(idx==-1, 'partial flag outside target slot')
    return raw, labels


def augment(raw, targets, seed, size, control=None):
    import cv2
    import numpy as np
    image = cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
    if control is not None:
        name = control['name'][4:]
        patch = verified(R/'patches'/(name+'.png'),control['digest'])
        apply_patch(image,patch,control['region'])
    h,w = image.shape[:2]
    rng = np.random.RandomState(seed)
    nh,nw = [min(size,math.ceil(i*size/max(w,h))) for i in (h,w)]
    resized = cv2.resize(image,(nw,nh),interpolation=cv2.INTER_LINEAR)
    oh,ow = [((i+31)//32)*32 for i in (nh,nw)]
    top,left = (oh-nh)//2,(ow-nw)//2
    padded = cv2.copyMakeBorder(resized, top,oh-nh-top,left,ow-nw-left,cv2.BORDER_CONSTANT,value=(114,)*3)
    hue,sat,val = rng.uniform(-1,1,3)*np.array([.008,.35,.28])
    ramp = np.arange(256,dtype=np.float32)
    a,b,c = cv2.split(cv2.cvtColor(padded,cv2.COLOR_BGR2HSV))
    h1 = cv2.LUT(a,((ramp+hue*180)%180).astype(np.uint8))
    s1 = cv2.LUT(b,np.clip(ramp*(1+sat),0,255).astype(np.uint8))
    v1 = cv2.LUT(c,np.clip(ramp*(1+val),0,255).astype(np.uint8))
    data = cv2.cvtColor(cv2.merge((h1,s1,v1)),cv2.COLOR_HSV2RGB)
    labels = np.array(targets,dtype=np.float32).reshape(-1,4)
    labels *= np.array([nw/ow,nh/oh,nw/ow,nh/oh],np.float32)
    labels[:,:2] += np.array([left/ow,top/oh],np.float32)
    return data.transpose(2,0,1).copy(),labels


class Images:
    def __init__(self, rows, order, seed, epoch, start, size):
        self.rows,self.order,self.seed = rows,order,seed
        self.epoch,self.start,self.size = epoch,start,size

    def __len__(self):
        return len(self.order)-self.start

    def __getitem__(self,n):
        import torch
        index = self.start+n
        name,idx,slot = self.order[index]
        raw,targets = read(self.rows[name],idx,slot)
        tensor,boxes = augment(raw, targets, (self.seed+100003*self.epoch+index) % (2**32), self.size,
                                self.rows[name].get('control'))
        return index,torch.from_numpy(tensor),torch.from_numpy(boxes)


def make_batch(im, boxes, gpu, slot, name, epoch, index):
    import torch
    from tsr_rc10_detector import transform
    device = 'cuda' if gpu else 'cpu'
    batch = dict(img=im.to(device,non_blocking=True).unsqueeze(0).float().div_(255),
                 bboxes=boxes.to(device,non_blocking=True),
                 cls=torch.zeros((len(boxes),1),device=device),
                 batch_idx=torch.zeros(len(boxes),device=device))
    # Use identical augmentation choices at a paired experimental position.
    transform(batch, name if slot=='core' else 'slot_%d'%index, epoch)
    if name.startswith(('flat_','dim_')) and index%2==0:
        batch['img'].pow_(.78)
    return batch


def training_model(gpu):
    from ultralytics.nn.tasks import load_checkpoint
    from ultralytics.utils.torch_utils import ModelEMA
    from tsr_rc10_detector import Arm
    import torch
    model,ckpt = load_checkpoint(str(BASE),device='cpu',fuse=False)
    del ckpt
    Arm('rc10m').check(model)
    model.float().train()
    model.criterion = None
    check(not getattr(model,'end2end',False), 'this masking expects v8DetectionLoss')
    args = dict(model.args)
    args.update(box=9.,cls=.5,dfl=2.,lr0=LR,imgsz=1536,epochs=3,batch=1)
    model.args = SimpleNamespace(**args)
    for name,p in model.named_parameters():
        p.requires_grad_('.dfl.' not in name)
    if gpu:
        model.cuda()
    ema = ModelEMA(model,tau=HYP['ema_tau'])
    model.criterion = model.init_criterion()
    check(type(model.criterion).__name__=='v8DetectionLoss', 'loss changed')
    params = [[],[]]
    for name,p in model.named_parameters():
        if p.requires_grad:
            params[int(p.ndim>=2 and not name.endswith('bias'))].append(p)
    optim = torch.optim.AdamW([dict(params=params[0],weight_decay=0.),
                               dict(params=params[1],weight_decay=.0005)],
                              lr=LR,betas=(.937,.999),foreach=gpu)
    scaler = torch.amp.GradScaler('cuda',enabled=gpu,init_scale=128.,growth_interval=1000000)
    return model,ema,optim,scaler,args


def torch_save(obj,path,replace=False):
    import torch
    temp = path.with_name(path.name+'.'+str(os.getpid())+'.part')
    with temp.open('xb') as stream:
        torch.save(obj,stream)
        stream.flush()
        os.fsync(stream.fileno())
    if replace:
        os.replace(str(temp),str(path))
    else:
        os.link(str(temp),str(path))
        temp.unlink()


def make_pilot(rows):
    by_kind = {}
    for name,x in rows.items():
        by_kind.setdefault(x['kind'],name)
    core = [[v,-1,'core'] for k,v in by_kind.items() if k not in ('sim','restored')]
    core += [[by_kind['full'],0,'target'],[by_kind['sim'],0,'target'],[by_kind['restored'],0,'target']]
    return [(core*8)[:64]]


def save_model(path,ema,args,identity):
    from ultralytics.nn.tasks import load_checkpoint
    from tsr_rc10_detector import Arm
    import torch
    trained = deepcopy(ema.ema).cpu().half().eval()
    trained.args = args
    check(all(torch.isfinite(p).all() for p in trained.state_dict().values()),'nonfinite EMA')
    if not path.exists():
        torch_save(dict(model=trained,epoch=-1,train_args=args,ema=None,optimizer=None,
                        updates=ema.updates,rc11=identity,validation_only=True),path)
    verify,info = load_checkpoint(str(path),device='cpu',fuse=False)
    Arm('rc10m').check(verify)
    check(info['rc11']==identity and info['updates']==ema.updates,'serialized model mismatch')
    check(all(torch.equal(v.float(),verify.state_dict()[k].float()) for k,v in
              trained.state_dict().items()),'serialized parameter mismatch')
    return digest(path)


def seed_everything(seed):
    from ultralytics.utils.torch_utils import init_seeds
    init_seeds(seed,deterministic=True)


def identity(seed,arm,schedule,audit,mode):
    return dict(seed=seed,arm=arm,mode=mode,order=key(schedule),parent=WEIGHTS_SHA,inputs=key(audit),
                hyper=HYP,code={p:digest(SOURCE.with_name(p)) for p in
                ('rc11_common.py','rc11_train.py','rc11_schedule.py','rc11_split_audit.py','rc11_pair.py')},formal_release=False)


def execute(seed,arm,mode,folder=None):
    isolate()
    check(seed in SEEDS and arm in ARMS and mode in ('cpu','probe','fit'), 'unsupported run')
    is_fit = mode=='fit'
    gpu = mode!='cpu'
    if not gpu:
        os.environ['CUDA_VISIBLE_DEVICES']=''
    import torch
    import cv2
    cv2.setNumThreads(1)
    if not gpu:
        torch.set_num_threads(3)
    verified(BASE, WEIGHTS_SHA)
    root = R/('seed%d'%seed)
    audit = json.loads((R/'audit.json').read_bytes())
    rows,_ = read_train()
    sim = read_ro()
    check(key(sim)==audit['simulation'], 'simulation drift')
    patch_id = register(sim,seed)
    rows.update(sim)
    if is_fit:
        check(folder is None,'fixed output path')
        meta = json.loads((root/'schedule.json').read_bytes())
        check(meta['source']==key(audit) and meta['seed']==seed and
              meta['script']==digest(SOURCE.with_name('rc11_pair.py')), 'schedule inputs changed')
        order = json.loads(verified(root/(arm+'.json'),meta['orders'][arm]))
        check([len(v) for v in order]==[PER_PASS]*3,'incomplete order')
        out = root/arm
    else:
        check(folder and folder.isalnum(), 'invalid pilot folder')
        out = R/'run'/folder
        order = make_pilot(rows)
    stamp = identity(seed,arm,order,audit,mode)
    from tsr_rc10_detector import __file__ as transform_source
    from ultralytics.utils.loss import __file__ as loss_source
    stamp.update(patches=patch_id,restored_per_pass=419,weak_control=True)
    stamp['augment'] = digest(Path(transform_source))
    stamp['loss'] = digest(Path(loss_source))
    out.mkdir(exist_ok=True)
    if (out/'identity.json').exists():
        check(json.loads((out/'identity.json').read_bytes())==stamp,'resume drift')
    else:
        save(out/'identity.json',stamp)
    check(not (out/'done.json').exists(),'already completed')
    print('begin',mode,seed,arm,key(stamp),flush=True)
    with lease() if gpu else nullcontext():
        seed_everything(seed)
        model,ema,optimizer,scaler,args = training_model(gpu)
        base = model.criterion.bce
        masked = PartialBCE(base)
        state = Counter()
        completed = 0
        resume = out/'resume.pt'
        if resume.is_file():
            saved = torch.load(resume,map_location='cpu',weights_only=False)
            check(saved['stamp']==stamp,'resume identity mismatch')
            model.load_state_dict(saved['model'],strict=True)
            ema.ema.load_state_dict(saved['ema'],strict=True)
            ema.updates = saved['updates']
            optimizer.load_state_dict(saved['optimizer'])
            scaler.load_state_dict(saved['scaler'])
            state.update(saved['state'])
            completed = saved['completed']
            del saved
        check(ema.updates*ACCUM==completed,'resume update count')
        optimizer.zero_grad(set_to_none=True)
        started = time.monotonic()
        origin = completed
        workers = 3 if gpu else 0
        size = 1536 if gpu else 384
        total = sum(map(len,order))
        end_stats = {}
        for epoch,samples in enumerate(order):
            start = max(completed-epoch*len(samples),0)
            if start>=len(samples):
                continue
            dataset = Images(rows,samples,seed,epoch,start,size)
            loader = torch.utils.data.DataLoader(dataset,batch_size=None,num_workers=workers,
                pin_memory=gpu,prefetch_factor=3 if workers else None,
                generator=torch.Generator().manual_seed(seed+epoch))
            rolling = torch.zeros(3,device='cuda' if gpu else 'cpu')
            count = 0
            for index,im,bboxes in loader:
                check(completed==epoch*len(samples)+index, 'batch order drift')
                name,idx,slot = samples[index]
                kind = rows[name]['kind']
                partial = slot=='target'
                check(len(bboxes)==(1 if partial else rows[name]['boxes']), 'label count')
                batch = make_batch(im,bboxes,gpu,slot,name,epoch,index)
                model.criterion.bce = masked if partial else base
                masked.assigned = None
                with torch.autocast(device_type='cuda',enabled=gpu):
                    loss,parts = model(batch)
                    scale = .33 if kind=='negative' else .25 if kind=='weak' else 1.
                    scalar = loss.sum()*scale
                rolling.add_(loss.detach())
                count += 1
                if partial:
                    check(masked.assigned is not None, 'mask not invoked')
                    n = int(masked.assigned)
                    state['partial'] += 1
                    state['assigned_anchors'] += n
                    state['unassigned'] += int(n==0)
                    state['sim'] += int(kind=='sim')
                    state['restored'] += int(kind=='restored')
                    check(n>0 or not is_fit, 'partial target without assigned anchor')
                scaler.scale(scalar).backward()
                state[slot] += 1
                state['negative'] += int(kind=='negative')
                state['boxes'] += len(bboxes)
                completed += 1
                if completed%ACCUM:
                    continue
                lr = rate(ema.updates)
                for param_group in optimizer.param_groups:
                    param_group['lr']=lr
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(),10.,error_if_nonfinite=True)
                scaler.step(optimizer)
                scaler.update()
                optimizer.zero_grad(set_to_none=True)
                ema.update(model)
                if completed%256==0 or completed==total or completed-origin==ACCUM or index+1==len(samples):
                    elapsed = time.monotonic()-started
                    end_stats = dict(arm=arm,seed=seed,epoch=epoch+1,samples=completed,total=total,
                                     updates=ema.updates,lr=lr,seconds=round(elapsed,2),
                                     rate=round((completed-origin)/max(.01,elapsed),3),
                                     losses=(rolling/count).tolist(),counts=dict(state),
                                     resources=guard() if gpu else {})
                    save(out/'progress.json',end_stats,progress=True)
                    print(completed,total,ema.updates,end_stats['rate'],end_stats['losses'],
                          state['sim'],end_stats['resources'],flush=True)
                    rolling.zero_()
                    count = 0
                if is_fit and (completed%8192==0 or index+1==len(samples)):
                    torch_save(dict(stamp=stamp,completed=completed,updates=ema.updates,state=dict(state),
                                    optimizer=optimizer.state_dict(),model=model.state_dict(),
                                    ema=ema.ema.state_dict(),scaler=scaler.state_dict()),resume,True)
            check(completed==(epoch+1)*len(samples), 'pass incomplete')
        check(completed==total and ema.updates*ACCUM==total,'incomplete training')
        if is_fit:
            check(state['core']==3*(32768+24) and state['replay']==state['target']==3180 and
                  state['partial']==3180 and state['sim']==1923 and state['restored']==1257,
                  'exposure mismatch')
        if not end_stats:
            end_stats = json.loads((out/'progress.json').read_bytes())
        weight = save_model(out/'final.pt',ema,args,stamp)
        save(out/'done.json',dict(stamp=key(stamp),weight=weight,stats=end_stats,validation_only=True))
        print('trained',seed,arm,weight,end_stats,flush=True)


if __name__=='__main__':
    execute(int(sys.argv[1]),*sys.argv[2:])
