from assess5 import *
from guard5 import child,CH
def outline(im,b):
 l,t,r,u=b;w=r-l;h=u-t
 if min(w,h)<16 or not .72<w/h<1.65:return
 x=max(0,l-round(.16*w));y=max(0,t-round(.16*h))
 a=im[y:u+round(.16*h),x:r+round(.16*w)]
 blue,g,red=a.astype('f').transpose(2,0,1)
 mask=((red>g*1.30+9)&(red>blue*1.25+9)).astype('uint8')
 n,_,stats,_=cv2.connectedComponentsWithStats(cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)))
 if n<=1:return
 xx,yy,ww,hh,area=stats[1+stats[1:,4].argmax()]
 if not (.75*w<=ww<=1.3*w and .75*h<=hh<=1.3*h and .07<area/(ww*hh)<.48):return
 m=mask[yy:yy+hh,xx:xx+ww]
 top=m[:max(1,hh//4)]
 if top[:,ww//4:3*ww//4].sum()<.70*top.sum() or top.sum()<2:return
 if m[-max(1,hh//5):].sum()<.13*mask.sum():return
 return list(map(int,[x+xx,y+yy,x+xx+ww,y+yy+hh]))
def run(d):
 folder=Path(d);rows=load(folder/'inputs.json')
 crops=[];wides=[];boxes=[];info=[]
 for r in rows:
  im=cv2.imread(str(folder/'images'/(r['sha']+'.jpg')))
  for i,z in enumerate(load(folder/'det'/(r['sha']+'.json'))):
   if z['q']<.75:continue
   b=z['box'];p=outline(im,b)
   if p is None:continue
   left,top,right,bottom=p
   for inset in (0,1,2):
    if inset and min(right-left,bottom-top)>48:continue
    p=[left+inset,top+inset,right-inset,bottom-inset]
    info.append((r.get('case',''),r['sha'],i,b,p))
    crops.append(crop(im,p));wides.append(context(im,p));boxes.append(p)
 if not info:return
 pred,sc=infer5(crops,wides,boxes,d+'/outline')
 after=[]
 for i,(case,sha,j,b,p) in enumerate(info):
  rescue=pred[i][0]==CH or (pred[i][0]=='Other' and child(sc,i,crops[i]))
  print(case,b,p,pred[i][0],rescue,flush=True)
  after.append([sha,j,b,p,bool(rescue)])
 (folder/'refine.local').write_text(json.dumps(after))
if __name__=='__main__':
 import sys
 run(sys.argv[1])
