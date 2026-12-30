from weakcheck import *
from policy import predict
import math
def valid(r):
 w,h=r['size'];g=[];ig=[]
 for b,c,n in r['gt']:
  if not(0<=b[0]<b[2]<=w and 0<=b[1]<b[3]<=h):
   clipped=[max(b[0],0),max(b[1],0),min(w,b[2]),min(h,b[3])]
   if clipped[0]<clipped[2] and clipped[1]<clipped[3]:ig.append(clipped)
   continue
  g.append((b,c,n))
 for b in r['ignore']:
  if b[0]<b[2] and b[1]<b[3]:ig.append(b)
 return dict(gt=g,ignore=ig)
def read_raw():
 return list(map(json.loads,open('panel.jsonl')))+load('de.json')
def get_scores():
 model=dict(np.load('expert2.npz'))
 inputs=load('inputs.json')+load('de-inputs.json')
 outputs={}
 for num in range(0,len(inputs),12):
  keys=load('sem/'+str(num)+'.json')
  raw=dict(np.load('sem/'+str(num)+'.npz'))
  for arm in ['real','control','extended']:
   raw[arm]=np.mean([raw[arm+str(i)] for i in range(1501,1504)],axis=0)
  ids=defaultdict(list)
  for offset,(sha,j) in enumerate(keys):ids[sha].append((offset,j))
  for item in inputs[num:num+12]:
   sha=item['sha'];cc=item['country']
   hits=load('det/'+sha+'.json')
   outputs[sha]=[]
   if not ids[sha]:continue
   which=[i for i,j in ids[sha]]
   hits=[hits[j] for i,j in ids[sha]]
   boxes=[v['box'] for v in hits]
   sc={k:v[which] for k,v in raw.items()}
   x=sc['features']
   im=cv2.imread('images/'+sha+'.jpg')
   imgs=np.stack([crop(im,b) for b in boxes])
   orig=compute(dict(boxes=boxes,country=cc),sc,imgs,x,model)
   extra=hints(x,model,sc)
   tags=score_tags(x)
   for z,o,h,tag in zip(hits,orig,extra,tags):
    q=z['q'];cut=.85 if cc=='DE' else .89
    a=o[0] if q>=cut else None
    label,reason=predict(o,h,tag,z['box'],q,z['views'],cut)
    if label and a is None and any(iou(z['box'],p[0])>=.40 for p in outputs[sha] if p[3]):
     label=None;reason='skip'
    outputs[sha].append([z['box'],q,a,label,reason])
 return outputs
def ev(rows,results):
 scores={}
 audit=[]
 for variant in ['before','after']:
  tables=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
  for r in rows:
   sha=r['sha'];actual=valid(r);hits=results[sha];det=[];tags={}
   for box,q,a,b,reason in hits:
    lab=a if variant=='before' else b
    if lab is None:continue
    det.append((box,q));tags[tuple(box)]=lab
   update(actual,det,tags,tables[r['country']],Counter())
   rank0,_=rank(dict(front=[x[0] for x in actual['gt']],ignore=actual['ignore']),[dict(box=b,score=q)for b,q in det])
   assigned=match(rank0,.5)
   found={j:tags[tuple(b)] for j,(_,b,_) in zip(assigned,rank0) if j is not None}
   for j,(b,c,_) in enumerate(actual['gt']):
    audit.append([variant,sha,r['country'],b,c,found.get(j,'miss')])
  scores[variant]=summarize(tables)
  for d in scores[variant].values():
   d['small']={k:{f:v-d['combined'][k][f] for f,v in item.items()} for k,item in d['all'].items()}
 return scores,audit
if __name__=='__main__':
 rows=read_raw()
 assert len({x['sha'] for x in rows})==len(rows)
 results=get_scores()
 assert set(results)=={x['sha'] for x in rows}
 Path('inference.local').write_text(json.dumps(results))
 d,a=ev(rows,results)
 Path('blind.json').write_text(json.dumps(d))
 Path('errors.local').write_text(json.dumps(a))
 for k,v in d.items():
  print(k,len([c for c in CODES[:35] if v['all']['all'][c]['gt']]),[v['all'][n]['BUSINESS'] for n in ['all','small','combined']])
  print([(c,v['all']['all'][c]) for c in WEAK])
