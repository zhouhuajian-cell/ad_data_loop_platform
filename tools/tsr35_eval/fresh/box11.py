from semantic5 import dump,crop
from pair7 import *
import sys
def boxes(folder):
 d=Path(folder);old=read(d/'baseline6.local');items=[];crops=[]
 for h,rs in old.items():
  im=cv2.imread(str(d/'images'/(h+'.jpg')))
  for j,(b,q,_,tag,_) in enumerate(rs):
   l,t,r,u=b;w=r-l;hei=u-t
   if q<.45 or not 12<=min(w,hei)<=54 or not .72<w/hei<1.4:continue
   red,dark,blue=evidence(im,b)
   if red<.28:continue
   for ratio in (1.4,1.7):
    side=round(w*ratio);left=round((l+r-side)*.5);bottom=u+round(.13*hei)
    z=[left,bottom-side,left+side,bottom]
    if min(z)<0 or z[2]>im.shape[1] or bottom>im.shape[0]:continue
    # The outer part must have a light, nearly neutral backing, including a header.
    a=cv2.resize(im[z[1]:z[3],z[0]:z[2]],(48,48)).astype('f')
    gray=a.mean(2);white=(gray>90)&(np.ptp(a,axis=2)<48)
    if white[:16,6:42].mean()<.42 or white.mean()<.28:continue
    items.append((h,j,z));crops.append(crop(im,z))
 out='v11/'+folder+'-box'
 Path(out+'.local').write_text(json.dumps(items))
 if items:dump(out,crops)
if __name__=='__main__':
 for d in sys.argv[1:]:boxes(d)
