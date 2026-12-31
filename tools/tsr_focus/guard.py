import cv2,numpy as np,zipfile,json,hashlib
from pathlib import Path
from collections import Counter
S=['zone:30:end','trunk:start','stop','hazard:school','hazard:road_works','hazard:rocks','zone:30','motorway:start','trunk:end','no_entry','hazard:pedestrian_crossing','motorway:end','hazard:other','hazard:slippery']
S+=['hazard:animals','hazard:wild_animals','hazard:traffic_signal','hazard:other','hazard:bicycle','hazard:zigzag','hazard:right_turn','hazard:left_turn','hazard:wind','hazard:traffic_jam','hazard:train','hazard:train2']
out={}; seen={v[3] for v in json.load(open('ext.json')).values()}
seen.update(v[3] for v in json.load(open('blind.json')).values())
for cc in ['be','de','nl']:
 for split in ['train']:
  fs=list(Path('/opt/datasets/tsr_more').glob('Panoramax*_'+cc+'_*/'+split+'.zip'))
  if not fs:continue
  c=Counter()
  with zipfile.ZipFile(fs[0]) as z:
   for n in sorted(z.namelist(),key=lambda x:hashlib.sha256(('focus1231'+x).encode()).digest()):
    if n.count('/')!=2 or n.endswith('/'):continue
    k=n.split('/')[1]
    if k not in S or c[k]>=(85 if k in S[:14] else 18):continue
    buf=z.read(n)
    h=hashlib.sha256(buf).hexdigest()
    if h in seen:continue
    im=cv2.imdecode(np.frombuffer(buf,np.uint8),1)
    if im is None or min(im.shape[:2])<18:continue
    key='guard_'+cc+'_'+split+'_'+str(S.index(k))+'_'+str(c[k])
    seen.add(h);c[k]+=1
    cv2.imwrite('crop/'+key+'.png',cv2.resize(im,(80,80),interpolation=cv2.INTER_AREA))
    out[key]=[S.index(k),cc,split,h,n]
  print(cc,split,dict(c))
Path('guard.json').write_text(json.dumps(out))
