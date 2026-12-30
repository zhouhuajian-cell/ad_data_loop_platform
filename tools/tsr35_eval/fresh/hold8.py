from semantic5 import *
from scan import used,M
from targets6 import targets
from collections import Counter
import zipfile,io
from PIL import Image
def hold():
 ban=used()
 for x in load(M/'rc15-20261229/extra/source.json')['samples']:ban.update([x['sha'],x['pixel']])
 for p in ['dev-labels.json','reserve-labels.json']:ban.update(r[1] for r in load(p))
 for d in ['real35','r2','v5','v6','v7']:ban.update(r['sha'] for r in load(d+'/test.json'))
 ban.update(p.stem for p in Path('images').glob('*.jpg'))
 a=[];meta=[];counts=Counter()
 f=next(Path('/opt/datasets/tsr_more').glob('Panoramax*_de_*/val.zip'))
 with zipfile.ZipFile(f) as z:
  for n in sorted(z.namelist(),key=lambda n:hashlib.sha256(('hold6'+n).encode()).digest()):
   if n.endswith('/') or n.count('/')!=2:continue
   k=n.split('/')[1]
   keys={'zone:30':0,'zone:30:end':1,'bicycle:start':6,'motorway:start':-1,'motorway:end':-1,'zone:no_parking':-1}
   if k not in keys:continue
   raw=z.read(n);im=Image.open(io.BytesIO(raw)).convert('RGB')
   ids={hashlib.sha256(x).hexdigest() for x in (raw,im.tobytes())}
   if ban&ids:continue
   ban.update(ids);counts[k]+=1
   if counts[k]<=36 or counts[k]>60:continue
   img=cv2.resize(np.asarray(im)[:,:,::-1],(64,64))
   a.append(img);meta.append(targets[keys[k]] if keys[k]>=0 else 'Other')
 prior=np.concatenate([np.load('v6/library.npy'),np.load('v7/hold.npy')])
 seen={hashlib.sha256(b.tobytes()).digest() for b in prior}
 keep=[];vectors=[]
 for b in prior:
  v=cv2.resize(b,(16,16)).astype("f").reshape(-1);v-=v.mean();vectors.append(v/max(np.linalg.norm(v),1e-6))
 for i,b in enumerate(a):
  v=cv2.resize(b,(16,16)).astype("f").reshape(-1);v-=v.mean();v/=max(np.linalg.norm(v),1e-6)
  if hashlib.sha256(b.tobytes()).digest() in seen or (np.stack(vectors)@v).max()>.96:continue
  keep.append(i);vectors.append(v)
 print("removed",len(a)-len(keep),flush=True)
 a=[a[i] for i in keep];meta=[meta[i] for i in keep]
 assert not any(hashlib.sha256(b.tobytes()).digest() in seen for b in a)
 print(Counter(meta),flush=True)
 Path('v8/hold.local').write_text(json.dumps(meta))
 np.save('v8/hold.npy',np.stack(a))
 dump('v8/hold',a)
if __name__=='__main__':hold()
