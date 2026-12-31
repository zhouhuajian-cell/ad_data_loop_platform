from pathlib import Path
import sys,cv2,torch,json,hashlib,urllib.request
from focus import *
sys.path.insert(0,'/opt/ue5_synth/tools')
import tsr_sem_rc16 as rc
from collections import Counter
class Shadow:
 def __init__(self):
  self.net=rc.RC16SemanticEngine()
  path=Path('focus-v4.npz')
  assert hashlib.sha256(path.read_bytes()).hexdigest()==json.load(open('summary.json'))['sha256']
  self.head=dict(np.load(path))
 def run(self,image,boxes,qs):
  xs=[]
  def hook(mod,arg,out):
   z=out.last_hidden_state.float()
   from torch.nn.functional import normalize as unit
   xs.append(unit(torch.cat([unit(z[:,0],dim=1),unit(z[:,1:].mean(1),dim=1)],1),dim=1).cpu().numpy())
  h=self.net._dino_s.register_forward_hook(hook)
  try:
   with torch.inference_mode():o=self.net.classify(image,boxes,'SI',qualities=qs)
  finally:h.remove()
  old=np.array([a['code'] for a in o])
  assert len(xs)==1 and len(xs[0])==len(boxes)
  new,_=predict(xs[0],old,self.head)
  # Additional view for uncertain small targets, using the training crop convention.
  result=new.copy()
  import rc12_signnet
  tiles=[];ids=[]
  for i,(l,t,r,b) in enumerate(boxes):
   if new[i] not in ('Other','Warning_Child','Warning_ConstructionSign','Ban_NoEntry'):continue
   if min(r-l,b-t)<12:continue
   p=int(.12*max(r-l,b-t))
   part=image[max(0,t-p):b+p,max(0,l-p):r+p]
   h0,w0=part.shape[:2];a=int(.098*min(w0,h0))
   tiles.append(rc12_signnet.crop(part,[a,a,w0-a,h0-a]));ids.append(i)
   if new[i]=='Other':
    for shrink in (0,.04,.08):
     pad=int(min(r-l,b-t)*shrink)
     tiles.append(cv2.resize(image[t+pad:b-pad,l+pad:r-pad],(64,64)))
     ids.append(i)
  if ids:
   import torch.nn.functional as F
   with torch.inference_mode():
    a=torch.tensor(np.stack(tiles),device=self.net.device).float().flip(3)/255.
    x=F.interpolate(((a-self.net._dino_mean)/self.net._dino_std).permute(0,3,1,2),size=(224,224),mode='bicubic',align_corners=False)
    with torch.autocast('cuda',dtype=torch.float16):
     y=self.net._dino_s(pixel_values=x).last_hidden_state.float()
    features=F.normalize(torch.cat([F.normalize(y[:,0],dim=1),F.normalize(y[:,1:].mean(1),dim=1)],dim=1),dim=1).cpu().numpy()
   second,s=predict(features,new[ids],self.head)
   for i in set(ids):
    votes=(np.array(ids)==i)&(second==C[0])
    if old[i]=='Other' and new[i]=='Other' and votes.sum()>=2 and qs[i]>=.30:result[i]=C[0]
   for j,i in enumerate(ids):
    if new[i]=='Other' and old[i]=='Other' and second[j]==C[0] and qs[i]>=.3:result[i]=C[0]
    if new[i] in C[3:] and second[j]=='Other':result[i]='Other'
    if new[i]=='Ban_NoEntry' and second[j]=='Other':result[i]='Other'
  return list(zip(old,result))
def idle():
 with urllib.request.urlopen('http://127.0.0.1:8010/api/tasks/summary',timeout=5) as r:
  return not any(t['state'] in ('running','queued','packing') for t in json.load(r)['unified_tasks'])
if __name__=='__main__':
 assert idle()
 torch.cuda.set_per_process_memory_fraction(.25);torch.set_num_threads(2);cv2.setNumThreads(1)
 net=Shadow();root=Path('/mnt/to_label_new/05_tlts/overseas_tsr/20261231_overseas_tsr_pre-label_7898')
 result=[];pool={};moved=0
 for i,(key,label,_,_) in enumerate(json.load(open('SI.local'))):
  if i%10==0:assert idle()
  file,idx=key.rsplit('_',1)
  rec=json.load(open('crop/'+file+'.json'))
  f=(root/rec['file']).resolve()
  assert root in f.parents
  if not f.exists():
   if not pool:
    for path in root.rglob('*.jpg'):
     if not path.is_symlink() and root in path.resolve().parents:pool.setdefault(path.name,[]).append(path)
   moved+=1
  buf=None
  for path in ([f] if f.exists() else pool.get(f.name,[])):
   try:data=path.read_bytes()
   except FileNotFoundError:continue
   if hashlib.sha256(data).hexdigest()==rec['sha']:buf=data;break
  if buf is None:print('skipped',key);continue
  img=cv2.imdecode(np.frombuffer(buf,np.uint8),1)
  box=rec['boxes'][int(idx)]
  b=[round(x) for x in box[:4]]
  o,n=net.run(img,[b],[box[4]])[0]
  result.append([key,label,o,n,box[4]])
 print('checked',len(result),'moved',moved)
 Path('multi.local').write_text(json.dumps(result))
 for j,c in enumerate(C):
  print(c, sum(a[1]==j for a in result),[sum(a[1]==j and a[z]==c for a in result) for z in [2,3]],[sum(a[1]!=j and a[z]==c for a in result) for z in [2,3]])
 print('zone baseline candidate confidence >=.89',sum(a[1]==0 and a[4]>=.89 for a in result))
 for name,pre,b in [('ad','3a57',(270,219,293,242)),('rock','e4eb',(436,178,457,198)),('cona','6a3e',(57,51,96,91))]:
  im=cv2.imread(str(next(Path('.').glob('codex-clipboard-'+pre+'*'))))
  x,y,r,b=b
  boxes=[[x-p,y-p+dy,r+p,b+p+dy] for p in [-1,0,1,2] for dy in [-2,0,2]]
  out=net.run(im,boxes,[.96]*len(boxes))
  print(name,Counter(out))
