"""Locked crop-only check for underrepresented labels. Independent of full-frame evaluation."""
from rc15_support import SRC,MAPPING
from rc15_measure import *
from rc15_learn import OUT,SIGNS,TOP,load_model,WHOLE,INIT
from rc15_detect import setup
from PIL import Image
import io,zipfile
DEST=ROOT/'crop-test'


def digest(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def collect():
    import cv2
    cv2.setNumThreads(1)
    protect=read(ROOT/'extra/source.json')['samples']
    taken=set()
    for r in protect:taken.update([r['sha'],r['pixel'],r['name'].split('/')[-1]])
    xp=np.load(ROOT/'extra/x.npy')
    def vector(im):
        x=cv2.resize(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),(24,24),interpolation=cv2.INTER_AREA).astype('f')
        x=x.flatten()-x.mean()
        return x/max(.001,np.linalg.norm(x))
    support=np.stack([vector(a) for a in xp])
    records=[];images=[];fail=Counter();total=Counter()
    for path in sorted(SRC.glob('Panoramax*/val.zip')):
        check(path.resolve()==path and path.stat().st_dev==DEST.stat().st_dev,'unexpected volume')
        with zipfile.ZipFile(path)as z:
            for name in sorted(z.namelist()):
                if not name.endswith(('.jpg','.jpeg','.png')):continue
                part,k,f=name.split('/')
                check(part=='val','partition')
                data=z.read(name);sid=digest(data)
                im=Image.open(io.BytesIO(data)).convert('RGB')
                ids={sid,digest(im.tobytes()),f}
                code=MAPPING.get(k,'outside')
                total[code]+=1
                if ids&taken:fail[code+' repeat']+=1;continue
                taken.update(ids)
                if min(im.size)<24:fail[code+' tiny']+=1;continue
                a=np.array(im.resize((64,64)))[:,:,::-1].copy()
                images.append(a)
                records.append(dict(sid=sid,code=code,category=k,cc=f.split('_')[0],size=im.size))
    sim=np.stack([vector(a) for a in images])@support.T
    accepted=[];keep=[]
    for j,t in enumerate(records):
        if sim[j].max()>=.97:fail[t['code']+' near']+=1;continue
        keep.append(j);accepted.append(t)
    print('inventory',len(accepted),total,fail)
    save(DEST/'cohort.json',dict(records=accepted,all=total,excluded=fail))
    return np.stack([images[j]for j in keep]),accepted


def predict(x):
    import torch
    from rc11_common import lease
    from rc12_signnet import normalize
    models={'base':(SIGNS/'run/final.pt',INIT),'whole':(TOP/'whole.pt',WHOLE)}
    for kind in ['control','real','extended']:
        for seed in (1501,1502,1503):
            d=OUT/(kind+str(seed))
            models[kind+str(seed)]=(d/'model.pt',read(d/'done.json')['sha'])
    outputs={}
    with lease(),torch.inference_mode():
        torch.backends.cudnn.allow_tf32=False
        torch.backends.cuda.matmul.allow_tf32=False
        for name,(p,pin)in models.items():
            model=load_model(p,pin).eval().cuda()
            check(not any(v.training for v in model.modules()),'model in training mode')
            y=np.concatenate([model(normalize(torch.from_numpy(x[i:i+192]).cuda()))[:,:36].softmax(1).cpu().numpy()
                              for i in range(0,len(x),192)])
            check(np.isfinite(y).all(),'score')
            outputs[name]=y
            print(name,len(y))
    for kind in ('control','real','extended'):
        outputs[kind]=np.mean([outputs[kind+str(n)]for n in (1501,1502,1503)],axis=0)
    return outputs


def score(records,preds):
    result={}
    for name,data in preds.items():
        result[name]={}
        for cutoff in (0.,.5,.9):
            d=defaultdict(Counter)
            for t,v in zip(records,data):
                p=CODES[v.argmax()] if v.max()>=cutoff else 'abstain'
                if t['code'] in WEAK:
                    d[t['code']]['gt']+=1;d[t['code']]['tp_gt']+=int(p==t['code'])
                if p in WEAK:
                    d[p]['pred']+=1;d[p]['tp_pred']+=int(t['code']==p)
            for k in WEAK:
                for f in FIELDS:d[k][f]+=0
            d['TOTAL']={f:sum(v[f] for v in d.values())for f in FIELDS}
            result[name][str(cutoff)]=d
            if name in ['base','control','real','extended']:print(name,cutoff,brief(d['TOTAL']),[(k[7:10],d[k]['tp_gt'],d[k]['gt'],d[k]['pred'])for k in sorted(WEAK)])
    return result


if __name__=='__main__':
    setup()
    DEST.mkdir()
    x,records=collect()
    preds=predict(x)
    save(DEST/'readout.json',dict(scores=score(records,preds),n=len(x),counts=Counter(t['code']for t in records)))
