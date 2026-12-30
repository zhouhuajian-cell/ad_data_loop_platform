from weakcheck import *
from policy import predict
from proposals import batches
def old(key):
 model=dict(np.load('expert2.npz'))
 idx={r['sha']:r for r in load(ROOT/'pred'/key/'m/hits.json')} if key!='site' else {}
 stats=[defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))) for _ in range(2)]
 extras=Counter()
 for row,t,sc,images,x in batches(key):
  if not row['boxes']:
   for i in range(2):update(t,[],{},stats[i][row['country']],Counter())
   continue
  scores=compute(row,sc,images,x,model)
  helps=hints(x,model,sc)
  tags=score_tags(x)
  lookup={tuple(b):(s,h,tag) for b,s,h,tag in zip(row['boxes'],scores,helps,tags)}
  prim={tuple(b):q for b,q in row['M']}
  other={}
  if idx:
   for d in idx[row['sha']]['hits']:
    b=tuple(d['box'])
    if b not in lookup or b in prim or any(iou(b,u)>.4 for u in prim):continue
    p=np.clip(d['detection'],.0001,.9999);f=np.clip(d['face_score'],.0001,.9999)
    other[b]=(d["scores"],float(expit(np.log(p/(1-p))+.4*(len(d['scores'])-1)+.5*np.clip(np.log(f/(1-f)),-4,3.5))))
  for mode in range(2):
   det=list(prim.items());labels={b:predict(*lookup[b],b,q,[],0)[0] if mode else lookup[b][0][0] for b,q in det}
   for b,(views,q) in sorted(other.items(),key=lambda x:-x[1][1]):
    c=predict(*lookup[b],b,q,views,1)[0] if mode else None
    if c and not any(iou(b,j)>.4 for j,_ in det):labels[b]=c;det.append((b,q*.01));extras[mode]+=1
   update(t,[(list(b),p) for b,p in det],labels,stats[mode][row['country']],Counter())
 result=[summarize(x)['all'] for x in stats]
 print(key,extras,flush=True)
 for i,z in enumerate(result):
  a=z['all'];print(i,pr(a['BUSINESS']),[(a[k]['tp_gt'],a[k]['pred']) for k in WEAK],flush=True)
 Path(key+'-paired.json').write_text(json.dumps(result))
for key in sys.argv[1:]:old(key)
