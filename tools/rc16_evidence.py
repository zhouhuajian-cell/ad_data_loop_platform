"""Train-only visual positive/negative evidence, including previously reviewed backgrounds."""
import sys
from pathlib import Path
import numpy as np
from rc16_context import D
from rc15_detect import setup
from rc15_freeze import check,read,sha,M,ROOT,SIGN
from rc15_similarity import G


def main():
    setup()
    import torch
    from rc11_common import lease,guard
    from torch.nn import functional as F
    from transformers import AutoModel
    meta=SIGN/'sign/verify/meta.json'
    check(sha(meta.read_bytes())=='55e207104e6e69d5aaf89be21f9b55b3fbc0d035f4d943a517ff188c94e2e0c7','train')
    rows={t['name']:t for t in map(__import__('json').loads,(M/'rc10_1228/data1/rows.jsonl').read_bytes().splitlines())}
    ids=read(meta)
    check(all(rows[r[0]]['split']=='train' for r in ids),'train only')
    images=np.load(meta.with_name('crops.npy'),mmap_mode='r')
    check(len(ids)==len(images),'crops')
    check(G.resolve()==G and D.resolve()==D and G.stat().st_dev==ROOT.stat().st_dev,'local')
    with lease(),torch.inference_mode():
        net=AutoModel.from_pretrained(str(G),local_files_only=True,use_safetensors=True,torch_dtype=torch.bfloat16).cuda().eval()
        mu=torch.tensor([.485,.456,.406],device='cuda')
        sd=torch.tensor([.229,.224,.225],device='cuda')
        parts=[]
        for i in range(0,len(images),48):
            a=torch.tensor(images[i:i+48].copy(),device='cuda').float().flip(3)/255
            a=F.interpolate(((a-mu)/sd).permute(0,3,1,2),size=(168,168),mode='bicubic',align_corners=False)
            y=net(pixel_values=a.bfloat16()).last_hidden_state.float()
            parts.append(F.normalize(torch.cat([F.normalize(y[:,0],dim=1),F.normalize(y[:,1:].mean(1),dim=1)],1),dim=1))
            if i%2400==0:print(i,len(images),guard())
        del net
        torch.cuda.empty_cache()
        X=torch.cat(parts)
        Y=torch.tensor([float(r[-1]=='sign')for r in ids],device='cuda')
        train=torch.tensor([.30 if r[-1]=='unmatched_weak' else 1. for r in ids],device='cuda')
        center=X.mean(0);X=F.normalize(X-center)
        betas=[]
        for reg in (.25,2.,12.):
            K=X.T@(X*train[:,None]);K.diagonal().add_(reg)
            bias=(Y*train).sum()/train.sum()
            betas.append(torch.linalg.solve(K,X.T@((Y-bias)*train)))
        coeff=torch.stack(betas,dim=1)
        for split in ('cal','road','auxiliary','extended','hold','fresh'):
            x=torch.tensor(np.load(ROOT/'giant'/(split+'.npy')),device='cuda',dtype=torch.float32)
            x=F.normalize(x-center)
            outputs=[]
            for z in x.split(192):
                v,i=(z@X.T).topk(32,dim=1)
                vote=(v*18).softmax(1)
                near=(vote*Y[i]).sum(1,keepdim=True)
                outputs.append(torch.cat([z@coeff+bias,near],dim=1).cpu().numpy())
            result=np.concatenate(outputs)
            check(np.isfinite(result).all(),'numeric')
            with (D/(split+'-verify.npy')).open('xb')as f:np.save(f,result)
            print(split,result.shape,guard())


if __name__=='__main__':main()
