from semantic5 import *
from scan import used,M
from targets6 import targets
from collections import Counter
import zipfile,io
from PIL import Image
def build():
 ban=used()
 for x in load(M/'rc15-20261229/extra/source.json')['samples']:ban.update([x['sha'],x['pixel']])
 for p in ['dev-labels.json','reserve-labels.json']:ban.update(r[1] for r in load(p))
 for d in ['real35','r2','v5','v6','v7','v9','v10']:ban.update(r['sha'] for r in load(d+'/test.json'))
 ban.update(p.stem for p in Path('images').glob('*.jpg'))
 prior=np.concatenate([np.load('v6/library.npy'),np.load('v7/hold.npy'),np.load('v8/hold.npy'),np.load('v10/de.npy')])
 def vec(b):
  v=cv2.resize(b,(16,16)).astype('f').ravel();v-=v.mean()
  return v/max(np.linalg.norm(v),1e-6)
 vecs=[vec(b) for b in prior]
 pics=[];metadata=[];counts=Counter()
 for cc,part,split in [('be','train','train'),('de','val','val'),('de','train','val')]:
  f=next(Path('/opt/datasets/tsr_more').glob('Panoramax*_'+cc+'_*/'+part+'.zip'))
  assert 'cc-by-sa-4.0' in (f.parent/'README.md').read_text()
  ix=Counter()
  with zipfile.ZipFile(f) as z:
   for n in sorted(z.namelist(),key=lambda n:hashlib.sha256(('hold6'+n).encode()).digest()):
    if n.endswith('/') or n.count('/')!=2:continue
    k=n.split('/')[1]
    keys={'zone:30':0,'zone:30:end':1,'bicycle:start':6,'motorway:start':-1,'motorway:end':-1,'zone:no_parking':-1,'no_bicycle':-1,'hazard:bicycle':-1,'pedestrian_bicycle:designated':-1}
    if k not in keys:continue
    if split=='train' and k not in ['bicycle:start','pedestrian_bicycle:designated','no_bicycle']:continue
    if split=='val' and part=='val' and k not in ['pedestrian_bicycle:designated','no_bicycle']:continue
    if split=='val' and part=='train' and keys[k]<0:continue
    if counts[split,k]>=25:continue
    raw=z.read(n);im=Image.open(io.BytesIO(raw)).convert('RGB')
    ids={hashlib.sha256(x).hexdigest() for x in (raw,im.tobytes())}
    if ban&ids:continue
    ban.update(ids);ix[k]+=1
    if cc=='de' and ix[k]<=(36 if keys[k]>=0 else 10):continue
    img=cv2.resize(np.asarray(im)[:,:,::-1],(64,64))
    v=vec(img)
    if (np.stack(vecs)@v).max()>.96:continue
    vecs.append(v);pics.append(img);metadata.append([split,k,targets[keys[k]] if keys[k]>=0 else 'Other']);counts[split,k]+=1
 print(counts,flush=True)
 Path('v11/de.local').write_text(json.dumps(metadata))
 np.save('v11/de.npy',np.stack(pics));dump('v11/de',pics)
if __name__=='__main__':build()
