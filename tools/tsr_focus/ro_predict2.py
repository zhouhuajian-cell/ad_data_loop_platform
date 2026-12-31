import numpy as np
# Input is the old production class and the first shadow class (semantic IDs).
def refine(old,rc1,L,N,icon=None,zone=None,images=None):
 out=rc1.copy()
 a,b,c,stop,k,w,r,ad=L.T
 na,nb,nc,ns,nk,nw,nr,nd=N.T
 # Require agreement on both the icon and the local visual neighbourhood.
 out[(rc1==30)&((ad>.38)|(nd>.66)|((a>.52)&(stop<.48)&(ns<.61)))]=0
 out[(rc1==3)&((c<.48)|(a>c)|(nc<.42))]=0
 out[(rc1==6)&(a>.70)&(a>b+.45)&(nb<.40)]=0
 # Recover strongly supported zone ends only from an abstention.
 out[(rc1==0)&(b>.51)&(b>a+.22)&(nb>.59)&(nb>na+.08)]=6
 tri=np.isin(old,[20,21])|np.isin(rc1,[20,21,35])
 out[tri]=0
 out[tri&(w>.36)&(w>k+.12)&(nw>.48)&((w>a+.03)|(nw>na+.13))]=21
 out[tri&(k>.33)&(k>w+.11)&(nk>.47)&((k>a+.02)|(nk>na+.13))]=20
 out[tri&(r>.23)&(nr>.54)&(nr>np.maximum(nk,nw)+.07)]=35
 out[(ad>.45)&(nd>.64)&np.isin(old,[0,30,11])]=36
 if icon is not None:
  other,child,work,rock=icon.T
  # Recover a prior detection when both the symbol and the class agree.
  out[tri&(work>.45)&(work>other+.12)&(work>child+.17)&(w>.05)]=21
  out[tri&(child>.38)&(child>work+.14)&(child>other+.10)&(k>-.05)]=20
  out[tri&(other>.61)&(other>np.maximum(work,child)+.22)&(na>.42)]=0
  out[tri&(rock>.36)&(rock>np.maximum.reduce([work,child,other])+.04)&(r>.12)]=35
 if zone is not None:
  out[(rc1==0)&(zone>.65)&(nb>.45)&(b>.23)]=6
 if images is not None:
  import cv2
  # Protect earlier detections if the veto lacks contradictory evidence.
  for i in np.where((old==21)&(out==0)&(rc1==21))[0]:
   h,s,v=cv2.cvtColor(images[i,34:57,29:51],cv2.COLOR_BGR2HSV).transpose(2,0,1)
   if ((h>8)&(h<37)&(s>44)&(v>60)).mean()>.40:out[i]=21
  keep=(old==20)&(rc1==20)&(out==0)&(na<.76)&(a<.70)
  out[keep]=20
 return out
