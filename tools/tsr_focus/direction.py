import cv2,numpy as np,json,torch
from pathlib import Path
from classify35 import encode
from transformers import AutoModel
from scan_all import idle
assert idle()
torch.cuda.set_per_process_memory_fraction(.22)
torch.set_num_threads(2);cv2.setNumThreads(1)
net=AutoModel.from_pretrained('/opt/ue5_releases/ae5cc6c-1797910931064/models',local_files_only=True).eval().to('cuda')
d=json.load(open('dataset35.local'))
assets=[];y=[]
for key,code in d['train'].items():
 if code not in (0,22,24):continue
 im=cv2.resize(cv2.imread('crop/'+key+'.png'),(64,64))
 for v in [0,1,2,3]:
  tile=im.copy()
  # Include shared paths as negatives under the same augmentation.
  shift=[0,-2,1,0][v];w=[3,4,5,4][v]
  cv2.line(tile,(13,51+shift),(51,13+shift),[(38,35,181),(55,51,195),(40,38,144),(63,58,163)][v],w,cv2.LINE_AA)
  if v%2:tile=cv2.resize(cv2.resize(tile,(22,22)),(64,64))
  assets.append(tile);y.append({0:0,22:23,24:25}[code])
x=np.vstack([encode(assets[i:i+32],net,'cuda') for i in range(0,len(y),32)])
np.savez('direction.npz',X=x,y=np.array(y))
print(len(y))
