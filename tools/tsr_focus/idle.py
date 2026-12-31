import cv2,torch,json,time,hashlib
from pathlib import Path
from ultralytics import YOLO
cv2.setNumThreads(1);torch.set_num_threads(3)
folder=Path('/mnt/to_label_new/05_tlts/overseas_tsr/20261231_overseas_tsr_pre-label_7898')
model=YOLO('/data/models/tsr_sign_global/runs/rc10_1228/serial1/rc10m/fit/fit/weights/best.pt')
print(model.names)
classes=['解除区域限速','高速限速','停车让行','注意儿童','注意施工','城市限速','区域限速','解除高速限速','解除限速','禁止驶入','注意人行道','33','RD']
Path('crop').mkdir(exist_ok=True)
import subprocess
active=set()
def idle():
 import urllib.request
 try:
  with urllib.request.urlopen('http://127.0.0.1:8010/api/tasks/summary',timeout=3) as r:
   t=json.load(r)['unified_tasks']
  return not any(a['state'] in ('running','queued','packing') for a in t)
 except Exception:return False
assert idle()
torch.cuda.set_per_process_memory_fraction(.22)
for j in [2,3,4,6,10,8,9,7,5,11,12,1]:
 k=classes[j]
 files=sorted((folder/k).rglob('*.jpg'))
 seen=set();order=[];rest=[]
 for f in files:
  if not f.stem.replace('.','').isdigit():continue
  group=int(float(f.stem)//8)
  (rest if group in seen else order).append(f)
  seen.add(group)
 order=(order+rest)[:(220 if j<5 else 65)]
 print(k,len(files),len(order),time.strftime('%T'))
 for i,f in enumerate(order):
  key=f'{j:02d}_{i:03d}'
  dest=Path('crop',key+'.json')
  if dest.exists():continue
  if i%20==0 and not idle():raise SystemExit('yield production')
  time.sleep(.045)
  buf=f.read_bytes()
  import numpy as np
  im=cv2.imdecode(np.frombuffer(buf,np.uint8),1)
  if im is None:continue
  det=model.predict(im,imgsz=960,conf=.22,device=0,verbose=False,max_det=12)[0].boxes.data.tolist()
  for z,(x,y,r,b,p,c) in enumerate(det):
   pad=int(max(r-x,b-y)*.12)
   a=im[max(0,int(y)-pad):int(b)+pad,max(0,int(x)-pad):int(r)+pad]
   if a.size:cv2.imwrite('crop/'+key+'_'+str(z)+'.png',a)
  dest.write_text(json.dumps(dict(file=str(f.relative_to(folder)),sha=hashlib.sha256(buf).hexdigest(),shape=im.shape,boxes=det)))
