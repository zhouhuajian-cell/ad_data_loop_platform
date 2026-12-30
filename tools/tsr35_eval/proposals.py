from core35 import *
from rc11_metrics import rank,match
import torch
import torch.nn.functional as F
from rc12_signnet import crop
import cv2
cv2.setNumThreads(1)
def batches(s):
    if s=='unseen':
        take=splits()
        rows=[x for x in index('unseen_atcz') if x['sha'] in take]
        gold={x['sha']:x for x in load(R/'locked/unseen_atcz.json')}
        arrays=dict(np.load('unseen.npz'))
        for arm in ['control','real','extended']:
            arrays[arm]=np.mean([arrays[arm+str(j)] for j in range(1501,1504)],axis=0)
        at=0
        for r in rows:
            n=len(r['boxes']);sl=slice(at,at+n);at+=n
            a=cv2.imread(str(R/'images'/(r['sha']+'.jpg')))
            yield r,gold[r['sha']],{k:v[sl] for k,v in arrays.items()},[crop(a,b) for b in r['boxes']],arrays['features'][sl]
        assert at==len(arrays['features'])
        return
    subset=s=='stratified'
    key='site' if subset else s
    keep=set(load('selected.json')) if subset else None
    c=np.load(ROOT/'cache'/key/'crop.npy',mmap_mode='r')
    em=np.load(ROOT/'visual'/(key+'.npy'),mmap_mode='r')
    vec=np.load(ROOT/'detail'/(key+'-crop.npy'),mmap_mode='r')
    ck=torch.load(ROOT/'visual/probe-real.pt',map_location='cpu',weights_only=False)
    head=torch.nn.Linear(768,36)
    head.load_state_dict(ck['state'])
    if vec is not None:
        with torch.inference_mode():probe=head(F.normalize(torch.from_numpy(vec.copy())-ck['mean'].float(),dim=1)*16).softmax(1).numpy()
    at=offset=0
    for row,t,ss in datasets(key):
        n=len(row['boxes']);sl=slice(at,at+n);at+=n
        if subset and row['sha'] not in keep:
            offset+=n
            continue
        a=em[sl].copy()
        if vec is not None:
            ix=list(range(n))
            ss['probe']=ss['probe'].copy()
            ss['probe'][ix]=probe[offset:offset+len(ix)]
            a[ix]=vec[offset:offset+len(ix)];offset+=len(ix)
        yield row,t,ss,c[sl],a
    if vec is not None:assert offset==len(vec)
def extract(r,sc,im,features):
    boxes=r['boxes']
    if not boxes:return []
    preds=recognize(sc,boxes,'fusion-guard')
    zero=np.zeros((len(boxes),36))
    preds=refine(r,sc,zero,preds,im)
    sim=(features@bank().T).max(axis=1)
    primary={tuple(b):q for b,q in r['M']}
    sec={tuple(b):q for b,q in r['J']}
    pool={tuple(b):q for b,q,_ in r['pool']}
    res=[]
    for i,box in enumerate(boxes):
        k=tuple(box)
        ismain=k in primary
        if not ismain and any(iou(p,box)>.40 for p in primary):continue
        code,why=decide(preds[i],CODES,sc,i,sim[i],style=zero[i])
        heads=np.stack([sc[name][i] for name in ['base','whole','extended','real','control','probe']])
        votes=.2*heads[0]+.1*heads[1]+.7*heads[2:5].mean(0)
        cls=int(votes[:35].argmax())
        if code!='Other':cls=CODES.index(code)
        eligible=code!='Other' or (cls>0 and votes[cls]>.20 and why not in ('negative','invalid'))
        if not ismain and not eligible:continue
        if cls==0 and not ismain:continue
        p=heads[:,cls]
        w,h=box[2]-box[0],box[3]-box[1]
        jscore=max([q*iou(box,b) for b,q in sec.items()] or [0])
        pscore=max([q*iou(box,b) for b,q in pool.items()] or [0])
        feat=[float(ismain),float(k in sec),float(k in pool),primary.get(k,0),jscore,pscore,
              np.log(max(1,min(w,h))),abs(np.log(max(.01,w/max(h,1)))),float(code!='Other'),sim[i],
              *p,p.mean(),p.min(),p.std(),(heads.argmax(1)==cls).mean(),votes[cls],votes[cls]-np.max(np.delete(votes,cls)),
              heads[:,0].mean(),heads[:5,0].max(),float(short_side(box)<24)]
        res.append((box,primary.get(k),code,CODES[cls] if eligible else 'Other',np.array(feat,float)))
    return res
def build(s):
    import pickle
    z=[]
    for r,t,sc,im,features in batches(s):
        rows=extract(r,sc,im,features)
        z.append((r['sha'],r['country'],dict(gt=t['gt'],ignore=t['ignore']),rows))
    print(s,len(z),sum(len(r[-1]) for r in z),flush=True)
    Path(s+'.pkl').write_bytes(pickle.dumps(z))
if __name__=='__main__':
 for s in sys.argv[1:]:build(s)
