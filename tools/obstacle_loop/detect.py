from pathlib import Path
import os,json,hashlib,time,sys
import numpy as np
import cv2,torch
from ultralytics import YOLO
WEIGHT=Path('/opt/ad_mining/yolov8x.pt')
PIN='3df4ada6b4dad6d657868f2fdf7faecfb34dcfccf3a25c4b82079064718524c8'
def digest(b):return hashlib.sha256(b).hexdigest()
def run(manifest):
 torch.set_num_threads(2);cv2.setNumThreads(1)
 assert not torch.cuda.is_available() and digest(WEIGHT.read_bytes())==PIN
 rows=json.loads(Path(manifest).read_bytes())['rows']
 model=YOLO(str(WEIGHT));print(PIN,len(rows))
 for size in (960,1280):
  for r in rows:
   sha=r['sha'];p=Path('results')/(sha+'-'+str(size)+'.json')
   if p.exists():
    old=json.loads(p.read_bytes())
    assert old['weights']==PIN and old['sha']==sha and old['imgsz']==size
    continue
   raw=(Path('images')/(sha+'.jpg')).read_bytes()
   assert digest(raw)==sha
   im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
   h,w=im.shape[:2]
   if max(h,w)>1280:
    scale=1280/max(h,w);im=cv2.resize(im,(round(w*scale),round(h*scale)),interpolation=cv2.INTER_AREA)
   h,w=im.shape[:2]
   with torch.inference_mode():
    pred=model.predict(im,device='cpu',imgsz=size,conf=.15,verbose=False,classes=[0,1,2,3,5,7])[0]
   boxes=[]
   for x,y,u,v,conf,k in pred.boxes.data.cpu().tolist():
    if min(u-x,v-y)<8:continue
    boxes.append([pred.names[int(k)],round(conf,5),[round(x*640/w,2),round(y*360/h,2),round(u*640/w,2),round(v*360/h,2)]])
   tmp=p.with_suffix('.partial')
   tmp.write_text(json.dumps(dict(sha=sha,weights=PIN,imgsz=size,boxes=boxes)))
   tmp.replace(p);print(size,r['id'],flush=True)
if __name__=='__main__':
 for name in sys.argv[1:]:run(name)
