from scan import *
import csv
out=Path('final35');(out/'images').mkdir(exist_ok=True)
keys={r['编码'] for r in csv.DictReader(open('pe-real.csv',encoding='utf-8-sig')) if r['真值']=='0'}
seen=used()
for d in ['real35','r2']:
 seen.update(r['sha'] for r in read(Path(d)/'test.json'))
seen.update(p.stem for p in Path('images').glob('*.jpg'))
for f in ['reserve-labels.json','dev-labels.json']:seen.update(r[1] for r in read(Path(f)))
seen.update(x['sha'] for x in read(M/'rc15-20261229/extra/source.json')['samples'])
for f in (M/'rc19_20261230/dataset/images').glob('*/*'):seen.update(re.findall('[a-f0-9]{64}',f.name))
for folder in Path('/data/avsynth/experiments').glob('tsr-*'):
 for file in folder.glob('*.json*'):
  if file.is_file() and file.stat().st_size<30000000:seen.update(re.findall('[a-f0-9]{64}',file.read_text(errors='ignore')))
prior={Path(x['path']).name for x in read(M/'v3-ro-20261226/sources.json')['selected'].values()}
prior.update(Path(json.loads(l)['path']).name for l in open(M/'tsr-recovery-rc8-20261227/gt02/ledger.jsonl'))
from targets6 import targets
assert not (out/'test.json').exists()
prev=list(map(json.loads,open('panel.jsonl')))+read(Path('de.json'))+sum([read(Path(d)/'test.json') for d in ['v5','r2','real35','v6','v7','v9','v10','v11','fr13','fr14','de13','de16']],[])
seen.update(r['sha'] for r in prev)
stamps=[float(Path(r['source']).stem) for r in prev if re.fullmatch(r'\d+\.\d+',Path(r.get('source','')).stem)]
groups={r.get('group') for r in prev}
targets=list(dict.fromkeys(v for v in names.values() if v!='Hard_recog'))
paths=collections.defaultdict(list)
for f in sorted(B.glob('*/annotation_txt/class_object_count.txt')):
 if '8M' in str(f):continue
 cc=f.read_text().splitlines()[0].strip('[] ')
 root=f.parent/cc/'img_txt_1'
 if len(cc)!=2:continue
 for sub in root.glob('*/*'):
  k=sub.name
  if k not in targets:continue
  for t in sub.rglob('*.txt'):
   m=re.match(r'\d+_\d+_(\d{9,11}\.\d+)',t.name)
   if not m or min(abs(float(m[1])-u) for u in stamps)<30:continue
   paths[k].append((cc,f.parents[1],m[1]))
print({k:len(v) for k,v in paths.items()},flush=True)
cats={};rows=[];count=collections.Counter();countries=collections.Counter()
for step in range(5):
 for k in targets:

  if count[k]>step:continue
  for cc,pack,stem in sorted(paths[k],key=lambda x:(countries[x[0],k],'simulation' in str(x[1]),h(('last35'+x[2]).encode()))):
   if min(abs(float(stem)-u) for u in stamps)<30:continue
   if pack not in cats:cats[pack]=files(pack,cc)
   p=cats[pack].get(stem)
   if not p or '8M' in p.parent.name or p.with_suffix('.jpg').name in prior:continue
   gt,ig=labels(p)
   if not any(b[1]==k for b in gt):continue
   raw=p.with_suffix('.jpg').read_bytes();sha=h(raw)
   if sha in seen:continue
   seen.add(sha);stamps.append(float(stem));(out/'images'/(sha+'.jpg')).write_bytes(raw)
   rows.append(dict(sha=sha,country=cc,gt=gt,ignore=ig,size=Image.open(BytesIO(raw)).size,source=p.name,group=p.parent.name,shared=p.parent.name in groups))
   for code in {b[1] for b in gt}:count[code]+=1;countries[cc,code]+=1
   print(len(rows),k,flush=True);break
print(len(rows),sum(r['shared'] for r in rows),count,countries,flush=True)
(out/'test.json').write_text(json.dumps(rows))
items=[dict(sha=r['sha'],country=r['country']) for r in rows]
for f,data in [('inputs',items),('parta',items[::2]),('partb',items[1::2]),('de-inputs',[])]: (out/(f+'.json')).write_text(json.dumps(data))
