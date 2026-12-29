"""Single global image-only sign classifier. Ground-truth crops, separate numeric head."""
import os,sys,json,math,hashlib,time
from collections import Counter,defaultdict
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import random

X=Path('/data/models/tsr_sign_global/runs/rc12_small_20261229')
S=X/'sign'
RAW=X.parent/'v3-ro-20261226/raw'
DATA=X/'sign-data'
SIZE=64
SEED=122936
def check(value,why):
    if not value: raise ValueError(why)
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def write(p,data):
    with p.open('x') as f:json.dump(data,f,sort_keys=True,ensure_ascii=False,allow_nan=False)
def read(p):return json.loads(p.read_bytes())
def config():
    check(S.resolve()==S and Path.cwd()==S,'must be in private directory')
    for k in ['HOME','TMPDIR','TORCH_HOME','YOLO_CONFIG_DIR','HF_HOME','MPLCONFIGDIR','XDG_CACHE_HOME']:
        os.environ[k]=str(S/'runtime')
    os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='2',CUBLAS_WORKSPACE_CONFIG=':4096:8')
    os.umask(0o077)
def crop(image,box):
    import cv2
    h,w=image.shape[:2]
    x,y,u,v=box
    check(0<=x<u<=w and 0<=y<v<=h,'bounds')
    dx,dy=(u-x)*.12,(v-y)*.12
    part=image[max(0,int(y-dy)):min(h,math.ceil(v+dy)),max(0,int(x-dx)):min(w,math.ceil(u+dx))]
    return cv2.resize(part,(SIZE,SIZE),interpolation=cv2.INTER_LINEAR)
def convert(entry):
    import cv2,numpy as np
    path,items=entry
    p=Path(path)
    check(p.resolve()==p and RAW in p.parents and p.suffix.lower()=='.jpg','unapproved source')
    raw=p.read_bytes()
    ident=hashlib.sha256(raw).hexdigest()
    check(all(x['sha']==ident for x in items),'changed source')
    im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
    return [(crop(im,t['box']),t)for t in items]
def prepare():
    import cv2,numpy as np
    cv2.setNumThreads(1)
    taxonomy=read(S/'code/rc12_36.json')['classes']
    codes=[x['code'] for x in taxonomy]
    check(len(codes)==len(set(codes))==36,'taxonomy')
    files={s:DATA/(s+'.jsonl')for s in ('train','val')}
    records={s:[json.loads(l)for l in f.open()]for s,f in files.items()}
    train,dev=records['train'],records['val']
    overlap={r['sha']for r in train}&{r['sha']for r in dev}
    check(not overlap,'leakage')
    shared={r['group']for r in train}&{r['group']for r in dev}
    check(len(shared)==0,'group leakage')
    info={'codes':codes,'sha':{s:sha(f) for s,f in files.items()},'inputs':{},'size':SIZE}
    for split,rows in records.items():
        by=defaultdict(list)
        for r in rows:
            check(r['code'] in codes,'unmapped')
            by[r['path']].append(r)
        out=S/'cache'/(split+'.npy')
        check(not out.exists(),'fresh cache')
        arr=np.lib.format.open_memmap(str(out),mode='w+',dtype='uint8',shape=(len(rows),SIZE,SIZE,3))
        data=[]
        entries=list(by.items())
        with ThreadPoolExecutor(5)as pool:
            for k in range(0,len(entries),128):
                for bunch in pool.map(convert,entries[k:k+128]):
                    for img,r in bunch:
                        arr[len(data)]=img
                        data.append({i:r.get(i)for i in ('code','country','number','group','box','sha')})
                if k%2048==0:print(split,k,len(entries),len(data),flush=True)
        arr.flush();del arr
        check(len(data)==len(rows),'missing rows')
        p=S/'cache'/(split+'.json')
        write(p,data)
        info['inputs'][split]=dict(n=len(data),boxes=sha(p),counts=dict(Counter(x['code']for x in data)))
    write(S/'cache/ready.json',info)
    print('cache ready',[(s,len(v))for s,v in records.items()])
def net(n,m):
    import torch.nn as nn
    def block(x,y,stride=1):
        return nn.Sequential(nn.Conv2d(x,y,3,stride,1,bias=False),nn.BatchNorm2d(y),nn.SiLU())
    class Residual(nn.Module):
        def __init__(self,c):
            super().__init__(); self.layers=nn.Sequential(block(c,c),nn.Conv2d(c,c,3,1,1,bias=False),nn.BatchNorm2d(c))
            self.act=nn.SiLU()
        def forward(self,x):return self.act(self.layers(x)+x)
    return nn.Sequential(block(3,32),block(32,48,2),Residual(48),block(48,80,2),Residual(80),
                         block(80,128,2),Residual(128),block(128,192,2),Residual(192),
                         nn.AdaptiveAvgPool2d(1),nn.Flatten(),nn.Dropout(.15),nn.Linear(192,n+m))
def normalize(x):
    return x.permute(0,3,1,2).float().div_(127.5).sub_(1.)
def train():
    import numpy as np,torch
    from torch.nn import functional as F
    sys.path.insert(0,str(X.parent/'v3-ro-20261226'))
    from tsr_training_guard import training_lease
    torch.set_num_threads(2)
    random.seed(SEED);np.random.seed(SEED);torch.manual_seed(SEED)
    cfg=read(S/'cache/ready.json')
    codes=cfg['codes']
    n=len(codes)
    tr=read(S/'cache/train.json')
    check(sha(S/'cache/train.json')==cfg['inputs']['train']['boxes'],'labels')
    speeds=sorted({t['number'] for t in tr if t['code']=='max_speed' and isinstance(t['number'],int) and 0<t['number']<=160})
    check(len(speeds)>=3,'numeric targets unavailable')
    counts=Counter(r['code'] for r in tr)
    labels=torch.tensor([codes.index(t['code'])for t in tr])
    numbers=torch.tensor([speeds.index(t['number']) if t['code']=='max_speed' and t['number'] in speeds else -100 for t in tr])
    weights=torch.tensor([1/math.sqrt(counts[t['code']]) for t in tr]).double()
    weights=(weights/weights.mean()).clamp(.3,5)
    arr=np.load(S/'cache/train.npy',mmap_mode='r')
    B=192
    steps=min(440,math.ceil(len(tr)/B))
    epochs=24
    out=S/'run'
    check(not (out/'final.pt').exists(),'existing weights')
    with training_lease():
        check(torch.cuda.is_available()and torch.cuda.mem_get_info()[0]>>20>8900,'GPU busy')
        torch.cuda.set_per_process_memory_fraction(.5)
        model=net(n,len(speeds)).cuda().to(memory_format=torch.channels_last)
        opt=torch.optim.AdamW(model.parameters(),lr=.0015,weight_decay=.01)
        lr=torch.optim.lr_scheduler.OneCycleLR(opt,.0025,epochs=epochs,steps_per_epoch=steps,pct_start=.10)
        scaler=torch.amp.GradScaler('cuda',init_scale=128.)
        start=time.monotonic()
        for epoch in range(epochs):
            sample=torch.multinomial(weights,steps*B,replacement=True)
            report=torch.zeros(3,device='cuda')
            for ids in sample.split(B):
                x=normalize(torch.from_numpy(arr[ids.numpy()]).cuda())
                y,v=labels[ids].cuda(),numbers[ids].cuda()
                x=x*(.78+.44*torch.rand(B,1,1,1,device='cuda'))+(torch.rand(B,1,1,1,device='cuda')-.5)*.38
                if random.random()<.3:
                    x=F.avg_pool2d(x,3,1,1)
                if random.random()<.3:
                    x=torch.roll(x,(random.randint(-2,2),random.randint(-2,2)),dims=(2,3))
                opt.zero_grad(set_to_none=True)
                with torch.autocast('cuda'):
                    z=model(x)
                    a=F.cross_entropy(z[:,:n],y,label_smoothing=.03)
                    b=F.cross_entropy(z[:,n:],v,reduction='sum')/((v!=-100).sum().clamp_min(1))
                    loss=a+.55*b
                scaler.scale(loss).backward()
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(),5.,error_if_nonfinite=True)
                scaler.step(opt);scaler.update();lr.step()
                report+=torch.stack([a.detach(),b.detach(),(z[:,:n].argmax(1)==y).float().mean()])
            check(torch.cuda.mem_get_info()[0]>>20>3200,'GPU headroom')
            print('train',epoch+1,epochs,round(time.monotonic()-start,1),(report/steps).tolist(),flush=True)
            if epoch in (7,15,23):
                state=dict(weights=model.state_dict(),speeds=speeds,codes=codes,epoch=epoch+1,config=sha(S/'cache/ready.json'),usage='research')
                torch.save(state,out/('final.pt' if epoch==23 else 'epoch%d.pt'%(epoch+1)))
        model.eval()
        with torch.inference_mode():
            val=np.load(S/'cache/val.npy',mmap_mode='r')
            result=[]
            for i in range(0,len(val),B):
                z=model(normalize(torch.from_numpy(val[i:i+B].copy()).cuda()))
                result.append(torch.cat([z[:,:n].softmax(1),z[:,n:].softmax(1)],1).cpu().numpy())
        np.save(out/'scores.npy',np.concatenate(result))
        write(out/'done.json',dict(samples=len(val),sha=sha(out/'final.pt'),scores=sha(out/'scores.npy'),codes=codes,speeds=speeds,epoch=epochs))
if __name__=='__main__':
    config()
    {'prepare':prepare,'train':train}[sys.argv[1]]()
