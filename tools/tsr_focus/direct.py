"""Combined offline inference on already detected sign crops. Paths are used for image I/O only."""
from pathlib import Path
import sys,cv2,json,torch,numpy as np,argparse
from classify35 import Head
sys.path.insert(0,'/opt/ue5_synth/tools')
from tsr_sem_rc16 import RC16SemanticEngine
from torch.nn.functional import normalize as unit
class Classifier:
 def __init__(self,model_dir='.',device='cuda'):
  self.head=Head(model_dir)
  self.net=RC16SemanticEngine(device=device)
 def classify(self,images,country='SI'):
  if not 1<=len(images)<=16:raise ValueError('Expected 1–16 nonempty crops')
  canvas=np.zeros((512,2048,3),np.uint8);boxes=[]
  for j,im in enumerate(images):
   h,w=im.shape[:2]
   if min(h,w)<11:raise ValueError('Too small for classification')
   if max(h,w)>210:im=cv2.resize(im,(160,160));h=w=160
   x=j%8*256+14;y=j//8*256+14
   canvas[y:y+h,x:x+w]=im
   a=int(min(w,h)*.098)
   boxes.append([x+a,y+a,x+w-a,y+h-a])
  xs=[]
  def hook(mod,arg,out):
   z=out.last_hidden_state.float()
   xs.append(unit(torch.cat([unit(z[:,0],dim=1),unit(z[:,1:].mean(1),dim=1)],1),dim=1).cpu().numpy())
  handle=self.net._dino_s.register_forward_hook(hook)
  try:
   with torch.inference_mode():raw=self.net.classify(canvas,boxes,country,qualities=[.96]*len(images))
  finally:handle.remove()
  return self.head.infer(xs[0],np.array([r['code'] for r in raw]),images)
if __name__=='__main__':
 from scan_all import idle
 p=argparse.ArgumentParser();p.add_argument('--country',default='SI');p.add_argument('files',nargs='+')
 a=p.parse_args()
 assert idle()
 torch.cuda.set_per_process_memory_fraction(.25);torch.set_num_threads(2)
 c=Classifier()
 for i in range(0,len(a.files),16):
  files=a.files[i:i+16];imgs=[cv2.imread(f) for f in files]
  if any(x is None for x in imgs):raise ValueError('bad file')
  for f,pred in zip(files,c.classify(imgs,a.country)):print(json.dumps(dict(file=f,**pred),ensure_ascii=False))
