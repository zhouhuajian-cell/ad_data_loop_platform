"""Secondary crop-only open-set diagnostic, using disjoint Panoramax training counterexamples."""
from rc15_support import SRC,MAPPING
from rc15_fused import *
import zipfile,io
from PIL import Image
from rc15_detect import setup

OUT=ROOT/'contrast'
E=ROOT/'crop-test'
CLASSES=['outside',BI,CI,PE]


def vec(x):
    import cv2
    y=cv2.resize(cv2.cvtColor(x,cv2.COLOR_BGR2GRAY),(24,24),interpolation=cv2.INTER_AREA).astype('f').ravel()
    y-=y.mean()
    return y/max(.001,np.linalg.norm(y))


def crops():
    import cv2
    cv2.setNumThreads(1)
    check(OUT.resolve()==OUT and not OUT.exists(),'new output only')
    OUT.mkdir()
    data=read(E/'cohort.json')['records']
    val={t['sid']:t for t in data}
    source=read(ROOT/'extra/source.json')
    allowed={source['samples'][i]['sha'] for i in read(ROOT/'learn/extended1501/external.json')['used']}
    parts={}
    used=set();known=set()
    for split in ['val','train']:
        found=[];pics=[];miss=Counter()
        for p in sorted(SRC.glob('Panoramax*/'+split+'.zip')):
            check(p.resolve()==p and p.stat().st_dev==ROOT.stat().st_dev,'local')
            check(sha((p.parent/'README.md').read_bytes())==source['licenses'][p.parent.name]['notice'],'license')
            with zipfile.ZipFile(p) as z:
                for name in sorted(z.namelist()):
                    if not name.endswith(('.jpg','.jpeg','.png')):continue
                    folder,k,f=name.split('/')
                    check(folder==split,'split')
                    raw=z.read(name);sid=sha(raw)
                    if split=='val' and sid not in val:continue
                    im=Image.open(io.BytesIO(raw)).convert('RGB')
                    ident={sid,f,sha(im.tobytes())}
                    if ident&used or min(im.size)<24:continue
                    if k in MAPPING and split=='train' and sid not in allowed:continue
                    used.update(ident)
                    if split=='val':check(k==val[sid]['category'],'class drift')
                    y=np.asarray(im.resize((64,64)))[:,:,::-1].copy()
                    desc=vec(y)
                    token=sha((desc>0).astype(np.uint8).tobytes())
                    if split=='train' and token in known:continue
                    if split=='val':known.add(token)
                    pics.append(y);found.append(dict(sid=sid,code=MAPPING.get(k,'outside'),category=k))
        if split=='val':check(len(pics)==len(val)==14871,'val drift')
        if split=='train':
            # Suppress training negatives which duplicate or almost duplicate a validation photo.
            v=parts['val'][2];q=np.stack([vec(a) for a in pics])
            keep=[]
            for i in range(0,len(q),128):
                sim=q[i:i+128]@v.T
                keep.extend((np.flatnonzero(sim.max(1)<.97)+i).tolist())
            found=[found[i] for i in keep];pics=[pics[i] for i in keep]
        print(split,len(found),Counter(t['code'] for t in found))
        parts[split]=(np.stack(pics),found,np.stack([vec(a) for a in pics]))
        save(OUT/(split+'.json'),found)
        with (OUT/(split+'.npy')).open('xb') as fp:np.save(fp,parts[split][0])


def extract():
    from rc11_common import lease,guard
    import torch
    import torch.nn.functional as F
    from tsr_rc8_features import encoder
    with lease(),torch.inference_mode():
        enc=encoder('cuda')
        torch.backends.cudnn.allow_tf32=False
        for split in ['train','val']:
            x=np.load(OUT/(split+'.npy'),mmap_mode='r')
            chunks=[]
            for i in range(0,len(x),96):
                a=torch.tensor(x[i:i+96].copy(),device='cuda').float().flip(3)/255
                a=F.interpolate(((a-enc.mean)/enc.std).permute(0,3,1,2),size=(224,224),mode='bicubic',align_corners=False)
                with torch.autocast('cuda',dtype=torch.float16):
                    y=enc.net(pixel_values=a).last_hidden_state.float()
                chunks.append(F.normalize(torch.cat([F.normalize(y[:,0],dim=1),F.normalize(y[:,1:].mean(1),dim=1)],1),dim=1).cpu().numpy())
                if i%7680==0:print(split,i,guard())
            z=np.concatenate(chunks)
            check(np.isfinite(z).all(),'features')
            with (OUT/(split+'-feat.npy')).open('xb')as f:np.save(f,z)


def fit():
    train=read(OUT/'train.json')
    known=read(PATH/'labels.json')
    keep=[j for j,r in enumerate(known) if r['source']!='panoramax']
    labels=train+[known[i] for i in keep]
    x=np.concatenate([np.load(OUT/'train-feat.npy'),np.load(PATH/'train-crop.npy')[keep]])
    m=x.mean(0)
    x-=m;x/=np.linalg.norm(x,axis=1,keepdims=True).clip(.0001)
    y=np.array([CLASSES.index(r['code']) if r['code'] in CLASSES else 0 for r in labels])
    print('training',len(y),np.bincount(y))
    models=[]
    for k in (1,2,3):
        target=(y==k).astype('f')
        weight=np.where(target==1,8.,1.).astype('f')
        # Fixed regularization and class weights. Original estimates preserved.
        def obj(w):
            z=w.astype('f')
            a=x@z[:-1]+z[-1]
            e=(expit(a)-target)*weight
            loss=((np.logaddexp(0.,a.astype(float))-target*a)*weight).sum()+.01*np.dot(z[:-1],z[:-1])
            return loss,np.r_[x.T@e+.02*z[:-1],e.sum()].astype(float)
        fit=minimize(obj,np.zeros(x.shape[1]+1),method='L-BFGS-B',jac=True,options={'maxiter':140})
        print('class',k,fit.nit,fit.success)
        models.append(fit.x)
    beta=np.stack(models)
    with (OUT/'fitted.npz').open('xb')as f:np.savez(f,m=m,beta=beta)
    return m,beta


def score(split,m,beta):
    x=np.load(OUT/'val-feat.npy') if split=='val' else np.load(PATH/(split+'-crop.npy'))
    x-=m;x/=np.linalg.norm(x,axis=1,keepdims=True).clip(.0001)
    preds=expit(x@beta[:,:-1].T+beta[:,-1])
    if split=='val':
        tags=read(OUT/'val.json')
        items=[(r['code'],v)for r,v in zip(tags,preds)]
    else:
        items=[];pos=0
        for row,t,s in datasets(split):
            gt=[r[0] for r in t['gt']]
            ranked,_=rank(dict(front=gt,ignore=t['ignore']),[dict(box=b,score=q) for b,q in row['J']])
            ids=match(ranked,.5);signs={}
            for (_,b,_),i in zip(ranked,ids):
                if i is not None:signs[i]=preds[pos+row['boxes'].index(b)]
                if short_side(b)>=24 and (i is None or t['gt'][i][1] not in WEAK):
                    items.append(('outside',preds[pos+row['boxes'].index(b)]))
            for i,g in enumerate(t['gt']):
                if g[1] in WEAK and short_side(g[0])>=24:items.append((g[1],signs.get(i,np.zeros(3))))
            pos+=len(row['boxes'])
        check(pos==len(x),'alignment')
    res={}
    for thresh in [.5,.9]:
        counts=defaultdict(Counter)
        for truth,prob in items:
            k=CLASSES[int(prob.argmax())+1] if prob.max()>=thresh else 'outside'
            if truth in WEAK:counts[truth]['gt']+=1;counts[truth]['tp']+=int(truth==k)
            if k in WEAK:counts[k]['pred']+=1
        res[str(thresh)]=counts
        print(split,thresh,[(c[7:10],counts[c]['gt'],counts[c]['tp'],counts[c]['pred']) for c in CLASSES[1:]])
    return res


if __name__=='__main__':
    setup()
    if not (OUT/'train.npy').exists():crops()
    if not (OUT/'val-feat.npy').exists():extract()
    m,beta=fit()
    save(OUT/'result.json',{s:score(s,m,beta)for s in ['val','site','extended','cal']})
