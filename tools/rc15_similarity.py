"""Independent visual features for checking held-out confusions. No classification by identity."""
import hashlib,sys
from pathlib import Path
import numpy as np
from rc15_detect import setup
from rc15_freeze import ROOT,check,read,save
from rc15_repr import trainset

G=Path('/data/models/dinov2-giant')
OUT=ROOT/'giant'


def main():
    setup()
    import torch
    from rc11_common import lease,guard
    from transformers import AutoModel
    import torch.nn.functional as F
    check(G==G.resolve() and (G/'model.safetensors').resolve().parent==G,'backbone path')
    h=hashlib.sha256()
    with (G/'model.safetensors').open('rb')as f:
        for part in iter(lambda:f.read(2**22),b''):h.update(part)
    check(h.hexdigest()=='917d3c470db999d32a312f8542149be91c7cbac61ee8fb4b67ae3d82b79ce21f','backbone')
    OUT.mkdir(exist_ok=True)
    with lease(),torch.inference_mode():
        net=AutoModel.from_pretrained(str(G),local_files_only=True,use_safetensors=True,torch_dtype=torch.bfloat16)
        net.cuda().eval()
        mean=torch.tensor([.485,.456,.406],device='cuda')
        std=torch.tensor([.229,.224,.225],device='cuda')
        for name in sys.argv[1:]:
            if name=='train':
                x,labels=trainset()
                ix=read(ROOT/'learn/extended1501/external.json')['used']
                x=np.concatenate([x,np.load(ROOT/'extra/x.npy')[ix]])
            else:x=np.load(ROOT/'cache'/name/'crop.npy',mmap_mode='r')
            chunks=[]
            for i in range(0,len(x),32):
                a=torch.tensor(x[i:i+32].copy(),device='cuda').float().flip(3)/255
                a=F.interpolate(((a-mean)/std).permute(0,3,1,2),size=(168,168),mode='bicubic',align_corners=False)
                y=net(pixel_values=a.bfloat16()).last_hidden_state.float()
                chunks.append(F.normalize(torch.cat([F.normalize(y[:,0],dim=1),F.normalize(y[:,1:].mean(1),dim=1)],1),dim=1).cpu().numpy())
                if i%2048==0:print(name,i,len(x),guard())
            result=np.concatenate(chunks)
            check(np.isfinite(result).all(),'invalid embedding')
            with (OUT/(name+'.npy')).open('xb') as f:np.save(f,result.astype(np.float16))
            print('done',name,result.shape)


if __name__=='__main__':main()
