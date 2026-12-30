import sys,json,hashlib,os,time
from pathlib import Path
sys.path[:0]=[str(Path("final35/ready").resolve()),"/opt/ue5_synth/tools"]
import tsr_sem_rc16 as eng
import run_fine35_rc16 as runner
import numpy as np,cv2,torch
from collections import Counter
from tsr_lite_v3 import bike_models
from contextlib import nullcontext
torch.set_num_threads(2);cv2.setNumThreads(1)
assert not torch.cuda.is_available()
bike_models()
net=eng.RC16SemanticEngine(device="cpu")
net._dino_s.float()
original=torch.autocast
torch.autocast=lambda device_type,**kwargs:nullcontext() if device_type=="cpu" else original(device_type,**kwargs)
codes=net.codes[:35]
assert codes==list(runner.load_35_classes())
D=Path('final35/v3')
read=lambda p:json.loads(p.read_bytes())
prior=[]
real=eng.refine_lite
def record(old,*args):
 prior.append(old)
 return real(old,*args)
eng.refine_lite=record
def classify(im,bs,cc,qs):
 prior.clear()
 out=net.classify(im,bs,country=cc,qualities=qs)
 assert len(out)==len(prior)==len(bs)
 return list(zip(prior,[x['code'] for x in out]))
for name in sys.argv[1:]:
 d=Path(name)
 while not (d/'test.json').exists():time.sleep(2)
 rows=read(d/'test.json')
 assert len({r['sha'] for r in rows})==len(rows)
 print(name,len(rows),len({g[1] for r in rows for g in r['gt']}),sum(bool(r.get('shared')) for r in rows))
 vals=[]
 for j,r in enumerate(rows):
  raw=(d/'images'/(r['sha']+'.jpg')).read_bytes()
  assert hashlib.sha256(raw).hexdigest()==r['sha']
  im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
  boxes=[list(map(round,g[0])) for g in r['gt']]
  boxes=[np.clip(b,[0,0,0,0],[im.shape[1],im.shape[0]]*2).tolist() for b in boxes]
  if any(b[0]>=b[2] or b[1]>=b[3] for b in boxes):raise ValueError((j,boxes))
  pp=classify(im,boxes,r['country'],[1.]*len(boxes))
  vals.extend((g[1],a,b,r.get('shared'),j) for g,(a,b) in zip(r['gt'],pp))
  if j%20==0:print(j,len(vals))
 print(name,Counter((y,a,b) for y,a,b,_,_ in vals if a!=b))
 (D/(name+'.check')).write_text(json.dumps(vals))
 for idx in [1,2]:
  for tag,items in [('all',vals),('new',[v for v in vals if not v[3]])]:
   m=np.zeros((36,36),int)
   for v in items:m[codes.index(v[0]),codes.index(v[idx])]+=1
   print(name,idx,tag,len(items),sum(m.sum(1)>0),np.trace(m),np.trace(m[1:,1:]),m[:,1:].sum(),m[1:,:].sum())
   np.savetxt(D/f'{name}{idx}{tag}.matrix',m,fmt='%d',delimiter=',')
