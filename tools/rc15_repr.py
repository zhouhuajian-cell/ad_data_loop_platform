"""Frozen DINOv2 embeddings. Only annotated train crops and approved real tracks enter the fit."""
import numpy as np
from rc15_learn import *


def trainset():
    x=np.load(SIGNS/'cache/train.npy',mmap_mode='c')
    fix=np.load(TOP/'corrections.npz')
    x[fix['ids']]=fix['pixels']
    meta=read(SIGNS/'cache/train.json')
    groups={}
    for i,r in enumerate(meta):
        b=r['box']
        if min(b[2]-b[0],b[3]-b[1])<14 and r['code'] not in WEAK:continue
        groups.setdefault(r['code'],[]).append(i)
    np.random.seed(1510)
    use=[]
    for k,values in sorted(groups.items()):
        eu=[i for i in values if meta[i]['country'] in ('AT','CZ','DE','RU','SK')]
        pool=eu if len(eu)>80 else values
        n=4800 if k=='Other' else 410
        use.extend(np.random.choice(pool,size=min(n,len(pool)),replace=False).tolist())
    aug=read(OUT/'labels.json');extra=np.load(OUT/'add.npy')
    labels=[dict(code=meta[i]['code'],source='train',country=meta[i]['country']) for i in use]+aug
    return np.concatenate([x[use],extra]),labels


def main():
    setup()
    from rc11_common import lease,guard
    import torch
    import torch.nn.functional as F
    from tsr_rc8_features import encoder
    dest=ROOT/'visual'
    dest.mkdir(exist_ok=True)
    with lease(),torch.inference_mode():
        enc=encoder('cuda')
        torch.backends.cudnn.allow_tf32=False
        for split in sys.argv[1:]:
            if split=='train':
                x,labels=trainset();save(dest/'labels.json',labels)
            else:x=np.load(ROOT/'cache'/split/'crop.npy',mmap_mode='r')
            chunks=[];start=time.monotonic()
            for i in range(0,len(x),96):
                a=torch.tensor(x[i:i+96].copy(),device='cuda').float().flip(3)/255
                a=F.interpolate(((a-enc.mean)/enc.std).permute(0,3,1,2),size=(140,140),mode='bicubic',align_corners=False)
                with torch.autocast('cuda',dtype=torch.float16):
                    y=enc.net(pixel_values=a).last_hidden_state.float()
                chunks.append(F.normalize(torch.cat([F.normalize(y[:,0],dim=1),F.normalize(y[:,1:].mean(1),dim=1)],1),dim=1).cpu().numpy())
                if i%1920==0:print(split,i,len(x),round(time.monotonic()-start,1),guard())
            a=np.concatenate(chunks)
            check(np.isfinite(a).all(),'nonfinite encoding')
            with (dest/(split+'.npy')).open('xb')as f:np.save(f,a)
            print('done',split,a.shape)


if __name__=='__main__':main()
