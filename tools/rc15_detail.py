"""Two synchronized views through the existing fixed DINOv2-S encoder for transfer."""
from rc15_repr import *


def run():
    setup()
    from rc11_common import lease,guard
    import torch
    import torch.nn.functional as F
    from tsr_rc8_features import encoder
    dest=ROOT/'detail';dest.mkdir(exist_ok=True)
    with lease(),torch.inference_mode():
        enc=encoder('cuda')
        torch.backends.cudnn.allow_tf32=False
        for split in sys.argv[1:]:
            if split=='train':
                x,lab=trainset()
                base=ROOT/'extra'
                sample=read(base/'source.json')['samples']
                ids=read(OUT/'extended1501/external.json')['used']
                x=np.concatenate([x,np.load(base/'x.npy')[ids]])
                lab.extend(dict(code=sample[i]['code'],source='panoramax',country=sample[i]['cc'])for i in ids)
                save(dest/'labels.json',lab)
            for name in (('crop',) if split=='train' else ('crop','wide')):
                if split!='train':x=np.load(ROOT/'cache'/split/(name+'.npy'),mmap_mode='r')
                chunks=[];start=time.monotonic()
                for i in range(0,len(x),96):
                    a=torch.tensor(x[i:i+96].copy(),device='cuda').float().flip(3)/255
                    a=F.interpolate(((a-enc.mean)/enc.std).permute(0,3,1,2),size=(224,224),mode='bicubic',align_corners=False)
                    with torch.autocast('cuda',dtype=torch.float16):
                        y=enc.net(pixel_values=a).last_hidden_state.float()
                    chunks.append(F.normalize(torch.cat([F.normalize(y[:,0],dim=1),F.normalize(y[:,1:].mean(1),dim=1)],1),dim=1).cpu().numpy())
                    if i%7680==0:print(split,name,i,len(x),guard())
                a=np.concatenate(chunks)
                check(np.isfinite(a).all(),'nonfinite')
                with (dest/(split+'-'+name+'.npy')).open('xb')as f:np.save(f,a)
                print('done',split,name,len(x),round(time.monotonic()-start,2))


if __name__=='__main__':run()
