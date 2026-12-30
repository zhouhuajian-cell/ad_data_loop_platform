from train6 import *
def learn():
 x=[];y=[]
 for d in ('v10','v11'):
  samples=read(d+'/de.local');z=np.load(d+'/de.npz')['features']
  for a,(split,k,c) in zip(z,samples):
   if split=='train' and k in ('bicycle:start','no_bicycle','pedestrian_bicycle:designated','hazard:bicycle'):
    x.append(a);y.append(1. if c==targets[6] else -1.)
 avg=np.mean(x,axis=0)
 features=norm(np.stack(x)-avg)
 coeff=features.T@np.linalg.solve(features@features.T+np.eye(len(x))*.5,y)
 np.savez('v11/bike.npz',mean=avg,beta=coeff)
if __name__=='__main__':learn()
