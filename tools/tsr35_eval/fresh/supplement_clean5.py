from scan import *
import csv
out=Path('v5')
if (out/'test.json').exists():raise FileExistsError('Use an isolated run directory to preserve the frozen panel')
(out/'images').mkdir(exist_ok=True)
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
print('previous',len(seen),len(prior),flush=True)
rows=[];counts=collections.Counter();overlap=collections.Counter()
for pack in sorted((B.parent/'漏标返修'/'已验收').glob('*/*')):
 cc=pack.name[-7:-5].strip('_-')
 for p in pack.glob('*/*/*.xml'):
  if p.with_suffix('.jpg').name in prior:continue
  if not p.with_suffix('.jpg').exists():continue
  gt,ig=labels(p)
  if not any(g[1] in keys for g in gt):continue
  raw=p.with_suffix('.jpg').read_bytes();sha=h(raw)
  if sha in seen:continue
  seen.add(sha);(out/'images'/(sha+'.jpg')).write_bytes(raw)
  rows.append(dict(sha=sha,country=p.parent.parent.name,gt=gt,ignore=ig,size=Image.open(BytesIO(raw)).size,source=p.name,group=p.parent.name,origin='repair'))
  counts.update(set(g[1] for g in gt))
print('repair',len(rows),counts,flush=True)
for f in sorted(B.glob('*/annotation_txt/class_object_count.txt'),reverse=True):
 if 'pre-label' not in str(f):continue
 pack=f.parents[1];cc=f.read_text().splitlines()[0].strip('[] ')
 catalog=None
 for line in f.read_text().splitlines():
  if not line.strip():continue
  k=names.get(line.split()[0])
  if k not in keys or counts[k]>=6:continue
  sub=f.parent/cc/'img_txt_1'
  for t in sorted(sub.glob('*/'+k+'/**/*.txt')):
   m=re.match(r'(\d+)_\d+_(\d{9,11}\.\d+)',t.name)
   if not m:continue
   if m[2]+'.jpg' in prior:overlap[k]+=1;continue
   if catalog is None:catalog=files(pack,cc)
   p=catalog.get(m[2])
   if not p or not p.with_suffix('.jpg').exists():continue
   gt,ig=labels(p)
   if not any(g[1]==k for g in gt):continue
   raw=p.with_suffix('.jpg').read_bytes();sha=h(raw)
   if sha in seen:continue
   seen.add(sha);(out/'images'/(sha+'.jpg')).write_bytes(raw)
   rows.append(dict(sha=sha,country=cc,gt=gt,ignore=ig,size=Image.open(BytesIO(raw)).size,source=p.name,group=p.parent.name,origin='prelabel'))
   counts.update(set(g[1] for g in gt))
   if counts[k]>=6:break
 print(cc,len(rows),sum(overlap.values()),flush=True)
print(counts,overlap)
(out/'test.json').write_text(json.dumps(rows))
(out/'inputs.json').write_text(json.dumps([dict(sha=r['sha'],country=r['country']) for r in rows]))
(out/'de-inputs.json').write_text('[]')
