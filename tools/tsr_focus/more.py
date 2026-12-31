from taxonomy import *
from panel import sheet
proof=set(json.load(open('proof.local')))
keys,info,X,old=readrows();m=np.load('base35.npz');z=unit(X-m['mu']);sc=scores(z,m['w'])
rows=[]
for j in [22,23,24,25,26,13,14,34,32,4]:
 best={}
 for i,(folder,t,h,box) in enumerate(info):
  if keys[i] in proof or byname.get(folder)!=j or box[2]-box[0]<15:continue
  g=t//2
  rank=.2*box[4]+sc[i,j]+.2*sc[i,24]+.15*sc[i,22]
  if g not in best or rank>best[g][0]:best[g]=(rank,i)
 part=[keys[i] for v,i in sorted(best.values(),reverse=True)[:24]]
 rows.extend((part+['blank']*24)[:24])
sheet('more',rows,49)
