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

import csv
from validate_panel import *
from pe_guard import classify,stats
from fewshot import recommend
from rc12_signnet import normalize
from tsr_open_set import score_tags
tests=[];crops=[];wides=[]
for d in [Path('.')]:
 z={x['i']:x for x in load(d/'render.local')}
 for rec in list(csv.reader(open(d/'light2.csv',encoding='utf-8-sig')))[1:]:
  if int(rec[0]) not in [z[0] for z in load('alternate.json')]:continue
  item=z[int(rec[0])]
  k=item['cls']
  target='Warning_Child' if k=='warning_children' else ('Ban_NoEntry' if k=='prohibition_no_entry' else 'max_speed')
  im=cv2.imread(str(d/'trial'/str(item['i'])/'alternate'/(item['src']+'.jpg')))
  b=list(map(round,item['gt']))
  tests.append((str(d),item['i'],target,b));crops.append(crop(im,b));wides.append(context(im,b))
dump('alt-sem',crops,wides)
sc=dict(np.load('alt-sem.npz'))
for k in ['real','control','extended']:sc[k]=np.mean([sc[k+str(j)]for j in (1501,1502,1503)],axis=0)
x=sc['features']
pred=compute(dict(country='',boxes=[r[-1] for r in tests]),sc,np.stack(crops),x,dict(np.load('expert2.npz')))
out=[[folder,i,k,p[0]] for (folder,i,k,b),p in zip(tests,pred)]
Path('alt-sem.local').write_text(json.dumps(out))
print(Counter((r[0],r[2],r[3]) for r in out))
