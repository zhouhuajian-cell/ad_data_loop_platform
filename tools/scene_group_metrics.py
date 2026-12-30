import json,collections
from scene_group_link import support,keep_candidate
g={t["uid"]:t for t in map(json.loads,open("expanded.jsonl")) if t["valid"]==5}
rows=[t for t in map(json.loads,open("tiles.jsonl")) if t[0] in g]
d=dict(map(json.loads,open('projected.jsonl')))
extra=dict(map(json.loads,open('extended.jsonl')))
assert set(extra)=={r[0] for r in map(json.loads,open('tiles.jsonl')) if r[2] and not r[1]}
d.update(extra)
s={u:support(f) for u,f in d.items()}
assert len(rows)==2956 and all(u in s for u,b,a,*_ in rows if a)
for split in ('all','first_half','second_half'):
 sample=[r for r in rows if split=='all' or (r[0][0]<'8')==(split=='first_half')]
 truth={r[0] for r in sample if g[r[0]]['crowd']>=2}
 for name,fn in [('old',lambda u,b,a:b),('tiles',lambda u,b,a:a),('add4',lambda u,b,a:b or a and s[u]>=4),('strict',lambda u,b,a:a and s[u]>=4),('add5',lambda u,b,a:keep_candidate(b,a,d.get(u,[])))]:
  hit={u for u,b,a,*_ in sample if fn(u,b,a)}
  tp=len(hit&truth)
  print(split,name,tp,len(hit-truth),len(truth-hit),round(tp/len(hit),4),round(tp/len(truth),4))
