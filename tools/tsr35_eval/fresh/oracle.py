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

from validate_panel import valid,read_raw
crops=[];wides=[];keys=[]
for r in read_raw():
 im=cv2.imread('images/'+r['sha']+'.jpg')
 for b,k,_ in valid(r)['gt']:
  box=list(map(round,b))
  if min(box[2]-box[0],box[3]-box[1])<3:continue
  crops.append(crop(im,box));wides.append(context(im,box))
  keys.append([r['sha'],r['country'],box,k])
Path('oracle-keys.json').write_text(json.dumps(keys))
dump('oracle',crops,wides)
from weakcheck import compute,hints,score_tags
from policy import predict
data=dict(np.load('oracle.npz'))
for k in ['real','control','extended']:
 data[k]=np.mean([data[k+str(i)] for i in (1501,1502,1503)],axis=0)
model=dict(np.load('expert2.npz'))
result=[]
for cc in sorted({r[1] for r in keys}):
 idx=[i for i,r in enumerate(keys) if r[1]==cc]
 boxes=[keys[i][2] for i in idx]
 sc={k:v[idx] for k,v in data.items()}
 x=sc['features']
 old=compute({'country':cc,'boxes':boxes},sc,np.stack([crops[i] for i in idx]),x,model)
 extras=hints(x,model,sc);tags=score_tags(x)
 for j,i in enumerate(idx):
  new,why=predict(old[j],extras[j],tags[j],boxes[j],1,[],.89)
  result.append([keys[i][3],cc,old[j][0],new,why,min(boxes[j][2]-boxes[j][0],boxes[j][3]-boxes[j][1])])
Path('oracle-scores.json').write_text(json.dumps(result))
print('scored',len(result))
