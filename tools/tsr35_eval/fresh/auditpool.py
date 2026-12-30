from scan import *
from PIL import Image
import numpy as np
test=list(map(json.loads,open('panel.jsonl')))+read(Path('de.json'))
existing=used()
dev={x[1] for x in read(Path('dev-labels.json'))}
prev=read(M/'v3-ro-20261226/sources.json')['selected']
seen_grp={Path(x['path']).parent.name for x in prev.values()}
seen_file={Path(x['path']).name for x in prev.values()}
source=set()
for file in (M/'rc19_20261230/dataset/images').glob('*/*'):
 source.update(re.findall(r'[a-f0-9]{64}',file.name))
for folder in Path('/data/avsynth/experiments').glob('tsr-*'):
 for file in folder.glob('*.json*'):
  if file.is_file() and file.stat().st_size<30000000:source.update(re.findall('[a-f0-9]{64}',file.read_text(errors='ignore')))
extra=read(M/'rc15-20261229/extra/source.json')
source.update(x['sha'] for x in extra['samples'])
hashes={x['sha'] for x in test}
assert len(hashes)==len(test)
near=[];p_hashes=set()
for x in test:
 p=Path('images')/(x['sha']+'.jpg')
 assert h(p.read_bytes())==x['sha']
 with Image.open(p) as im:
  im.draft('L',(64,36))
  a=np.array(im.convert('L').resize((33,18)))
  near.append(np.packbits(a[:,1:]>a[:,:-1]))
n=np.stack(near);mind=[]
for i,r in enumerate(n):
 scores=np.unpackbits(n^r,axis=1).sum(1)
 scores[i]=1000
 mind.append(int(scores.min()))
same_groups={x['group'] for x in test}&seen_grp
new=dict(frames=len(test),registered=len(existing),additional=len(source),hash_collision=len(hashes&existing),extra_hits=len(hashes&source),dev_dup=len(hashes&dev),same_groups=len(same_groups),duplicate_basename=sum(Path(t['source']).with_suffix('.jpg').name in seen_file for t in test),within_min_bits=min(mind),within_lt10=sum(m<10 for m in mind))
Path('audit.json').write_text(json.dumps(new))
print(new)
