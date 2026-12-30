from pe_guard import *
from validate_panel import *
from fewshot import recommend
from pathlib import Path
from collections import Counter
def run(folder):
 os.chdir(folder)
 rows=load("test.json")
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
    baseline[sha].append([b,q,orig,old,reason])
    vals=stats(sc,model,js[i],imgs[i])
    new=classify(old,vals)
    updated[sha].append([b,q,orig,new,reason])
    if new!=old or any(k==PE and iou(b,g)>.5 for g,k,_ in byid[sha]['gt']):
     trace.append([cc,round(q,3),orig,old,new,[round(d,3) for d in vals],b,inf[1]])
 res,a=ev(rows,updated);prior,_=ev(rows,baseline)
 Path('pe-eval.json').write_text(json.dumps([res['before'],prior['after'],res['after']]))
 Path('pe-trace.local').write_text(json.dumps(trace))
 print(folder,'changes',Counter((z[3],z[4]) for z in trace if z[3]!=z[4]))
 for s in [res['before'],prior['after'],res['after']]:print(s['all']['all'][PE],s['all']['all']['BUSINESS'])
 if folder=='real35':print(trace[:5])
 os.chdir('..')
for name in ['r2','real35']:run(name)
