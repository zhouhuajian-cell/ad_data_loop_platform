import cv2,json,numpy as np
from pathlib import Path
from functools import lru_cache
cv2.setNumThreads(1)
y,x=np.mgrid[:48,:48]
inside=(y>12)&(y<40)&(abs(x-23.5)<.53*(y-6))
def norm(a):
 z=a-a.mean(-1,keepdims=True)
 return z/np.maximum(np.linalg.norm(z,axis=-1,keepdims=True),1e-6)
@lru_cache(None)
def templates(cc):
 mats=[];labels=[]
 for f in sorted((Path('/data/tsr_library_v2')/cc).glob('warning_*.png')):
  a=cv2.imread(str(f),-1)
  if a is None or a.ndim!=3 or a.shape[2]!=4:continue
  rr,cc1=np.where(a[:,:,3]>128)
  if not len(rr):continue
  patch=cv2.resize(a[rr.min():rr.max()+1,cc1.min():cc1.max()+1,:3],(48,48),interpolation=cv2.INTER_AREA)
  g=cv2.cvtColor(patch,cv2.COLOR_BGR2GRAY)
  for k in (.9,1.,1.1):
   for dx in [-2,0,2]:
    for dy in [-2,0,2]:
     h=cv2.getRotationMatrix2D((23.5,24),0,k);h[:,2]+=[dx,dy]
     m=cv2.GaussianBlur(cv2.warpAffine(g,h,(48,48)),(5,5),1.1)
     mats.append(m[inside]);labels.append(f.name.startswith('warning_child'))
 return norm(np.array(mats,'f')),np.array(labels)
def similarity(a,cc):
 mats,labs=templates(cc)
 if not labs.any() or labs.all():return 0.,0.
 g=cv2.cvtColor(cv2.resize(a,(48,48)),cv2.COLOR_BGR2GRAY)
 v=cv2.GaussianBlur(g,(5,5),1.1)[inside].astype('f')
 score=mats@norm(v)
 return float(score[labs].max()),float(score[~labs].max())
if __name__=='__main__':
 for folder in ['v5','childsim5']:
  d=Path(folder)
  countries={r['sha']:r['country'] for r in json.load(open(d/'inputs.json'))}
  visited=set()
  for sha,j,b,p,yes in json.load(open(d/'refine.local')):
   if (sha,j) in visited:continue
   visited.add((sha,j));l,t,r,u=p
   im=cv2.imread(str(d/'images'/(sha+'.jpg')))
   a,c=similarity(im[t:u,l:r],countries[sha])
   if a>.4 or folder=='childsim5':print(folder,b,round(a,3),round(c,3))
def strong(a,cc):
 positive,negative=similarity(a,cc)
 return positive>=.85 and positive-negative>=.15
def matches(root):
 d=Path(root)
 if not (d/'refine.local').exists():return set()
 countries={r['sha']:r['country'] for r in json.load(open(d/'inputs.json'))}
 visited=set();result=set()
 for sha,j,b,p,yes in json.load(open(d/'refine.local')):
  if (sha,j) in visited:continue
  visited.add((sha,j));l,t,r,u=p
  im=cv2.imread(str(d/'images'/(sha+'.jpg')))
  if strong(im[t:u,l:r],countries[sha]):result.add((sha,j))
 return result
