from ro_fit2 import *
def appearance(im):
 gray=cv2.cvtColor(cv2.resize(im,(64,64)),cv2.COLOR_BGR2GRAY).astype('f')
 b,g,r=cv2.resize(im,(64,64)).astype('f').transpose(2,0,1)
 ink=np.clip((cv2.GaussianBlur(gray,(0,0),5)-gray)/max(12,gray.std()),0,1)
 ink[(r>1.34*g)&(r>1.3*b)]=0
 yy,xx=np.indices(ink.shape);ink[(yy<17)|(yy>48)|(abs(xx-32)>(yy-8)*.57)]=0
 return norm(cv2.resize(ink,(16,16),interpolation=cv2.INTER_AREA).ravel())
def train_tri():
 X,d,g,y=loadro();tr,te=split(g,y)
 im=np.load('ro_feats.npz')['im']
 bank=[];target=[];wt=[]
 def add(img,l,weight):
  for tile in (img,img[:,::-1]):
   bank.append(appearance(tile));target.append(l);wt.append(weight)
 for i in np.where(tr&np.isin(d[:,0:2],[20,21]).any(1))[0]:
  add(im[i],{20:1,21:2,35:3}.get(y[i],0),2)
 for path in ['ext.json','guard.json']:
  for k,(j,cc,split1,*_) in json.load(open(path)).items():
   if cc=='nl' or split1!='train':continue
   if path=='ext.json' and j not in [3,4,5,13]:continue
   if path=='guard.json' and j not in [10,12,14,15,16,18,19,20,21,22,23,24,25]:continue
   add(cv2.imread('crop/'+k+'.png'),{3:1,4:2,5:3}.get(j,0),1)
 bank=np.stack(bank);t=np.eye(4)[target]
 A=np.exp(6*(bank@bank.T-1));A.flat[::len(A)+1]+=.12/np.array(wt)
 beta=np.linalg.solve(A,t)
 np.savez(dest/'icon.npz',bank=bank,beta=beta)
def infer(images):
 m=np.load(dest/'icon.npz')
 V=np.stack([appearance(x) for x in images])
 return np.exp(6*(V@m['bank'].T-1))@m['beta']
if __name__=='__main__':
 train_tri()
 ro=np.load('ro_feats.npz');idx=np.where(np.isin(ro['d'],[20,21]).any(1))[0]
 v=np.zeros((len(ro['d']),4));v[idx]=infer(ro['im'][idx])
 np.save(dest/'icons.npy',v)
 print('icons',len(idx),np.max(v,axis=0))
