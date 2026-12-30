from train6 import *
import cv2
def evidence(im,b):
 l,t,r,u=map(round,b)
 if min(r-l,u-t)<10:return (0,0,0)
 tile=cv2.resize(im[t:u,l:r],(48,48))
 blue,green,red=tile.astype('f').transpose(2,0,1)
 y,x=np.mgrid[:48,:48]
 center=(x>4)&(x<43)&(y>4)&(y<43)
 redmask=(red>green*1.28+8)&(red>blue*1.24+8)
 dark=(green<np.percentile(green,30))&(green<125)
 bl=(blue>green*1.11+9)&(blue>red*1.17+8)
 def slash(mask):
  peak=0
  for slope in (.75,1,1.25):
   for bias in (-4,0,4):
    dist=abs(y-23.5+slope*(x-23.5)-bias)
    axis=(dist<3)&center;side=(dist>7)&center
    peak=max(peak,mask[axis].mean()-mask[side].mean())
  return peak
 return (slash(redmask),slash(dark),bl[center].mean())
def classify(x,model):
 z=norm(x-model['mean'])
 logit=np.c_[z,np.ones(len(z),'f')]@model['beta']
 ix=[codes.index(k) for k in targets]
 pairs=logit[:,ix].reshape(len(z),4,2)
 background=np.delete(logit,ix,axis=1).max(1);out=[]
 for p,bg in zip(pairs,background):
  mass=p.sum(1);k=int(mass.argmax());a,b=p[k]
  out.append((k,float(a),float(b),float(mass[k]-max(bg,np.delete(mass,k).max()))))
 return out
