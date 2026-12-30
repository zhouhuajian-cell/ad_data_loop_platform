from pe_guard import *
from validate_panel import *
from fewshot import recommend
from proposals import batches
def check(k):
 oldmodel=dict(np.load('expert2.npz'));m=dict(np.load('expert3.npz'))
 results={k:defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))for k in ('prior','new')}
 changes=[]
 for r,t,sc,imgs,x in batches(k):
  idx=[r['boxes'].index(b) for b,q in r['M']]
  if not idx:
   for tab in results.values():update(t,[],{},tab[r['country']],Counter())
   continue
  scores={key:v[idx] for key,v in sc.items()}
  em=x[idx];im=imgs[idx];scores["features"]=em
  old=compute(dict(country=r['country'],boxes=[b for b,q in r['M']]),scores,im,em,oldmodel)
  tags=score_tags(em);extra=hints(em,oldmodel,scores);new=recommend(em,m)
  l0={};l1={}
  for j,(b,q) in enumerate(r['M']):
   first=predict(old[j],extra[j],tags[j],b,q,[],0)[0]
   prior=new[j] if new[j] and old[j][0]=='Other' else first
   l0[tuple(b)]=prior
   lab=prior
   if prior=='Other':
    vals=stats(scores,m,j,im[j])
    lab=classify(prior,vals)
    if lab!=prior:changes.append((r['country'],b))
   l1[tuple(b)]=lab
  for key,labels in [('prior',l0),('new',l1)]:update(t,r['M'],labels,results[key][r['country']],Counter())
 data={key:summarize(tab)['all']['all'] for key,tab in results.items()}
 print(k,len(changes),[a[PE]for a in data.values()],flush=True)
 Path(k+'-pecheck.json').write_text(json.dumps(data))
for k in sys.argv[1:]:check(k)
