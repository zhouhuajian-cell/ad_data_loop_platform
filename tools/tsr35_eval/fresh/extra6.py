from train6 import *
from core35 import iou
def development():
 d=Path('r2');rows=read(d/'test.json');out=[];labels=[]
 for n in range(0,len(rows),12):
  keys=read(d/'sem'/f'{n}.json');x=np.load(d/'sem'/f'{n}.npz')['features']
  for (sha,j),vec in zip(keys,x):
   row=next(u for u in rows if u['sha']==sha);z=read(d/'det'/(sha+'.json'))[j]
   best,k=max([(iou(z['box'],b),k) for b,k,_ in row['gt']]+[(0,'')])
   if best>=.65 and k in targets:
    out.append(vec);labels.append(k)
 np.savez('v6/aux.npz',x=np.stack(out),labels=labels)
 print(Counter(labels))
if __name__=='__main__':development()
