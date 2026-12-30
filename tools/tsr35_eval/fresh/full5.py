from pe_guard import *
from guard5 import child,CH
from combine5 import refinement
from motif5 import matches
from validate_panel import *
from fewshot import recommend
from pathlib import Path
from collections import Counter
def run(folder):
 os.chdir(folder)
 outline=refinement(".") | matches(".")
 if folder=='childsim5':
  rows=[dict(r,gt=[[r['box'],CH,None]],ignore=[],size=list(cv2.imread('images/'+r['sha']+'.jpg').shape[1::-1])) for r in load('inputs.json')]
 else:rows=load("test.json")
 # Country thresholds used by the live front detector.
 thresholds=json.load(open('/opt/ue5_releases/tsr-fast-20261230/scene/tools/rc10_countries.json'))
 model=dict(np.load('../expert3.npz')); oldmodel=dict(np.load('../expert2.npz'))
 baseline={}; updated={};trace=[]
 byid={x['sha']:x for x in rows}
 for n in range(0,len(rows),12):
  keys=load('sem/'+str(n)+'.json')
  sc=dict(np.load('sem/'+str(n)+'.npz'))
  for k in ('real','extended','control'):sc[k]=np.mean([sc[k+str(i)] for i in range(1501,1504)],axis=0)
  labels=recommend(sc['features'],model)
  ids=defaultdict(list)
  for i,(sha,j) in enumerate(keys):ids[sha].append((i,j))
  for r in load('inputs.json')[n:n+12]:
   sha=r['sha'];cc=r['country'];hits=load('det/'+sha+'.json')
   baseline[sha]=[];updated[sha]=[]
   if not ids[sha]:continue
   js=[i for i,j in ids[sha]];hs=[hits[j] for i,j in ids[sha]]
   scores={k:v[js] for k,v in sc.items()}
   im=cv2.imread('images/'+sha+'.jpg')
   boxes=[z['box'] for z in hs];imgs=np.stack([crop(im,b) for b in boxes])
   x=scores['features'];initial=compute(dict(country=cc,boxes=boxes),scores,imgs,x,oldmodel)
   hints0=hints(x,oldmodel,scores);tags=score_tags(x)
   cut=thresholds['thresholds'].get(cc,thresholds['generic'])
   for i,(z,inf) in enumerate(zip(hs,initial)):
    b=z['box'];q=z['q']
    orig=inf[0] if q>=cut else None
    old,reason=predict(inf,hints0[i],tags[i],b,q,z['views'],cut)
    if old and not orig and any(iou(b,p[0])>=.40 for p in baseline[sha] if p[3]):old=None
    if labels[js[i]] and orig=='Other':old=labels[js[i]]

    vals=stats(sc,model,js[i],imgs[i])
    new=classify(old,vals)
    baseline[sha].append([b,q,orig,new,reason])
    if new=='Other' and (child(scores,i,imgs[i]) or (sha,ids[sha][i][1]) in outline):new=CH
    updated[sha].append([b,q,orig,new,reason])
    if new!=old or any(k==PE and iou(b,g)>.5 for g,k,_ in byid[sha]['gt']):
     trace.append([cc,round(q,3),orig,old,new,[round(d,3) for d in vals],b,inf[1]])
 if folder=='childsim5':
  import csv
  with open('child-end.csv','w',encoding='utf-8-sig',newline='') as f:
   w=csv.writer(f);w.writerow(['编号','国家','最大IoU','上版','本版'])
   for row in rows:
    key=row['sha']
    hits=[(iou(z[0],row['box']),i) for i,z in enumerate(updated[key]) if z[3]]
    overlap,i=max(hits+[(0,-1)])
    w.writerow([row['case'],row['country'],round(overlap,4),baseline[key][i][3] if overlap>=.5 else '未定位',updated[key][i][3] if overlap>=.5 else '未定位'])
  os.chdir('..')
  return
 res,a=ev(rows,updated);prior,_=ev(rows,baseline)
 Path('full-eval.json').write_text(json.dumps([res['before'],prior['after'],res['after']]))
 Path('full-trace.local').write_text(json.dumps(trace))
 print(folder,'changes',Counter((z[3],z[4]) for z in trace if z[3]!=z[4]))
 for s in [res['before'],prior['after'],res['after']]:print(s['all']['all'][PE],s['all']['all']['BUSINESS'])
 if folder=='real35':print(trace[:5])
 os.chdir('..')
if __name__=='__main__':
 import sys
 for folder in sys.argv[1:]:run(folder)
