"""Reassemble the RC14 real detection boxes without consulting held-out labels during inference."""
import gzip
import numpy as np
from rc15_freeze import ROOT,SIGN,read,local,check,sha,save
from rc15_joint import TOP


def main():
    local()
    loc=ROOT/'cache/site'
    loc.mkdir(parents=True,exist_ok=True)
    src=np.load(TOP/'first.npy',mmap_mode='r')
    wide=np.load(ROOT/'weak/eval.npy',mmap_mode='r')
    lookup={(t['sha'],tuple(t['box'])):i for i,t in enumerate(read(ROOT/'weak/eval.json'))}
    check(len(lookup)==len(wide),'wide cache')
    rows=[];ptr=0
    cropped=[];context=[]
    for r in map(__import__('json').loads,gzip.open(TOP/'inputs.gz')):
        sid,cc,m,j,e=r
        keys=list(dict.fromkeys(tuple(v[0])for v in m+j+e))
        keep=list(dict.fromkeys(tuple(v[0])for v in m+j))
        rows.append(dict(sha=sid,country=cc,M=m,J=j,boxes=keep,pool=[]))
        for b in keep:
            cropped.append(src[ptr+keys.index(b)])
            pos=lookup.get((sid,b))
            context.append(wide[pos] if pos is not None else np.zeros_like(wide[0]))
        ptr+=len(keys)
    check(len(rows)==6666 and ptr==len(src),'RC14 input drift')
    for filename,arr in [('crop',cropped),('wide',context)]:
        with (loc/(filename+'.npy')).open('xb')as f:np.save(f,np.stack(arr))
    save(loc/'index.json',rows)
    print('site',len(rows),len(cropped))


if __name__=='__main__':main()
