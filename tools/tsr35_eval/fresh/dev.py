from scan import *
import numpy as np
import cv2
cv2.setNumThreads(1)
codes={'E_SIGN_CITY_LIMIT','E_SIGN_BICYCLE_STREET_START','E_SIGN_BICYCLE_STREET_END','E_SIGN_PEDESTRIAN_ZONE_END','E_SIGN_PEDESTRIAN_ZONE_START','E_SIGN_CITY_LIMIT_CANCEL'}
ban={r['sha'] for r in map(json.loads,open('panel.jsonl'))}|{r['sha'] for r in read(Path('de.json'))}
def sample(p):
 try:
  gt,ig=labels(p)
  targets=[(b,c) for b,c,_ in gt if c in codes and min(b[2]-b[0],b[3]-b[1])>=14]
  if not targets:return []
  raw=p.with_suffix('.jpg').read_bytes()
  if h(raw) in ban:return []
  image=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
  results=[]
  for b,c in targets:
   l,t,r,a=b;dx=(r-l)*.12;dy=(a-t)*.12
   crop=image[max(0,int(t-dy)):int(a+dy+.999),max(0,int(l-dx)):int(r+dx+.999)]
   results.append((cv2.resize(crop,(64,64)),c,h(raw),p.parent.name.split('_')[1]))
  return results
 except Exception as e:
  print(type(e).__name__,flush=True);return []
paths=[]
for name in ('20261210*4075','20261224*3589','20261224*4393'):
 base=next(T.glob(name))
 files=sorted(base.glob('*/*.xml'),key=lambda p:h(p.name.encode()))
 paths+=files[:230]
out=[]
with cf.ThreadPoolExecutor(3) as pool:
 for i,r in enumerate(pool.map(sample,paths)):
  out.extend(r)
  if i%100==0:print(i,len(out),flush=True)
print(collections.Counter(a[1] for a in out),flush=True)
np.save('dev-crops.npy',np.stack([x[0] for x in out]))
Path('dev-labels.json').write_text(json.dumps([x[1:] for x in out]))
for offset in range(0,len(out),160):
 im=Image.new('RGB',(800,10*60))
 for j,(img,*_) in enumerate(out[offset:offset+160]):
  im.paste(Image.fromarray(img[:,:,::-1]).resize((50,56)),(50*(j%16),60*(j//16)))
 im.save('dev%d.jpg'%offset)
