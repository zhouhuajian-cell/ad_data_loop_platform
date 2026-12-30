import json,csv
from pathlib import Path
import numpy as np
from PIL import Image
from guard5 import *
from core35 import ROOT,load
p=ROOT.parent/'v3-ro-20261226'
paths=load(p/'sources.json')['selected']
buf=np.load(ROOT/'cache/site/crop.npy',mmap_mode='r')
scores={**dict(np.load(ROOT/'cache/site/eval.npz')),**dict(np.load(ROOT/'cache/site/extended.npz'))}
rows=load('v5/site.local')
data=[];n=j=0
for r in load(ROOT/'cache/site/index.json'):
 for b,q in r['M']:
  k=n+r['boxes'].index(b)
  s=blue_candidate(scores,k,buf[k],b)
  if s:
   file=p/'raw'/paths[r['sha']]['path']
   with Image.open(file) as f:width=f.width
   data.append(dict(clip=str(file.parent),time=float(file.stem),scores=s,box=b,width=width,id=k,truth=rows[j][2]))
  j+=1
 n+=len(r['boxes'])
pairs=track(data)
print('pairs',[(data[i]['id'],data[j]['id']) for i,j in pairs])
out=[]
for i,r in enumerate(data):
 prev=[data[k]['id'] for k,j in pairs if j==i]
 later=[data[j]['id'] for k,j in pairs if k==i]
 if prev or later or r['truth']==PE:out.append([r['id'],r['truth'],round(r['scores'][0],3),' '.join(map(str,prev)),' '.join(map(str,later)), '轨迹候选' if prev or later else '未恢复'])
with open('v5/track.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['缓存框号','原标注','扩展模型分数','前一帧框','后一帧框','待复核']);w.writerows(out)
print('GT',sum(r[1]==PE and r[-1]=='轨迹候选' for r in out),'total',len(out))
