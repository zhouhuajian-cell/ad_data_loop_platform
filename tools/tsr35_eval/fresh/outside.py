from core35 import *
import cv2,torch
import torch.nn.functional as F
from rc12_signnet import crop,normalize
from rc15_weak_data import context
from rc15_weak import tensors
torch.set_num_threads(2);cv2.setNumThreads(1)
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

import time

import zipfile,io
from PIL import Image
from pe_guard import classify,stats,PE
from fewshot import recommend
from validate_panel import compute,hints,score_tags,predict
from scan import used
ban=used()
for sample in load(ROOT/'extra/source.json')['samples']:ban.update([sample['sha'],sample['pixel']])
crops=[];wides=[];meta=[]
assets=next(Path('/opt/datasets/tsr_more').glob('Panoramax*nl*'))
assert 'cc-by-sa-4.0' in (assets/'README.md').read_text()
with zipfile.ZipFile(assets/'val.zip') as z:
 for n in sorted(z.namelist()):
  if n.endswith('/') or n.count('/')!=2:continue
  key=n.split('/')[1]
  if key not in ['zone:pedestrian:end','zone:pedestrian','bicycle:end','bicycle:start','zone:30:end','zone:no_parking:end']:continue
  raw=z.read(n)
  pic=Image.open(io.BytesIO(raw)).convert('RGB')
  if hashlib.sha256(raw).hexdigest() in ban or hashlib.sha256(pic.tobytes()).hexdigest() in ban:continue
  a=cv2.cvtColor(np.asarray(pic),cv2.COLOR_RGB2BGR)
  crops.append(cv2.resize(a,(64,64)));wides.append(cv2.resize(a,(88,88)));meta.append((key,list(pic.size)))
dump('external',crops,wides)
sc=dict(np.load('external.npz'))
for k in ('real','control','extended'):sc[k]=np.mean([sc[k+str(j)] for j in (1501,1502,1503)],axis=0)
b=[[0,0,w,h] for key,(w,h) in meta]
m=dict(np.load('expert3.npz'));old=dict(np.load('expert2.npz'))
x=sc['features']
pred=compute(dict(country='NL',boxes=b),sc,np.stack(crops),x,old)
hint=hints(x,old,sc)
reco=recommend(x,m)
tags=score_tags(x)
out=collections.Counter()
for i,(key,size) in enumerate(meta):
 v=predict(pred[i],hint[i],tags[i],b[i],1,[],.89)[0]
 if reco[i] and pred[i][0]=='Other':v=reco[i]
 new=classify(v,stats(sc,m,i,crops[i]))
 out[key,'count']+=1;out[key,'before']+=int(v==PE);out[key,'after']+=int(new==PE)
print(out)
