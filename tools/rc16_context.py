"""Read verified archived frames and cache proposal-centered context, with no target labels."""
import sys,time,hashlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from rc15_detect import setup
from rc15_freeze import ROOT,read,check,sha,save
from rc15_joint import image
D=ROOT/'rc16'


def crop(im,b,scale):
    import cv2
    x,y,r,v=b
    w,h=r-x,v-y
    cx,cy=(x+r)/2,(y+v)/2
    width,height=max(36,w*scale),max(36,h*scale)
    rect=im[max(0,int(cy-height/2)):int(cy+height/2+.5),max(0,int(cx-width/2)):int(cx+width/2+.5)]
    return cv2.resize(rect,(168,168),interpolation=cv2.INTER_CUBIC)


def prepare(t):
    im=image(t)
    return [crop(im,b,k) for b,*_ in t['pool'] for k in (1.6,3.5)]


def main():
    setup()
    from rc11_common import lease,guard
    import torch
    from torch.nn import functional as F
    from transformers import AutoModel
    model=Path('/data/models/dinov2-giant')
    check(D.resolve()==D and D.stat().st_dev==ROOT.stat().st_dev and model.resolve()==model,'local')
    with lease(),torch.inference_mode(),ThreadPoolExecutor(3)as pool:
        net=AutoModel.from_pretrained(str(model),local_files_only=True,use_safetensors=True,torch_dtype=torch.bfloat16).cuda().eval()
        mu=torch.tensor([.485,.456,.406],device='cuda')
        sigma=torch.tensor([.229,.224,.225],device='cuda')
        for name in sys.argv[1:]:
            out=D/(name+'-context.npy')
            check(not out.exists(),name)
            rows=read(ROOT/'cache'/name/'index.json')
            sources=read(ROOT/'locked'/(name+'.inputs'))
            check([t['sha']for t in rows]==[r['sha']for r in sources],'alignment')
            start=time.monotonic()
            tmp=[];res=[]
            def flush():
                a=torch.tensor(np.stack(tmp),device='cuda').float().flip(3)/255
                y=net(pixel_values=((a-mu)/sigma).permute(0,3,1,2).bfloat16()).last_hidden_state.float()
                res.append(F.normalize(torch.cat([F.normalize(y[:,0],dim=1),F.normalize(y[:,1:].mean(1),dim=1)],1),dim=1).cpu().numpy())
                tmp.clear()
            for i in range(0,len(rows),72):
                items=[dict(t,path=r['path']) for t,r in zip(rows[i:i+72],sources[i:i+72])]
                for pics in pool.map(prepare,items):
                    for pic in pics:
                        tmp.append(pic)
                        if len(tmp)==40:flush()
                if i%288==0:print(name,i,len(rows),round(time.monotonic()-start,2),guard())
            if tmp:flush()
            z=np.concatenate(res).reshape(-1,2,3072)
            check(len(z)==sum(len(t['pool'])for t in rows) and np.isfinite(z).all(),'coverage')
            with out.open('xb')as f:np.save(f,z.astype('f2'))
            print('done',name,z.shape,sha(out.read_bytes()))


if __name__=='__main__':main()
