"""Offline crop inference. Image pixels only. Never use the source folder as a label."""
import json,argparse
from pathlib import Path
import numpy as np
from focus import predict,norm,C
class Head:
 def __init__(self,root):
  root=Path(root)
  self.m=dict(np.load(root/'semantic35.npz',allow_pickle=False))
  self.focus=dict(np.load(root/'focus-v4.npz',allow_pickle=False))
  self.codes=self.m['codes'].tolist();self.names=self.m['names'].tolist()
  assert len(self.codes)==37 and self.codes[0]=='Other'
  self.express=np.load(root/'express.npz')['beta']
  self.aux=dict(np.load(root/'direction.npz'))
 def infer(self,x,original=None,images=None,files=None):
  z=norm(x-self.m['mu']);w=self.m['W']
  scores=z@w[:-1]+w[-1]
  sim=z@self.m['prototypes'].T
  best=scores.argmax(1);second=np.partition(scores,-2,axis=1)[:,-2]
  old=np.array(original if original is not None else ['Other']*len(x),dtype='<U96')
  focused,rank=predict(x,old,self.focus)
  near=z@self.m['support'].T
  aug=norm(self.aux['X']-self.m['mu'])
  end=z@aug.T
  out=[]
  for i,j in enumerate(best):
   code=focused[i];value=scores[i,j];delta=value-second[i];tag='specialist' if code!=old[i] else 'base'
   if old[i]=='Other' and code=='Other' and j not in (0,35,36) and self.codes[j] not in C:
    if value>=.45 and delta>=.20:
     code=self.codes[j];tag='semantic'
   # Correct only very clear direction conflicts, not start/end pairs.
   if j in (13,14) and old[i] in self.codes[13:15] and value>.61 and delta>.35:
    code=self.codes[j];tag='direction'
   if code=='Other' and old[i]=='Other':
    j0=int(near[i].argmax());cls=int(self.m['tags'][j0])
    if cls and near[i,j0]>(.63 if cls==26 else .78) and near[i,j0]-near[i,self.m['tags']!=cls].max()>.065:
     code=self.codes[cls];tag='nearest'
   if (images is not None or files is not None) and old[i]=='Other' and code in ('Other',self.codes[24],self.codes[22],self.codes[25],self.codes[23]) and max(near[i].max(),end[i].max())>.51:
    import cv2
    image=images[i] if images is not None else cv2.imread(str(files[i]))
    b,g,r=cv2.resize(image,(48,48)).astype('f').transpose(2,0,1)
    blue=(b>1.25*r+4)&(b>g*1.06)
    red=(r>b*1.12+4)&(r>g*1.28+4)
    yy,xx=np.indices(red.shape)
    diag=red&(abs(yy+xx-47)<7)
    slash=diag.sum()>20 and diag.sum()>.62*red.sum()
    if blue.mean()>.12:
     if slash:
      bestix=end[i].argmax();cat=int(self.aux['y'][bestix])
      if cat and end[i,bestix]>.59 and end[i,bestix]-end[i,self.aux['y']!=cat].max()>.042:
       code=self.codes[cat];tag='end_guard'
      elif code in (self.codes[22],self.codes[24]):code='Other';tag='conflict'
     elif near[i].max()>.60 and self.m['tags'][near[i].argmax()]==22 and near[i].max()-near[i,self.m['tags']!=22].max()>.07:
      code=self.codes[22];tag='pedestrian'
   if code==C[1] and old[i]!=C[1] and (z[i]@self.express<.70 or scores[i,3]<.40):
    code='Other';tag='express_guard'
   if old[i]=='Other' and code in (self.codes[9],self.codes[12],self.codes[24],C[2]):
    import cv2
    tile=images[i] if images is not None else cv2.imread(str(files[i])) if files is not None else None
    if tile is not None:
     b,g,r=cv2.resize(tile,(48,48)).astype('f').transpose(2,0,1)
     red=((r>1.25*g+6)&(r>1.15*b+6)).mean()
     blue=((b>1.25*r+4)&(b>g*1.06)).mean()
     if ((code==C[2] and red<.16) or (code==self.codes[24] and blue<.20)
        or (code in (self.codes[9],self.codes[12]) and (red<.08 or value<.65))):
      code='Other';tag='shape_review'
   if old[i]=='Other':
    if (code==C[2] and scores[i,30]<.35) or (code==C[0] and (scores[i,6]<.33 or sim[i,2]<.28)):
     code='Other';tag='contrast_review'
    # Single truck silhouettes are not a reliable overtaking pair.
    if code==self.codes[9]:code='Other';tag='pair_review'
   sub=None
   if sim[i,0]>.78 and scores[i,30]<.55:
    code='Other';sub=36;tag='reject'
   elif sim[i,1]>.80 or (j==35 and value>.42 and delta>.19):
    code='Other';sub=35;tag='specialist'
   if code not in self.codes[:35]:code='Other'
   label=self.names[self.codes.index(code)] if sub is None else self.names[sub]
   out.append(dict(code=code,semantic=self.codes[sub] if sub else code,label=label,
     review=bool(code=='Other' or (code!=old[i] and (code in C[3:] or delta<.25))),source=tag,
     proposal=self.codes[j],margin=round(float(delta),3)))
  return out

def encode(crops,model,device):
 import cv2,torch,torch.nn.functional as F
 x=np.stack([cv2.resize(a,(64,64)) for a in crops])
 x=torch.tensor(x,device=device).float().flip(3)/255.
 x=(x-x.new_tensor([.485,.456,.406]))/x.new_tensor([.229,.224,.225])
 with torch.inference_mode():
  y=model(pixel_values=F.interpolate(x.permute(0,3,1,2),size=(224,224),mode='bicubic',align_corners=False)).last_hidden_state.float()
  return F.normalize(torch.cat([F.normalize(y[:,0],dim=1),F.normalize(y[:,1:].mean(1),dim=1)],dim=1),dim=1).cpu().numpy()
if __name__=='__main__':
 import cv2,torch
 from transformers import AutoModel
 p=argparse.ArgumentParser()
 p.add_argument('--models',default='.')
 p.add_argument('--encoder',default='/opt/ue5_releases/ae5cc6c-1797910931064/models')
 p.add_argument('crops',nargs='+')
 args=p.parse_args()
 torch.set_num_threads(2)
 net=AutoModel.from_pretrained(args.encoder,local_files_only=True).eval()
 head=Head(args.models)
 for i in range(0,len(args.crops),16):
  paths=args.crops[i:i+16]
  images=[cv2.imread(f) for f in paths]
  if any(a is None for a in images):raise ValueError('Unreadable crop')
  for name,v in zip(paths,head.infer(encode(images,net,'cpu'))):
   print(json.dumps(dict(path=name,**v),ensure_ascii=False))
