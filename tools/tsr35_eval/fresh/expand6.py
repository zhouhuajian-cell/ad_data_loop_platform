from train6 import *
from semantic5 import dump,cv2,crop
import sys
def expand(d):
 d=Path(d);m=dict(np.load('v6/zone.npz'));old=read(d/'baseline6.local')
 items=[];imgs=[]
 for n in range(0,len(old),12):
  keys=read(d/'sem'/f'{n}.json')
  if not keys:continue
  x=np.load(d/'sem'/f'{n}.npz')['features'];seen=Counter()
  for (sha,j),s in zip(keys,score(x,m)):
   idx=seen[sha];seen[sha]+=1
   b,q,_,lab,_=old[sha][idx]
   if lab!='Other' or not s or s[0] not in targets[:2]+targets[4:6] or s[1]<.25 or s[3]<.52:continue
   l,t,r,u=b;w=r-l;h=u-t
   if min(w,h)<12:continue
   a=cv2.imread(str(d/'images'/(sha+'.jpg')))
   for ratio in ([1.8] if s[0] in targets[4:6] else [1.2,1.5]):
    side=round(w*ratio);x0=round((l+r-side)*.5);y1=u+round(h*.08)
    z=[x0,y1-side,x0+side,y1]
    if x0<0 or y1>len(a) or y1-side<0 or x0+side>a.shape[1]:continue
    items.append([sha,idx,z,targets.index(s[0])//2]);imgs.append(crop(a,z))
 if not items:return
 out='v6/'+d.name+'-expand'
 dump(out,imgs)
 Path(out+'.local').write_text(json.dumps(items))
if __name__=='__main__':
 for d in sys.argv[1:]:expand(d)
