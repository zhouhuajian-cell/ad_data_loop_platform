from scan import *
import shutil
prior=used()
for p in ('panel.jsonl','de.json'):
 prior.update(r['sha'] for r in (list(map(json.loads,open(p))) if p.endswith('jsonl') else read(Path(p))))
prior.update(x[1] for x in read(Path('reserve-labels.json')))
prior.update(x[1] for x in read(Path('dev-labels.json')))
out=Path('real35');(out/'images').mkdir(exist_ok=True,parents=True)
targets=['1785549873.241','1788962806.655','1788962804.855']
def pick(cc,key):
 pack=B/key
 cat=files(pack,cc)
 keys=[k for k in targets if k in cat]
 seq=sorted(cat.keys(),key=lambda x:h(('control73'+x).encode()))
 keys+=seq[:12]
 print(cc,len(cat),keys[:3],flush=True)
 return [(cat[t],cc) for t in dict.fromkeys(keys)]
def copy(row):
 p,cc=row
 gt,ig=labels(p)
 if not gt:return
 raw=p.with_suffix('.jpg').read_bytes()
 sha=h(raw)
 size=Image.open(BytesIO(raw)).size
 f=out/'images'/(sha+'.jpg')
 f.write_bytes(raw);f.with_suffix('.xml').write_bytes(p.read_bytes())
 return dict(country=cc,sha=sha,group=p.parent.name,source=p.name,gt=gt,ignore=ig,size=size,old=sha in prior)
rows=[]
for cc,key in [('CZ','20261102_overseas_tsr_CZ_1070'),('SK','20261120_overseas_tsr_SK_2371'),('BR','20261106_overseas_tsr_BR_6008'),('TH','20261119_overseas_tsr_TH_336')]:
 with cf.ThreadPoolExecutor(3) as pool:
  rows.extend(r for r in pool.map(copy,pick(cc,key)) if r)
rows=list({r['sha']:r for r in rows}.values())
print('frozen',len(rows),collections.Counter(r['old'] for r in rows),[(r['country'],r['old'],[x[1] for x in r['gt']]) for r in rows if Path(r['source']).stem in targets],flush=True)
(out/'test.json').write_text(json.dumps(rows))
(out/'inputs.json').write_text(json.dumps([dict(sha=r['sha'],country=r['country'])for r in rows]))
(out/'de-inputs.json').write_text('[]')
