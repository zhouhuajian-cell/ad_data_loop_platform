from gate12 import *
import csv,sys
def test(group):
 if group in ('val','train','dev'):
  root='v11' if group=='dev' else 'v12'
  split='val' if group=='dev' else group
  ids=[i for i,r in enumerate(read(root+'/de.local')) if r[0]==split]
  truth=[read(root+'/de.local')[i][-1] for i in ids]
  x=np.load(root+'/de.npz')['features'][ids];pics=np.load(root+'/de.npy')[ids]
 else:
  truth=read(group+'/hold.local')
  x=np.load(group+'/hold.npz')['features'];pics=np.load(group+'/hold.npy')
 old=dict(np.load('v6/zone.npz'));new=dict(np.load('v10/model.npz'))
 bk=np.load('v11/bike.npz');f=norm(x-bk['mean'])@bk['beta'];data=[]
 for k,img,p,s,p2,s2 in zip(truth,pics,classify(x,old),score(x,old),classify(x,new),score(x,new)):
  v=evidence(img,[0,0,64,64]);before=paired('Other',1.,s,p,v)
  after=recovery(before,1.,p2,v,s2)
  after=german_bike(before,after,img,f[len(data)],p2,1.)
  data.append((k,before,after))
 print(group,Counter(data),flush=True)
 with open('v12/'+group+'-de.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['类别','数量','此前正确','本版正确','本版反判','本版未判','本版其他错误'])
  for k in sorted(set(truth)):
   q=[r for r in data if r[0]==k];opposite=targets[targets.index(k)^1] if k in targets else None
   a,b=[sum(r[j]==k for r in q) for j in (1,2)]
   rev=sum(r[2]==opposite for r in q);skip=sum(r[2]=='Other' for r in q) if k in targets else 0
   w.writerow([k,len(q),a,b,rev,skip,len(q)-b-rev-skip])
if __name__=='__main__':
 for p in sys.argv[1:]:test(p)
