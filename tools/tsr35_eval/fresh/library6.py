from targets6 import *
from semantic5 import dump,cv2,np,crop,Path,load,hashlib
from scan import used,M
import zipfile,io
from PIL import Image
from collections import Counter
def prepare():
 ban=used()
 for r in load(M/'rc15-20261229/extra/source.json')['samples']:ban.update([r['sha'],r['pixel']])
 for p in ['dev-labels.json','reserve-labels.json']:ban.update(r[1] for r in load(p))
 for p in ['real35','r2','v5','v6']:ban.update(r['sha'] for r in load(p+'/test.json'))
 ban.update(p.stem for p in Path('images').glob('*.jpg'))
 imgs=[];labels=[]
 for r in load('v5/test.json'):
  a=cv2.imread('v5/images/'+r['sha']+'.jpg')
  for b,k,_ in r['gt']:
   if k not in targets:continue
   l,t,u,v=map(round,b)
   for m in (0,-.06,.09):
    px,py=round((u-l)*m),round((v-t)*m)
    imgs.append(crop(a,[max(0,l-px),max(0,t-py),min(a.shape[1],u+px),min(a.shape[0],v+py)]))
    labels.append(['dev',r['country'],k])
 counts=Counter()
 path=Path('/opt/datasets/tsr_more')
 for split,cc in [('train','be'),('train','nl'),('val','de'),('val','be')]:
  f=next(path.glob('Panoramax*_'+cc+'_*/'+split+'.zip'))
  assert 'cc-by-sa-4.0' in (f.parent/'README.md').read_text()
  with zipfile.ZipFile(f) as z:
   for n in sorted(z.namelist(),key=lambda n:hashlib.sha256(('hold6'+n).encode()).digest()):
    if n.endswith('/') or n.count('/')!=2:continue
    k=n.split('/')[1]
    mapping={'zone:30':0,'zone:30:end':1,'zone:50:end':1,'zone:pedestrian':4,'bicycle:start':6,'bicycle:end':7,'zone:no_parking':-1,'zone:no_parking:end':-1,'zone:other:end':-1,'zone:other':-1,'motorway:end':-1,'motorway:start':-1}
    if k not in mapping:continue
    if split=='val' and cc=='be' and k not in ['zone:50:end','zone:other:end']:continue
    if split=='val' and cc=='de' and k=='zone:pedestrian':continue
    if counts[split,cc,k]>=(12 if mapping[k]>=0 else 4):continue
    raw=z.read(n);im=Image.open(io.BytesIO(raw)).convert('RGB')
    ids={hashlib.sha256(x).hexdigest() for x in (raw,im.tobytes())}
    if ban&ids:continue
    ban.update(ids);counts[split,cc,k]+=1
    imgs.append(cv2.resize(np.asarray(im)[:,:,::-1],(64,64)))
    labels.append([split,cc,targets[mapping[k]] if mapping[k]>=0 else 'Other'])
 print(counts,len(imgs),flush=True)
 Path('v6/library.local').write_text(json.dumps(labels))
 np.save('v6/library.npy',np.stack(imgs))
 dump('v6/library',imgs)
if __name__=='__main__':prepare()
