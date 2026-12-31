from ro_fit2 import *
from ro_predict2 import refine
def calc():
 X,d,g,y=loadro()
 tr,te=split(g,y)
 p=np.load(dest/'scores.npz');L=p['L'];N=p['N']
 pred=refine(d[:,0],d[:,1],L,N,np.load(dest/'icons.npy'),np.load(dest/'zonevotes.npy'),np.load('ro_feats.npz')['im'])
 return np.c_[d,pred],y,tr,te
if __name__=='__main__':
 P,y,tr,te=calc()
 print('changed',(P[:,1]!=P[:,2]).sum())
 for c in [30,3,20,21,35,36,6]:
  print(c,'all',list((P==c).sum(0)), 'hold', list(((P[te]==c)&(y[te,None]==c)).sum(0)),list(((P[te]==c)&(y[te,None]!=c)).sum(0)))
 for m in [tr,te]:
  print('matched',m.sum(),(P[m]==y[m,None]).sum(0))
  print('errors',[(i,int(y[i]),int(P[i,2])) for i in np.where(m&(P[:,2]!=y))[0]][:25])
 im=np.load('ro_feats.npz')['im']
 idx=[i for i,r in enumerate(P) if r[2] in (6,3,20,21,35,36,30) or r[2]!=r[1]]
 for c in [20,21,35,36,30,3,6]:
  hits=[i for i in idx if P[i,2]==c]
  if hits:contact(im,hits[:144],out/f'res{c}.jpg',60)
 contact(im,[i for i in idx if P[i,2]==0 and P[i,1]!=0][:144],out/'dropped.jpg',54)
