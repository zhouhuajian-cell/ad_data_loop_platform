import json,sys,cv2,torch,numpy as np,time,urllib.request
from pathlib import Path
sys.path.insert(0,'/opt/ue5_synth/tools')
import tsr_sem_rc16 as rc
def idle():
 with urllib.request.urlopen('http://localhost:8010/api/tasks/summary',timeout=6) as r:
  return not any(a['state'] in ('running','queued','packing') for a in json.load(r)['unified_tasks'])
assert idle()
torch.cuda.set_per_process_memory_fraction(.26)
torch.set_num_threads(2)
cv2.setNumThreads(1)
engine=rc.RC16SemanticEngine()
emb=[];orig=rc.regional
def collect(*args):
 emb.append(args[-2].copy())
 return orig(*args)
rc.regional=collect
Path('scores').mkdir(exist_ok=True)
ext=json.load(open('ext.json'))
print('ready')
for cycle in range(140):
 files=sorted(Path('crop').glob('all_*.png'),key=lambda p:(not p.stem.startswith('user'),p.stem))
 queue=[p for p in files if not Path('scores',p.stem+'.npz').exists()]
 if not queue:
  if Path('scan.done').exists():break
  time.sleep(6);continue
 print('remaining',len(queue))
 for i in range(0,len(queue),32):
  if i%512==0:
   print(i,time.strftime('%T'))
   if not idle():raise SystemExit('yield')
  canvas=np.zeros((1024,2048,3),np.uint8)
  boxes=[];keys=[];qs=[];emb.clear()
  for j,f in enumerate(queue[i:i+32]):
   k=f.stem;im=cv2.imread(str(f))
   if im is None:continue
   h,w=im.shape[:2]
   if min(h,w)<11:continue
   if max(h,w)>210:
    im=cv2.resize(im,(160,160));h=w=160
   x=j%8*256+14;y=j//8*256+14
   canvas[y:y+h,x:x+w]=im
   if k.startswith(('ex_','blind_','guard_')):a=b=0
   else:a=b=int(min(w,h)*.098)
   boxes.append([x+a,y+b,x+w-a,y+h-b]);keys.append(k)
   if k[0].isdigit():
    base,z=k.rsplit('_',1)
    qs.append(json.load(open('crop/'+base+'.json'))['boxes'][int(z)][4])
   else:qs.append(.96)
  if not keys:continue
  with torch.inference_mode():out=engine.classify(canvas,boxes,country='SI',qualities=qs)
  assert len(out)==len(emb)==len(keys)
  for k,v,o in zip(keys,emb,out):
   np.savez('scores/'+k+'.npz',x=v,code=o['code'],conf=o['conf'],reason=o['decision'])
  time.sleep(.10)
