"""Offline hypotheses. Never infer from target metadata."""
import numpy as np
from pe_guard import PE
from fewshot import CODES
CH='Warning_Child'
def family(sc,k,j):
 return np.array([sc[k+str(t)][j] for t in (1501,1502,1503)])
def child(sc,j,img):
 ix=CODES.index(CH)
 # Opposing arrows have two separated vertical strokes and a wide continuous gap.
 patch=img[27:46,19:45].astype('f').mean(2)
 v=(patch<np.percentile(patch,[15,85]).mean()).mean(0)
 if min(v[:11].max(),v[15:].max())>.6 and v[11:15].mean()<.10 and (v[9:17]<.16).sum()>=4:return False
 b,g,r=img.astype('f').transpose(2,0,1)
 red=(r>g*1.32+10)&(r>b*1.28+9)
 if red.mean()<.045 or red.mean()>.48:return False
 heads=np.vstack([family(sc,k,j) for k in ['control','real','extended']])
 if .11<red.mean()<.34 and sc['probe'][j,ix]>.50 and heads[:,ix].min()>.65 and heads[:,ix].mean()>.78:return True
 return bool(sc['whole'][j,ix]>.88 and heads[:,ix].mean()>.68 and (heads.argmax(1)==ix).sum()>=8)
def blue_candidate(sc,j,img,b):
 l,t,r,u=b
 if min(r-l,u-t)<12 or not .73<(r-l)/(u-t)<1.45:return None
 idx=CODES.index(PE)
 scores=[float(family(sc,k,j)[:,idx].mean()) for k in ('extended','real','control')]
 if min(scores)<=.1:return None
 blue,g,red=img[8:56,8:56].astype('f').transpose(2,0,1)
 if ((blue>g*1.03+4)&(blue>red*1.12+6)).mean()<=.16 or np.median(g)>=115:return None
 # A central bright pictogram with no distinct outer silhouettes is ambiguous.
 lum=(blue+g+red)/3
 mask=(lum>np.percentile(lum[2:46,2:46],65)) & (g>.65*blue)
 center=mask[17:40,19:26].mean()
 if center>max(mask[17:40,6:18].mean(),mask[17:40,27:39].mean()):return None
 return scores
def link(a,b):
 # Same source clip. Require approach motion with matching horizontal direction.
 if a['clip']!=b['clip']:return False
 if not .12<=b['time']-a['time']<=.95:return False
 l,t,r,u=a['box'];x,y,z,v=b['box']
 w=r-l;h=u-t
 if not 1.08<(z-x)/w<2.25 or not 1.03<(v-y)/h<2.35:return False
 if (x-l)*(l+r-a['width'])<=0 or abs(x-l)>6*w or abs(y-t)>3*h:return False
 return True
def track(rows):
 out=[]
 for j,b in enumerate(rows):
  for i,a in enumerate(rows):
   if not link(a,b):continue
   if max(a['scores'][0],b['scores'][0])>=.9 and max(min(a['scores']),min(b['scores']))>.55:
    out.append((i,j))
 # Extend at most one step with strong local consensus and consistent growth.
 for i,j in tuple(out):
  for k,c in enumerate(rows):
   if link(rows[j],c) and min(c['scores'])>.65 and (j,k) not in out:out.append((j,k))
 return out
