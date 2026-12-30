from fewshot import *
import csv
items=load('reserve-labels.json')
keys=load('oracle-keys.json')
additional=load('dev-labels.json')
assert not {x[1] for x in items}&({x[0] for x in keys}|{x[1] for x in additional})
assert not {x[2] for x in items}&({x[1] for x in keys}|{x[2] for x in additional})
sc=dict(np.load('reserve-full.npz'))
for k in ('real','extended','control'):sc[k]=np.mean([sc[k+str(j)] for j in range(1501,1504)],axis=0)
base=np.load('expert2.npz')
x=sc['features'];images=np.load('reserve-crops.npy');boxes=load('reserve-boxes.json')
res=compute(dict(boxes=boxes,country=''),sc,images,x,base)
cuev=hints(x,base,sc);tags=score_tags(x)
suggest=recommend(x,np.load('expert3.npz'))
table=defaultdict(Counter);entries=[]
for item,b,z,s,h,tag in zip(items,boxes,res,suggest,cuev,tags):
 truth,sha,cc=item
 orig=z[0]
 intermediate=predict(z,h,tag,b,1,[],.89)[0]
 new=s if s and orig=='Other' else intermediate
 entries.append([cc,truth,orig,intermediate,new])
for label in WEAK+['all']:
 for cc,t,o,i,n in entries:
  r=table[label]
  if t==label or label=='all':
   r['gt']+=1;r['before']+=int(o==t);r['v2']+=int(i==t);r['v3']+=int(n==t)
  r['pred']+=int(n==label or label=='all')
  if n!=o and (n==label or label=='all'):r['newErrors']+=int(n!=t)
print(len({x[1] for x in items}),len(entries),Counter(x[0] for x in entries))
print(dict(table))
Path('reserved-score.json').write_text(json.dumps(dict(frames=len({x[1] for x in items}),counts=table,entries=entries)))
