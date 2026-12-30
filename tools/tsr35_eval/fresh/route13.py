from learn13 import labels,logits
from gate12 import *
def refine_label(country,label,q,logit,tile):
 if country not in ('DE','FR') or tile.size==0 or q<.25:return label
 if label not in (None,'Other',*labels[:4]):return label
 start,end,road,exit_,shared,other=logit
 red,dark,blue=evidence(tile,[0,0,tile.shape[1],tile.shape[0]])
 if country=='DE':
  if label not in (None,'Other',labels[0]):return label
  if shared>.34 and shared>start-.03:return 'Other' if label else None
  if blue<.09 or red>.15:return label
  if start>.38 and start-max(end,road,exit_,shared,other)>.095:
   if divider(tile)>.64 and shared>.18 and start<.7:return label
   return labels[0]
 if country=='FR' and blue>.18:
  if label in (None,'Other',labels[3]) and red>.23 and end>.34 and end-max(start,road,exit_,shared,other)>.10:return labels[1]
  if label in (None,'Other') and red<.10 and start>.50 and start-max(end,road,exit_,shared,other)>.15:return labels[0]
 return label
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
   alt=refine_label(country,r[3],r[1],scores,im[t:v,l:u])
   if alt==r[3]:continue
   if r[3] in (None,'Other') and alt in labels[:2] and any(j!=ix and z[3] not in (None,'Other') and overlap(z[0],r[0])>.55 for j,z in enumerate(new[sha])):continue
   r[3]=alt
