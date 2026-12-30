from route13 import *
def conservative(country,label,q,logit,tile):
 alt=refine_label(country,label,q,logit,tile)
 # Only promote sufficiently resolved German signs with a clear lead over arrows and other alternatives.
 if country=='DE' and alt==labels[0] and label!=alt:
  if min(tile.shape[:2])<22 or logit[0]-max(logit[1:])<.18:return label
 if country=='FR' and alt==labels[1] and label!=alt:
  start,end,road,exit_,shared,other=logit
  if end<.44 or end-exit_<.24 or start<-.05:return label
 return alt
def bike17(tile,score,margin):
 if min(tile.shape[:2])<16 or not .75<=tile.shape[1]/tile.shape[0]<=1.32:return False
 start,end,road,exit_,shared,other=score
 if start<.30 or shared>.25 or start-shared<.16 or margin<.25:return False
 red,_,blue=evidence(tile,[0,0,tile.shape[1],len(tile)])
 if red>.12 or blue<.28:return False
 gray=cv2.cvtColor(cv2.resize(tile,(32,32)),cv2.COLOR_BGR2GRAY)
 if gray[5:27,5:27].std()<14:return False
 white=gray>np.percentile(gray[5:27,5:27],72)
 left,right=[white[14:24,u:u+9].mean() for u in (5,18)]
 return min(left,right)>=.29 and abs(left-right)<.20
def rerank(d,new):
 m=dict(np.load('v13/net.npz'))
 bike=np.load('v17/bike.npz')
 byid={r['sha']:r['country'] for r in read(d/'inputs.json')}
 for n in range(0,len(byid),12):
  keys=read(d/'sem'/f'{n}.json')
  if not keys:continue
  x=np.load(d/'sem'/f'{n}.npz')['features'];pos=Counter();last=None
  margins=norm(x-bike['mu'])@bike['beta']
  for (sha,j),scores,margin in zip(keys,logits(x,m),margins):
   ix=pos[sha];pos[sha]+=1
   r=new[sha][ix];country=byid[sha]
   if country not in ('DE','FR') or r[1]<.25:continue
   if last!=sha:im=cv2.imread(str(d/'images'/(sha+'.jpg')));last=sha
   l,t,u,v=r[0]
   alt=conservative(country,r[3],r[1],scores,im[t:v,l:u])
   if country=='DE' and r[3] in (None,'Other'):
    alt=labels[0] if r[1]>=.85 and bike17(im[t:v,l:u],scores,margin) else r[3]
   if alt==r[3]:continue
   if r[3] in (None,'Other') and alt in labels[:2] and any(j!=ix and z[3] not in (None,'Other') and overlap(z[0],r[0])>.55 for j,z in enumerate(new[sha])):continue
   r[3]=alt
