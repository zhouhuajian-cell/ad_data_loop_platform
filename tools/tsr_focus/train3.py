from focus import *
from pathlib import Path
import json,hashlib,collections
data=np.load('data.npz');X,k,y,old=[data[a] for a in ('X','keys','y','old')]
ext=json.load(open('ext.json'))
gt={};ts={}
for j in range(5):
 keys=json.load(open('sel'+str(j)+'.json'))
 if j==0:pos=set(range(26))-{17,19,20,22,23}
 if j==1:pos=set()
 if j==2:pos=set(range(96))-{76,77,85,86,92,93}
 if j==3:pos=set(range(65))-{2,4,11,14,17,33,41,43,46,59,60,61,63,64}
 if j==4:pos=set(range(66))-{13,18,29,49,54,55,56,64,65}
 for n,key in enumerate(keys):
  if n in pos:gt[key]=j
  elif j==1 and n in [15,19,32,44,51,70,74,77,86]:gt[key]=7 if n in [32,51,74,77,86] else 11
  elif j==3 and n in [2,4,11,14,33,41,46,59,60,61,63]:gt[key]=14
  elif j==4 and n in [13,18,29,49,54,55,56]:gt[key]=14
  else:continue
  ts[key]=float(Path(json.load(open('crop/'+key.rsplit('_',1)[0]+'.json'))['file']).stem)
for i,name in enumerate(k):
 if name in gt:y[i]=gt[name]
train=np.array([(x in ext and ext[x][2]=='train' and ext[x][1] in ('be','de')) or (x in gt and gt[x]!=0 and ts[x]<1792857600) for x in k])
si=np.array([x in gt and (gt[x]==0 or ts[x]>1792857900) for x in k])
val=np.array([x in ext and ext[x][2]=='val' for x in k])
hold=np.array([x in ext and ext[x][1]=='nl' and ext[x][2]=='train' for x in k])
nl=np.array([x in ext and ext[x][1]=='nl' and ext[x][2]=='val' for x in k])
# Exclude near-identical crops from evaluation.
similar=(X@X[train].T).max(1)
val &= similar<.975
si &= similar<.975
mean=X[train].mean(0);z=norm(X-mean)
a=np.c_[z[train],np.ones(train.sum())];b=np.eye(15)[y[train]]
w=np.linalg.solve(a.T@a+np.eye(a.shape[1])*.095,a.T@b)
model=dict(mean=mean,weight=w[:-1].astype('f'),bias=w[-1].astype('f'),logo=z[k=='user_ad'][0],cuts=np.array([.40,.48,.52,.42,.40]))
base=Path('/data/models/tsr_sign_global/runs/rc15-20261229/detail')
prior=json.load(open(base/'labels.json'))
hx=np.load(base/'train-crop.npy')
htr=np.array([r['source']=='train' for r in prior])
hlabels=np.array([C.index(r['code']) if r['code'] in C else 5 for r in prior])
# Exclude near-duplicates of this auxiliary training bank in chunks.
for start in range(0,len(X),256):
 block=slice(start,start+256)
 similar[block]=np.maximum(similar[block],(X[block]@hx[htr].T).max(1))
val &= similar<.975
si &= similar<.975
hold &= similar<.975
g=np.concatenate([norm(hx[htr]-mean),z[train]])
g=np.c_[g,np.ones(len(g))]
l=np.concatenate([hlabels[htr],np.minimum(y[train],5)])
t=np.eye(6)[l,:5]
weight=np.where(l==5,.2,1.0)
weight[sum(htr):]=2
# Add known confusing classes for a contrastive veto. No additional test set rows used.
neg=np.array([i for i,r in enumerate(prior) if r['source']=='transfer' and r['code'] not in C and i%3!=0])
g=np.vstack([g,np.c_[norm(hx[neg]-mean),np.ones(len(neg))]])
t=np.vstack([t,np.zeros((len(neg),5))])
weight=np.r_[weight,np.repeat(.65,len(neg))]
m=np.linalg.solve(g.T@(weight[:,None]*g)+.25*np.eye(g.shape[1]),g.T@(weight[:,None]*t))
model.update(guard=m[:-1].astype('f'),intercept=m[-1].astype('f'),floor=np.array([.40,.36,.35,.42,.40]),zone=z[k=='user_cona'][0],cliff=z[k=='user_rock'][0],cuts=np.array([.43,.50,.55,.55,.58]))
np.savez('focus-v3.npz',**model)
new,s=predict(X,old,model)
def report(mask):
 out={}
 for j,c in enumerate(C):
  def metrics(p):
   tp=int(sum(mask&(p==c)&(y==j)));fp=int(sum(mask&(p==c)&(y!=j)));fn=int(sum(mask&(p!=c)&(y==j)))
   return [tp,fp,fn,round(tp/max(1,tp+fp),4),round(tp/max(1,tp+fn),4),round(2*tp/max(1,2*tp+fp+fn),4)]
  out[c]=[metrics(old),metrics(new)]
 out['rock_fp']=[int(sum(mask&(y==5)&np.isin(p,C[3:]))) for p in (old,new)]
 out['rock_n']=int(sum(mask&(y==5)))
 out['zone_start_as_end']=[int(sum(mask&(y==6)&(p==C[0]))) for p in (old,new)]
 out['motorway_as_express']=[int(sum(mask&(y==7)&(p==C[1]))) for p in (old,new)]
 return out
print('train,SItrain,val,SIval',sum(train),sum(train&np.char.isnumeric(np.array([x[0] for x in k]))),sum(val),sum(si))
results={}
for name,mask in [('external',val),('SI',si),('NL',val&nl),('extra_hold',hold)]:
 results[name]=report(mask)
 print(name,[(a[:3],b[:3]) for a,b in list(results[name].values())[:5]],list(results[name].values())[5:])
for name in ['ad','rock','cona']:
 files=sorted(Path('scores').glob('var_'+name+'_*.npz'))
 if not files:continue
 arr=[np.load(f) for f in files]
 before=np.array([str(f['code']) for f in arr])
 after,scores=predict(np.stack([f['x'] for f in arr]),before,model)
 print(name,collections.Counter(before),collections.Counter(after))
 results[name]=[dict(collections.Counter(before)),dict(collections.Counter(after))]
results.update(extra_hold_n=int(sum(hold)),prior_train=int(sum(htr)),train=int(sum(train)),external_n=int(sum(val)),si_n=int(sum(si)),nl_n=int(sum(val&nl)),sha256=hashlib.sha256(Path('focus-v3.npz').read_bytes()).hexdigest())
Path('result3.json').write_text(json.dumps(results,indent=2))
Path('split3.local').write_text(json.dumps([[x,int(j),'train' if tr else 'val'] for x,j,tr,v in zip(k,y,train,si|val|hold) if tr or v]))
control=np.array([r['source']=='transfer' and r['code'] not in C and i%3==0 for i,r in enumerate(prior)])
ctrl,_=predict(hx[control],np.repeat('Other',sum(control)),model)
print('independent non-target stress',len(ctrl),collections.Counter(ctrl))
for name in ['user_ad','user_rock','user_cona']:print(name,old[k==name],new[k==name])
