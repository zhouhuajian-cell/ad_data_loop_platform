from core35 import *
import cv2,torch
import torch.nn.functional as F
from rc12_signnet import crop,normalize
from rc15_weak_data import context
from rc15_weak import tensors
torch.set_num_threads(3);cv2.setNumThreads(1)
net=rc.RC16SemanticEngine(device='cpu')
net._dino_s.float()
print('loaded CPU',flush=True)
def embeddings(a):
 x=torch.from_numpy(a).float().flip(3)/255.
 x=F.interpolate(((x-net._dino_mean)/net._dino_std).permute(0,3,1,2),size=(224,224),mode='bicubic',align_corners=False)
 y=net._dino_s(pixel_values=x).last_hidden_state.float()
 return F.normalize(torch.cat([F.normalize(y[:,0],dim=1),F.normalize(y[:,1:].mean(1),dim=1)],1),dim=1)
def dump(s,crops,wides=None):
 out=collections.defaultdict(list)
 with torch.inference_mode():
  for i in range(0,len(crops),32):
   im=np.stack(crops[i:i+32])
   z=embeddings(im);out['features'].append(z.numpy())
   out['probe'].append(net._probe_head(F.normalize(z-net._probe_mean,dim=1)*16).softmax(1).numpy())
   if wides is not None:
    batch=normalize(torch.from_numpy(im.copy()))
    for k,model in net.models.items():out[k].append(model(batch)[:,:36].softmax(1).numpy())
    batch=tensors(np.stack(wides[i:i+32]))
    for j,m in enumerate(net.weak_models):out['weak'+str(j)].append(m(batch).softmax(1).numpy())
   if not i%320:print(s,i,len(crops),flush=True)
 out={k:np.concatenate(v) for k,v in out.items()}
 np.savez(s+'.npz',**out)
 print('done',s,len(crops),flush=True)
# All disjoint frames, including images with no detections
ids=splits()
assert len(ids)==90
crops=[];wides=[]
for r in index('unseen_atcz'):
 if r['sha'] not in ids:continue
 raw=(R/'images'/(r['sha']+'.jpg')).read_bytes()
 assert hashlib.sha256(raw).hexdigest()==r['sha']
 im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
 for b in r['boxes']:
  crops.append(crop(im,b));wides.append(context(im,b))
dump('unseen',crops,wides)
# Deterministic rare-class coverage, capped at 24 images/class. No tuning on this set.
from rc15_measure import SIGN,M
import gzip
truth=json.loads(gzip.decompress((SIGN/'joint14/val-geometry.gz').read_bytes()))['rows']
ban=set(x['sha'] for k in ['transfer','cal','hold','extended','auxiliary'] for x in index(k))
keep=set()
for code in CODES:
 if code=='Hard_recog':continue
 pool=sorted(k for k in truth if k not in ban and any(g[1]==code for g in truth[k]))
 keep.update(pool[:24])
Path('selected.json').write_text(json.dumps(sorted(keep)))
at=0; ix=[]
for r in index('site'):
 if r['sha'] in keep:ix.extend(range(at,at+len(r['boxes'])))
 at+=len(r['boxes'])
dump('stratified',np.load(ROOT/'cache/site/crop.npy',mmap_mode='r')[ix])
