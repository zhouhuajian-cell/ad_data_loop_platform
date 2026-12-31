from ro_report import rows,out,src
from scan_all import idle
import cv2,torch,time,hashlib,json
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from ultralytics import YOLO
from classify35 import encode
from transformers import AutoModel
from pathlib import Path
def read(i):
 r=rows[i];p=Path(r['path'])
 assert str(p.resolve()).startswith('/mnt/logs_new/')
 raw=p.read_bytes();assert hashlib.sha256(raw).hexdigest()==r['sha256']
 return cv2.imdecode(np.frombuffer(raw,np.uint8),1)
def iou(a,b):
 x,y,r,t=a;l,v,u,w=b
 overlap=max(0,min(r,u)-max(l,x))*max(0,min(t,w)-max(v,y))
 return overlap/((r-x)*(t-y)+(u-l)*(w-v)-overlap)
if __name__=='__main__':
 assert idle()
 torch.cuda.set_per_process_memory_fraction(.36);torch.set_num_threads(2);cv2.setNumThreads(1)
 model=YOLO('/data/models/tsr_sign_global/runs/rc10_1228/serial1/rc10m/fit/fit/weights/best.pt')
 enc=AutoModel.from_pretrained('/opt/ue5_releases/ae5cc6c-1797910931064/models',local_files_only=True).eval().cuda()
 dest=out/'extra';dest.mkdir(exist_ok=True)
 with ThreadPoolExecutor(5) as pool:
  for start in range(0,len(rows),32):
   f=dest/(str(start)+'.npz')
   if f.exists():continue
   if start%128==0:
    print(time.strftime('%T'),start)
    if not idle():raise SystemExit('yield')
   keys=[];crops=[]
   for first in range(start,min(len(rows),start+32),8):
    images=list(pool.map(read,range(first,min(len(rows),first+8))))
    res=model.predict(images,imgsz=960,conf=.22,device=0,half=True,verbose=False,max_det=30)
    for i,(im,r) in enumerate(zip(images,res),first):
     for x,y,u,v,p,c in r.boxes.data.tolist():
      if min(u-x,v-y)<13 or not .4<(u-x)/(v-y)<1.45:continue
      if any(iou([x,y,u,v],h['box'])>.38 for h in rows[i]['hits']):continue
      l,t,b,a=map(round,[x,y,u,v])
      dx,dy=.12*(b-l),.12*(a-t)
      crops.append(cv2.resize(im[max(0,int(t-dy)):int(np.ceil(a+dy)),max(0,int(l-dx)):int(np.ceil(b+dx))],(64,64)))
      keys.append((i,l,t,b,a,p))
   X=np.vstack([encode(crops[k:k+32],enc,'cuda') for k in range(0,len(crops),32)]) if crops else np.empty((0,768))
   np.savez_compressed(f,X=X,keys=np.array(keys).reshape(-1,6),im=np.array(crops,dtype=np.uint8).reshape(-1,64,64,3))
 print('done')
