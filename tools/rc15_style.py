"""Linear visual agreement check on the disjoint support gallery, without held-out fitting."""
import sys
from rc15_fused import *
from scipy.linalg import solve


def train():
    z=read(PATH/'labels.json')
    x=np.load(G/'train.npy').astype('f')
    check(len(x)==len(z),'label alignment')
    ids=np.asarray([CODES.index(t['code'])for t in z])
    w=np.maximum(1,np.bincount(ids)[ids])**(-.55)
    w=(w/w.mean()).astype('f')
    mean=np.average(x,axis=0,weights=w)
    x-=mean
    x/=np.linalg.norm(x,axis=1,keepdims=True).clip(.0001)
    design=np.c_[x,np.ones(len(ids),'f')]
    y=np.eye(36,dtype='f')[ids]
    lhs=design.T@(design*w[:,None]);rhs=design.T@(y*w[:,None])
    lhs.flat[::len(lhs)+1]+=2.
    beta=solve(lhs,rhs,assume_a='pos')
    check(np.isfinite(beta).all(),'fitting')
    with (G/'visual-head.npz').open('xb')as f:np.savez(f,beta=beta,mean=mean)
    print('fit',beta.shape)


def score(split):
    weights=np.load(G/'visual-head.npz')
    x=np.load(G/(split+'.npy')).astype('f')
    x-=weights['mean']
    x/=np.linalg.norm(x,axis=1,keepdims=True).clip(.0001)
    score=np.c_[x,np.ones(len(x),'f')]@weights['beta']
    check(np.isfinite(score).all(),'style output')
    with (G/(split+'-style.npy')).open('xb')as f:np.save(f,score)
    print('estimated',split,len(x))


if __name__=='__main__':
    local()
    for k in sys.argv[1:]:
        if k=='train':train()
        else:score(k)
