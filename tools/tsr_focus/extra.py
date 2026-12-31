import cv2,numpy as np,zipfile,json,hashlib
from pathlib import Path
from collections import Counter
S=['zone:30:end','trunk:start','stop','hazard:school','hazard:road_works','hazard:rocks','zone:30','motorway:start','trunk:end','no_entry','hazard:pedestrian','motorway:end','speed_limit:30','hazard:slippery']
out={}; seen=set()
for cc in ['be','de','nl']:
 for split in ['val','train']:
  fs=list(Path('/opt/datasets/tsr_more').glob('Panoramax*_'+cc+'_*/'+split+'.zip'))
  if not fs:continue
  c=Counter()
  with zipfile.ZipFile(fs[0]) as z:
   for n in sorted(z.namelist(),key=lambda x:hashlib.sha256(('focus1231'+x).encode()).digest()):
    if n.count('/')!=2 or n.endswith('/'):continue
    k=n.split('/')[1]
    if k not in S or c[k]>=(45 if split=='val' else 60):continue
    buf=z.read(n)
    h=hashlib.sha256(buf).hexdigest()
    if h in seen:continue
    im=cv2.imdecode(np.frombuffer(buf,np.uint8),1)
    if im is None or min(im.shape[:2])<18:continue
    key='ex_'+cc+'_'+split+'_'+str(S.index(k))+'_'+str(c[k])
    seen.add(h);c[k]+=1
    cv2.imwrite('crop/'+key+'.png',cv2.resize(im,(80,80),interpolation=cv2.INTER_AREA))
    out[key]=[S.index(k),cc,split,h,n]
  print(cc,split,dict(c))
for name,pre,b in [('ad','3a57',(270,219,293,242)),('rock','e4eb',(436,178,457,198)),('cona','6a3e',(57,51,96,91))]:
 im=cv2.imread(str(next(Path('.').glob('codex-clipboard-'+pre+'*'))))
 x,y,r,b=b
 print(name,im.shape)
 cv2.imwrite('crop/user_'+name+'.png',im[y-3:b+3,x-3:r+3])
Path('ext.json').write_text(json.dumps(out))
