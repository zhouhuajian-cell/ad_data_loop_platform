from common import *
import cv2,torch
from ultralytics import YOLO
def main(manifest):
 path=Path('/opt/ad_mining/weights/yolo26n.pt')
 assert hashfile(path)=='9b09cc8bf347f0fc8a5f7657480587f25db09b34bf33b0652110fb03a8ad4fef'
 assert not torch.cuda.is_available()
 torch.set_num_threads(2);cv2.setNumThreads(1)
 model=YOLO(str(path))
 assert [model.names[i] for i in (0,1,3)]==['person','bicycle','motorcycle']
 D=P/'det';D.mkdir(exist_ok=True)
 rows={};ts=time.monotonic()
 for num,(part,i,j) in enumerate(read(P/manifest)):
  if part not in rows:rows[part]=read(P/(part+'.json'))
  h=rows[part][i][4];out=D/(h+'.json')
  if out.exists():continue
  f=P/(h+'.jpg')
  for _ in range(60):
   if f.is_file() and f.stat().st_size>0:break
   time.sleep(2)
  im=cv2.imread(str(f));hh,ww=im.shape[:2]
  with torch.inference_mode():
   pred=model.predict(im,device='cpu',imgsz=736,conf=.08,classes=[0,1,3],verbose=False)[0]
  det=[]
  for l,t,r,b,q,c in pred.boxes.data.cpu().tolist():
   det.append([int(c),round(q,5),round(l*400/ww,2),round(t*225/hh,2),round(r*400/ww,2),round(b*225/hh,2)])
  dump(out,dict(h=h,image=hashfile(f),boxes=det))
  if num%25==0:print(num,round(time.monotonic()-ts,2))
 print('complete',round(time.monotonic()-ts,2))
if __name__=='__main__':main(sys.argv[1])
