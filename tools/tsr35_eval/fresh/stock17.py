from scan import *
import csv
out=Path('de17');(out/'images').mkdir(exist_ok=True)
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
stock=T.parent/'待送标'/'海外-德国_结束了'/'other'/'分类'/'已挑仿真'
pool=[];rows=[];rejected=collections.Counter()
for p in sorted((stock/'降速(非机动车)').glob('*.jpg'),key=lambda p:h(('stock17'+p.name).encode())):
 if p.name in prior:rejected['basename']+=1;continue
 if not re.fullmatch(r'\d+\.\d+',p.stem):continue
 if min(abs(float(p.stem)-u) for u in stamps)<20:continue
 raw=p.read_bytes();sha=h(raw)
 if sha in seen:rejected['hash']+=1;continue
 im=Image.open(BytesIO(raw))
 if im.width<1000:print('small',im.size);break
 seen.add(sha);stamps.append(float(p.stem))
 (out/'images'/(sha+'.jpg')).write_bytes(raw)
 rows.append(dict(sha=sha,country='DE',source=p.name,size=im.size))
 if len(rows)>=24:break
print(len(rows),rejected,rows[0]['size'] if rows else None)
(out/'stock.local').write_text(json.dumps(rows))
(out/'inputs.json').write_text(json.dumps([dict(sha=r['sha'],country='DE') for r in rows]))
(out/'de-inputs.json').write_text('[]')
