"""Additional pedestrian-zone end check, offline only."""
import numpy as np
import cv2
from fewshot import CODES,normalize,WEAK
PE=WEAK[3]
def profile(im):
 b,g,r=im.astype('f').transpose(2,0,1)
 y,x=np.mgrid[:64,:64]
 mid=(x>7)&(x<56)&(y>7)&(y<56)
 red=(r>g*1.15+7)&(r>b*1.10+5)
 blue=(b>g*1.03+4)&(b>r*1.12+6)
 strength=0
 for slope in (.65,.8,1.,1.2,1.4):
  for shift in (-6,0,6):
   dist=abs((y-32)+slope*(x-32)-shift)
   a=mid&(dist<5)
   flank=mid&(dist>10)
   ratio=red[a].mean()-red[flank].mean()
   strength=max(strength,ratio)
 return float(strength),float(blue[mid].mean())
def stats(sc,model,i,im):
 idx=CODES.index(PE)
 x=normalize(sc['features'][i:i+1]-model['mean'])[0]
 value=np.r_[x,1.]@model['beta']
 lead=value[idx]-np.delete(value,idx).max()
 ext=np.mean([sc['extended'+str(j)][i,idx] for j in (1501,1502,1503)])
 weak=min(sc['weak0'][i,10],sc['weak1'][i,10])
 near=x@model['refs'].T
 support=near[model['labels']==idx].max()
 opposing=near[model['labels']!=idx].max()
 red,blue=profile(im)
 return list(map(float,(value[idx],lead,ext,weak,support-opposing,red,blue)))
def classify(old,vals):
 s,lead,ext,weak,margin,slash,blue=vals
 if old!='Other':return old
 appearance=slash>.17 and blue>.055
 if weak>=.90 and ext>=.90 and appearance:return PE
 if s>=.22 and lead>.04 and ext>=.85:return PE
 if s>=.21 and lead>.015 and slash>.55 and blue>.12 and margin>-.05 and (ext>=.17 or margin>.08):return PE
 return old
