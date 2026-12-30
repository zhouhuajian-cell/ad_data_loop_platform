from pathlib import Path
import json,hashlib,collections
D=Path('private')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 panel=json.loads((D/'samples.json').read_bytes())
 cfg=json.loads(Path('protocol.json').read_bytes())
 assert panel['classes']==cfg['classes']
 rows=panel['rows'];decisions=json.loads((D/'decisions.json').read_bytes())
 assert len(decisions)==len(rows)
 groups=collections.defaultdict(list)
 for r,(h,decision,exclusion) in zip(rows,decisions):
  assert r['h']==h
  if exclusion:continue
  yes,_,ambiguous=decision.partition('?')
  assert set(yes+ambiguous)<=set('prmct-') and not set(yes)&set(ambiguous)
  labels=[-1 if c in ambiguous else int(c in yes) for c in 'prmct']
  groups[r['split']].append(dict(index=r['idx'],sha=h,y=labels,author=cfg['review'],display=sha(D/('%03d.jpg'%r['idx']))))
 for group,labels in groups.items():
  p=D/(group+'.json')
  content=json.dumps(labels,sort_keys=True)
  if p.exists():assert p.read_text()==content
  else:
   with p.open('x') as f:f.write(content)
  print(group,len(labels),[sum(e['y'][i]==1 for e in labels) for i in range(5)])
if __name__=='__main__':main()
