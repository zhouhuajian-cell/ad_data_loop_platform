from specialist import *
from proposals import batches
def old(key):
 model=dict(np.load('expert2.npz'))
 idx={r['sha']:r for r in load(ROOT/'pred'/key/'m/hits.json')} if key!='site' else {}
 stats=[defaultdict(lambda:defaultdict(lambda:defaultdict(Counter))) for _ in range(4)]
 extras=Counter()
 for row,t,sc,images,x in batches(key):
  if not row['boxes']:
   for i in range(4):update(t,[],{},stats[i][row['country']],Counter())
   continue
  scores=compute(row,sc,images,x,model)
  helps=cue(x,images,model,sc)
  tags=score_tags(x)
  lookup={tuple(b):(s,h,tag) for b,s,h,tag in zip(row['boxes'],scores,helps,tags)}
  prim={tuple(b):q for b,q in row['M']}
  other={}
  if idx:
   for d in idx[row['sha']]['hits']:
    b=tuple(d['box'])
    if b not in lookup or b in prim or any(iou(b,u)>.4 for u in prim):continue
    p=np.clip(d['detection'],.0001,.9999);f=np.clip(d['face_score'],.0001,.9999)
    other[b]=float(expit(np.log(p/(1-p))+.4*(len(d['scores'])-1)+.5*np.clip(np.log(f/(1-f)),-4,3.5)))
  for mode in range(4):
   det=list(prim.items());labels={b:decide_v2(*lookup[b],b,q,0,mode==1,mode>=2) if mode else lookup[b][0][0] for b,q in det}
   for b,q in sorted(other.items(),key=lambda x:-x[1]):
    c=decide_v2(*lookup[b],b,q,1,mode in (1,3),mode in (2,3)) if mode else None
    if c and not any(iou(b,j)>.4 for j,_ in det):labels[b]=c;det.append((b,q*.01));extras[mode]+=1
   update(t,[(list(b),p) for b,p in det],labels,stats[mode][row['country']],Counter())
 result=[summarize(x)['all'] for x in stats]
 print(key,extras,flush=True)
 for i,z in enumerate(result):
  a=z['all'];print(i,pr(a['BUSINESS']),[(a[k]['tp_gt'],a[k]['pred']) for k in WEAK],flush=True)
 Path(key+'-control.json').write_text(json.dumps(result))
for key in sys.argv[1:]:old(key)
