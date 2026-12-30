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
def rerank(d,new):
 m=dict(np.load('v13/net.npz'))
 byid={r['sha']:r['country'] for r in read(d/'inputs.json')}
 for n in range(0,len(byid),12):
  keys=read(d/'sem'/f'{n}.json')
  if not keys:continue
  x=np.load(d/'sem'/f'{n}.npz')['features'];pos=Counter();last=None
  for (sha,j),scores in zip(keys,logits(x,m)):
   ix=pos[sha];pos[sha]+=1
   r=new[sha][ix];country=byid[sha]
   if country not in ('DE','FR') or r[1]<.25:continue
   if last!=sha:im=cv2.imread(str(d/'images'/(sha+'.jpg')));last=sha
   l,t,u,v=r[0]
   alt=conservative(country,r[3],r[1],scores,im[t:v,l:u])
   if alt==r[3]:continue
   if r[3] in (None,'Other') and alt in labels[:2] and any(j!=ix and z[3] not in (None,'Other') and overlap(z[0],r[0])>.55 for j,z in enumerate(new[sha])):continue
   r[3]=alt
