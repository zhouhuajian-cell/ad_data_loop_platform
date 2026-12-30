from scan import *
from collections import Counter
out=Path('extra35')
(out/'images').mkdir(parents=True)
seen=used()
for f in Path('.').glob('*/test.json'):
 seen.update(r['sha'] for r in read(f))
for f in ('dev-labels.json','reserve-labels.json'):seen.update(r[1] for r in read(Path(f)))
seen.update(x['sha'] for x in read(M/'rc15-20261229/extra/source.json')['samples'])
seen.update(p.stem for p in Path('images').glob('*.jpg'))
seen.update(r['sha'] for r in read(Path('de.json')))
for folder in Path('/data/avsynth/experiments').glob('tsr-*'):
 for file in folder.glob('*.json*'):
  if file.is_file() and file.stat().st_size<30000000:seen.update(re.findall('[a-f0-9]{64}',file.read_text(errors='ignore')))
rows=[];stats=Counter()
for sub in sorted((B.parent/'仿真无用').glob('*REGULATED_ZONE*')):
 tag='E_SIGN_REGULATED_ZONE_'+('START' if 'START' in sub.name else 'END')
 for p in sorted(sub.glob('*.xml'),key=lambda p:h(('fresh35final'+p.name).encode())):
  gt,ig=labels(p)
  if not any(x[1]==tag for x in gt):continue
  raw=p.with_suffix('.jpg').read_bytes();sha=h(raw)
  if sha in seen:stats['duplicate']+=1;continue
  seen.add(sha);stats[tag]+=1
  (out/'images'/(sha+'.jpg')).write_bytes(raw)
  rows.append(dict(sha=sha,country='DE',group=sub.name,shared=True,gt=gt,ignore=ig,source=p.name))
  if stats[tag]>=5:break
 print(sub.name,stats)
(out/'test.json').write_text(json.dumps(rows))