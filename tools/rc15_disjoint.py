"""Frame-level archive audit. Similarity is a screen only and cannot prove route independence."""
from rc15_freeze import *


def features(r):
    import cv2, numpy as np
    path=Path(r['path'])
    check(path.resolve()==path and M in path.parents,'local images only')
    blob=path.read_bytes()
    check(sha(blob)==r['sha'],'source digest')
    im=cv2.imdecode(np.frombuffer(blob,np.uint8),cv2.IMREAD_REDUCED_GRAYSCALE_8)
    h,w=im.shape
    g=cv2.resize(im[round(.08*h):round(.76*h),round(.06*w):round(.94*w)],(48,24),interpolation=cv2.INTER_AREA)
    a=cv2.dct(g.astype(np.float32))[:10,:10].ravel()[1:]
    v=g.astype(np.float32).ravel()
    v-=v.mean()
    return np.sign(a-np.median(a)),v/max(.001,np.linalg.norm(v))


def pool():
    used={}
    for r in map(json.loads,(OLD/'gt02/ledger.jsonl').read_bytes().splitlines()):
        if r['country'] in TARGET:
            used[r['sha']]=dict(sha=r['sha'],path=str(M/'v3-ro-20261226/raw'/r['path']))
    for f in sorted((OLD/'panels1').glob('*.jsonl')):
        for r in map(json.loads,f.read_bytes().splitlines()):
            if r['country'] in TARGET:used[r['sha']]=r
    return list(used.values())


def main():
    local()
    import cv2,numpy as np
    cv2.setNumThreads(1)
    prior=pool()
    hold=read(ROOT/'locked/hold.json')
    others=sum((read(ROOT/'locked'/(s+'.json')) for s in ['cal','transfer','auxiliary']),[])
    rows=hold+others+prior
    check(len({r['sha'] for r in rows})==len(rows),'exact duplicate')
    arrays=[]
    with ThreadPoolExecutor(3) as p:
        for i in range(0,len(rows),256):
            arrays.extend(p.map(features,rows[i:i+256]))
            if i%2048==0:print(i,len(rows))
    A,B=(np.stack(q) for q in zip(*arrays))
    N=len(hold)
    H=(A[:N]@A.T)/98
    C=B[:N]@B.T
    log={}
    for label,lo,hi in [('within',0,N),('other',N,3000),('prior',3000,len(rows))]:
        q=H[:,lo:hi].copy();r=C[:,lo:hi].copy()
        if lo==0:np.fill_diagonal(q,-1);np.fill_diagonal(r,-1)
        pairs=np.argwhere(((q>=.84)&(r>=.92)) | (r>=.97))
        log[label]=dict(n=hi-lo,closest_corr=float(r.max()),closest_hash=float(q.max()),
                        pairs=[[hold[i]['sha'],rows[j+lo]['sha'],round(float(q[i,j]),4),
                                round(float(r[i,j]),4)] for i,j in pairs if lo or i<j])
        print(label,len(log[label]['pairs']),log[label]['closest_corr'],log[label]['closest_hash'])
    save(ROOT/'disjoint.json',log)


if __name__=='__main__':main()
