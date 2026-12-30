from scan import *
import numpy as np,cv2
cv2.setNumThreads(1)
codes={'E_SIGN_CITY_LIMIT','E_SIGN_BICYCLE_STREET_START','E_SIGN_BICYCLE_STREET_END','E_SIGN_PEDESTRIAN_ZONE_END'}
ban={r['sha'] for r in map(json.loads,open('panel.jsonl'))}|{r['sha'] for r in read(Path('de.json'))}|{t[1] for t in read(Path('dev-labels.json'))}|used()
def sample(p):
 try:
  gt,_=labels(p)
  return (p,[(b,c) for b,c,_ in gt if min(b[2]-b[0],b[3]-b[1])>=5])
 except Exception:return (p,[])
def take(t):
 p,y=t
 raw=p.with_suffix('.jpg').read_bytes()
 if h(raw) in ban:return []
 im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
 out=[]
 for b,c in y:
  l,t,r,a=b;dx=(r-l)*.12;dy=(a-t)*.12
  if not (0<=l<r<=im.shape[1] and 0<=t<a<=im.shape[0]):continue
  crop=im[max(0,int(t-dy)):int(a+dy+.999),max(0,int(l-dx)):int(r+dx+.999)]
  w=r-l;hh=a-t
  wide=im[max(0,int(t-.62*hh)):int(a+.62*hh+.999),max(0,int(l-.5*w)):int(r+.5*w+.999)]
  out.append((cv2.resize(wide,(88,88)),c,h(raw),p.parent.name.split('_')[1],b))
 return out
out=[]
for name in ('20261228*4667','20261215*4415','20261228*1950'):
 paths=sorted(next(T.glob(name)).glob('*/*.xml'),key=lambda p:h(p.name.encode()))[:220]
 with cf.ThreadPoolExecutor(3) as pool:
  candidates=list(pool.map(sample,paths))
  focus=[x for x in candidates if any(c in codes for b,c in x[1])][:52]
  ctrl=[x for x in candidates if x[1] and not any(c in codes for b,c in x[1])][:20]
  for block in pool.map(take,focus+ctrl):out+=block
  print(name,len(out),flush=True)
assert [list(x[1:4]) for x in out]==read(Path('reserve-labels.json'))
np.save('reserve-wide.npy',np.stack([x[0] for x in out]))
Path('reserve-boxes.json').write_text(json.dumps([x[4] for x in out]))
print('done',len(out))
