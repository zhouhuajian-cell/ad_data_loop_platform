import cv2,json,numpy as np,sys,collections
from pathlib import Path
C=['E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE_CANCEL','E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_START','Ban_Stop','Warning_Child','Warning_ConstructionSign','rocks','E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE','E_SIGN_GUIDE_HIGHWAY_START','E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_END','Ban_NoEntry']
def sheet(name,keys,size=48):
 if not keys:return
 Path(name+'.json').write_text(json.dumps(keys))
 out=[]
 for i,k in enumerate(keys):
  a=np.zeros((size+14,size+2,3),np.uint8)
  a[:size,:size]=cv2.resize(cv2.imread('crop/'+k+'.png'),(size,size))
  cv2.putText(a,str(i),(1,size+11),0,.37,(255,255,255),1)
  out.append(a)
 out.extend([np.zeros_like(out[0])]*(-len(out)%16))
 cv2.imwrite(name+'.jpg',np.vstack([np.hstack(out[i:i+16]) for i in range(0,len(out),16)]))
if __name__=='__main__':
 ext=json.load(open('ext.json'))
 X=[];keys=[];y=[];old=[]
 for p in sorted(Path('scores').glob('*.npz')):
  k=p.stem
  with np.load(p) as z:
   X.append(z['x']);old.append(str(z['code']))
  keys.append(k);y.append(ext.get(k,[-1])[0])
 X=np.stack(X);y=np.array(y);old=np.array(old);keys=np.array(keys)
 np.savez('data.npz',X=X,y=y,old=old,keys=keys)
 for k,v in zip(keys,old):
  if k.startswith('user'):print(k,v)
 for j in range(6):
  print(j,collections.Counter(old[y==j]).most_common(4))
 sheet('example',[k for k in keys if k.startswith('user')]+[k for j in range(10) for k in keys[y==j][:5]],70)
 labels=np.array([k[:2] for k in keys])
 train=np.array([k.startswith('ex_') and '_train_' in k and not k.startswith('ex_nl') for k in keys])
 p=X[train];t=y[train];q=X@p.T
 for j in range(5):
  ix=np.where(np.char.isnumeric(labels)&((labels==f'{j:02d}')|(old==C[j])))[0]
  if j==1:ix=np.where(np.char.isnumeric(labels))[0]
  pred=q[ix][:,t==j].max(1)
  ranked=ix[np.argsort(-pred)]
  items=[];seen=set()
  for i in ranked:
   name=keys[i];src=name.rsplit('_',1)[0];rec=json.load(open('crop/'+src+'.json'));g=int(float(Path(rec['file']).stem)//5)
   if g in seen:continue
   seen.add(g);items.append(name)
   if len(items)>=96:break
  sheet('sel'+str(j),items)
  print(j,len(items),collections.Counter(old[ix]).most_common(3))
