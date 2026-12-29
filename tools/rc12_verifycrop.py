"""Train a medium/near candidate verifier using only RC10 training data, no panel feedback."""
import sys,time,random,os,json
from pathlib import Path
import numpy as np
import cv2
from rc12_signnet import config,net,normalize,write,sha,check,X,S
from rc11_metrics import iou,short_side,checked,PANEL_SHA,pinned
sys.path.insert(0,str(X/'code'))
from rc11_common import read_train,read_real,BASE,WEIGHTS_SHA,lease,guard,verified
T=S/'verify'
SEED=12293

def patch(img,b):
    x,y,r,d=b
    w,h=img.shape[1],img.shape[0]
    a,c=(r-x)*.28,(d-y)*.28
    roi=img[max(0,int(y-c)):min(h,int(d+c+1)),max(0,int(x-a)):min(w,int(r+a+1))]
    return cv2.resize(roi,(64,64),interpolation=cv2.INTER_AREA if min(roi.shape[:2])>64 else cv2.INTER_LINEAR)


def mine():
    from ultralytics import YOLO
    import torch
    items,_=read_train()
    pool=sorted(r['name'] for r in items.values()if r['kind']=='full')
    rng=random.Random(SEED)
    rng.shuffle(pool)
    neg=json.loads(verified(X/'neg/approved.json','e1ac33abd02032c59356bb0adfb989d8939d53ea8831752ce302a421bdae9f9f'))['names']
    data=[];audit=[];verified(BASE,WEIGHTS_SHA)
    start=time.monotonic()
    with lease(),torch.inference_mode():
        m=YOLO(str(BASE))
        for idx,name in enumerate(neg+pool[:8000]):
            raw,labels=read_real(items[name])
            im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
            h,w=im.shape[:2]
            boxes=[[(x-a/2)*w,(y-b/2)*h,(x+a/2)*w,(y+b/2)*h]for x,y,a,b in labels]
            y=m.predict(im,device=0,imgsz=1536,batch=1,conf=.025,iou=.7,verbose=False,save=False)[0]
            for b in y.boxes.data.cpu().tolist():
                if short_side(b)<24:continue
                overlap=max([iou(b[:4],g)for g in boxes]or [0.])
                if overlap>=.60:tag='sign'
                elif name in neg:tag='reviewed'
                elif overlap<.05 and b[4]<.30:tag='unmatched_weak'
                else:continue
                data.append(patch(im,b[:4]))
                audit.append((name,b[:5],tag))
            if idx%500==0:print(idx,len(data),round(time.monotonic()-start),guard(),flush=True)
    from collections import Counter
    print(Counter(x[2] for x in audit))
    np.save(T/'crops.npy',np.stack(data))
    write(T/'meta.json',audit)

def train():
    import torch
    from torch.nn import functional as F
    rng=np.random.default_rng(SEED)
    torch.manual_seed(SEED)
    data=np.load(T/'crops.npy')
    audit=json.loads((T/'meta.json').read_bytes())
    pos=np.array([i for i,x in enumerate(audit) if x[2]=='sign'])
    neg=np.array([i for i,x in enumerate(audit) if x[2]!='sign'])
    check(len(pos)>500 and len(neg)>60,'insufficient evidence')
    with lease():
        m=net(2,0).cuda().to(memory_format=torch.channels_last)
        opt=torch.optim.AdamW(m.parameters(),lr=.0015)
        sched=torch.optim.lr_scheduler.OneCycleLR(opt,.002,epochs=12,steps_per_epoch=80)
        for epoch in range(12):
            for j in range(80):
                ids=np.r_[rng.choice(pos,64),rng.choice(neg,64)]
                inp=normalize(torch.from_numpy(data[ids]).cuda())
                inp=inp*(.83+torch.rand(128,1,1,1,device='cuda')*.34)
                target=torch.arange(128,device='cuda')<64
                opt.zero_grad(set_to_none=True)
                logits=m(inp)
                loss=F.cross_entropy(logits,target.long(),label_smoothing=.04)
                loss.backward();opt.step();sched.step()
            print('epoch',epoch+1,round(loss.item(),4),guard(),flush=True)
        torch.save(m.cpu().state_dict(),T/'verifier.pt')


def apply():
    import torch
    from concurrent.futures import ThreadPoolExecutor
    m=net(2,0)
    m.load_state_dict(torch.load(T/'verifier.pt',map_location='cpu',weights_only=True))
    m.eval()
    base=X.parent/'tsr-recovery-rc8-20261227/panels1'
    info=pinned(base/'panels.json',PANEL_SHA)
    for panel in ['native','external','site']:
        raw=checked(base/(panel+'.jsonl'),info['panels'][panel])[0]
        sources={r['sha']:Path(r['path']) for r in map(json.loads,raw.splitlines())}
        preds=list(map(json.loads,(S/'code'/(panel+'.jsonl')).read_bytes().splitlines()))
        check(sources.keys()=={z['sha']for z in preds},'inventory mismatch')
        def one(x):
            sid=x['sha']
            selected=[d['box'] for d in x['detections'] if short_side(d['box'])>=24]
            if not selected:return sid,[],[]
            p=sources[sid]
            check(p.resolve()==p and X.parent in p.parents,'unexpected source')
            im=cv2.imdecode(np.frombuffer(verified(p,sid),np.uint8),cv2.IMREAD_COLOR)
            return sid,selected,[patch(im,b)for b in selected]
        out={}
        with ThreadPoolExecutor(3)as pool,torch.inference_mode():
            torch.set_num_threads(3)
            for i in range(0,len(preds),40):
                for sid,bs,imgs in pool.map(one,preds[i:i+40]):
                    values=m(normalize(torch.from_numpy(np.stack(imgs)))).softmax(1)[:,1].tolist() if imgs else []
                    out[sid]=list(zip(bs,values))
                if i%400==0:print(panel,i,flush=True)
        write(T/(panel+'.json'),out)

if __name__=='__main__':
    config()
    T.mkdir(exist_ok=True)
    for cmd in sys.argv[1:]:
        {'mine':mine,'train':train,'apply':apply}[cmd]()
