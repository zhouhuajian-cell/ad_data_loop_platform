from train2 import *
from sample2 import fetch
from screen import main as detect
from PIL import Image,ImageDraw
import random
def evalrun():
 v=Path('versions')/read(Path('candidate.json'))['version']
 info=read(v/'model.json')
 assert info['weight']==hashfile(v/'model.npy')
 w=np.load(v/'model.npy')
 prev=previous()
 summary=[];tables={};tasks=[];short={};miss=[]
 selection=read(P/'picks.json')
 for name in ['test03','test05']:
  r,x=rows(name)
  tables[name]=r
  z,y,d=selection_data(name,r,x)
  base=z@prev[:,:-2].T+prev[:,-2]
  updated=z@w[:,:1152].T+w[:,1152]
  for j,c in enumerate(classes):
   keep=y[:,j]>=0
   for m,s in enumerate([base[:,j],updated[:,j],updated[:,j]+w[j,1153]*d[:,j]]):
    threshold=w[j,1154+m]
    zstats=metrics(y[keep,j],s[keep],threshold)
    summary.append(dict(part=name,category=c,variant=['v1','v2-index','v2-review'][m],**zstats))
    if m==2:
     for l,(n,i,_) in enumerate([a for a in selection if a[0]==name]):
      if keep[l] and int(s[l]>=threshold)!=y[l,j]:miss.append(dict(sha=r[i][4],cls=c,kind='FN' if y[l,j] else 'FP',arm=m,partition=name,train=False))
  # Separate live-style ranking: reject same and nearby images of the labelled test panel.
  pos=collections.defaultdict(list)
  for part,i,_ in selection:
   if part==name:pos[r[i][1]].append(r[i][2])
  ok=[i for i,a in enumerate(r) if all(abs(a[2]-p)>60 for p in pos[a[1]])]
  print(name,len(r),len(ok),flush=True)
  for variant,sc in [('v1',x@prev[:,:-2].T+prev[:,-2]),('v2-index',x@w[:,:1152].T+w[:,1152])]:
   for j in range(3):
    counts=collections.defaultdict(list);options=[]
    for k in np.argsort(-sc[ok,j]):
     i=ok[k];g=group(r[i][1])
     if len(counts[g])>=3 or any(r[i][1]==r[t][1] and abs(r[i][2]-r[t][2])<50 for t in counts[g]):continue
     counts[g].append(i);options.append([i,float(sc[i,j])])
     if (name,i,0) not in tasks:tasks.append((name,i,0))
     if len(options)>=24 and len(counts)>=5:break
    short[name,j,variant]=options
 dump(v/'outcomes.json',summary);dump(v/'discrepancies.local',miss)
 dump(P/'top_tasks.json',[list(t) for t in tasks]);print('shortlist',len(tasks))
 for name,i,_ in tasks:fetch(tables[name][i])
 detect('top_tasks.json')
 hits=[]
 for (name,j,variant),options in short.items():
  r=tables[name]
  for extra in (False,True):
   scored=[(s+(w[j,1153]*stats(r[i][4])[j] if extra else 0),i) for i,s in options]
   seen=set()
   for s,i in sorted(scored,reverse=True):
    g=group(r[i][1])
    if g in seen:continue
    seen.add(g)
    key=variant if not extra else ('v2-review' if variant=='v2-index' else 'v1-review')
    hits.append(dict(day=name,cls=j,variant=key,rank=len(seen),h=r[i][4],idx=i))
    if len(seen)>=5:break
    if len(seen)>5:raise ValueError
   assert len(seen)==5,(name,j,variant,len(seen))
 dump(v/'top.local',hits)
 ids=sorted({e['h'] for e in hits});random.Random(3701).shuffle(ids)
 dump(P/'blind.json',ids)
 print(len(ids),'blind')
 for off in range(0,len(ids),20):
  a=Image.new('RGB',(1440,5*150))
  for j,h in enumerate(ids[off:off+20]):
   im=Image.open(P/(h+'.jpg')).resize((360,203)).crop((0,30,360,180))
   dr=ImageDraw.Draw(im);dr.rectangle((0,0,30,15),fill='black');dr.text((2,0),str(off+j),fill='white')
   a.paste(im,((j%4)*360,(j//4)*150))
  a.save('preview/top%d.jpg'%off,quality=92)
selection_data=selection
if __name__=='__main__':evalrun()
