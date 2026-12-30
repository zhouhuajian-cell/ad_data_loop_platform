from common import *
import csv,io,math
from visual_sq8 import training_vector,REV,FMT
sys.path.insert(0,str(PREV))
from heads import metrics,average_precision,standardized,ridge,unit
def stats(h):
 rows=read(P/'det'/(h+'.json'))['boxes']
 scores=[0.,0.,0.]
 for c,s,l,t,r,b in rows:
  if max(r-l,b-t)<11:continue
  if c==3:scores[2]=max(scores[2],s)
  if c!=0:continue
  m=0
  for w,q,x,y,u,v in rows:
   if w not in (1,3) or max(u-x,v-y)<10:continue
   if x-.12*(u-x)<=(l+r)/2<=u+.12*(u-x) and t<y and y-.22*(v-y)<=b<=v+.32*(v-y):m=max(m,q)
  scores[0]=max(scores[0],s*(1-min(1,2*m)))
  scores[1]=max(scores[1],math.sqrt(s*m))
 return scores
def threshold(y,s):
 if not y.sum():return 1e6
 return float(max(s,key=lambda t:(5*(y[s>=t].sum())/(4*y.sum()+(s>=t).sum()),t)))
def quality(y,s):
 k=math.ceil(len(y)*.25)
 return (average_precision(y,s) or 0)+float(y[np.argsort(-s,kind='stable')[:k]].sum())/k
def rows(name):
 data=read(P/(name+'.json'));codes={}
 with contextlib.ExitStack() as stack:
  for cc in sorted({r[0] for r in data}):
   db=stack.enter_context(contextlib.closing(connect(cc)))
   desired={r[4] for r in data if r[0]==cc}
   for h,b in db.execute('select sha,vector from frames where vector is not null'):
    if h in desired:codes[h]=b
  if name=='train':
   picked=[data[i] for part,i,j in read(P/'picks.json') if part==name]
   for cc in set(r[0] for r in picked):
    db=stack.enter_context(contextlib.closing(connect(cc)))
    for r in picked:
     if r[0]==cc:codes[r[4]]=training_vector(db,r[4])
 return data,unit(np.frombuffer(b''.join(codes[r[4]] for r in data),dtype='<f2').reshape(len(data),1152))
def selection(name,rows0,x):
 labels=read(P/'vru-labels.json')
 pick=[(i,labels[j]) for j,(part,i,_) in enumerate(read(P/'picks.json')) if name==part]
 z=x[[i for i,a in pick]]
 y=np.array([[(-1 if k in s.partition('?')[2] else int(k in s.partition('?')[0])) for k in 'prm'] for i,s in pick])
 det=np.asarray([stats(rows0[i][4]) for i,a in pick])
 return z,y,det
def train():
 plan=read('plan.json')
 assert REV==plan['storage'] and read(P/'snapshot.json')['encoder']==VER
 groups={}
 for part in ['train','dev','test03','test05']:
  for row in read(P/(part+'.json')):
   if groups.setdefault(group(row[1]),part)!=part:raise ValueError('split leakage')
   assert partition(row[-1])==part
 parts=['train','dev']
 (x,y,d),(z,b,e)=[selection(n,*rows(n)) for n in parts]
 old=previous();q=np.load(P/'prompts.npy')
 weights=[];info=[]
 for j,c in enumerate(classes):
  tr=y[:,j]>=0;va=b[:,j]>=0
  u=x[tr];v=y[tr,j];l=z[va];g=b[va,j]
  assert min(v.sum(),len(v)-v.sum())>=3 and set(g)=={0,1}
  prior=old[j,:-2]
  proto=q[3*j:3*j+3].mean(0)
  # Give confusable high-scoring negatives a second vote.
  hard=(v==0)&(u@prior>=np.quantile(u@prior,.65))
  aug=np.vstack([u,u[hard]]);target=np.r_[v,v[hard]]
  options=[]
  for reg in [.5,3.,12.]:
   head=ridge(aug,target,reg)[0]
   for a,r in [(1,0),(.6,.4),(.6,0),(0,1),(0,0)]:
    ws=[standardized(u,w) for w in (head,prior,proto)]
    coef=np.array([a,r,max(0,1-a-r)])
    w=coef@np.stack([t[0] for t in ws]);off=coef@np.array([t[1] for t in ws])
    options.append((quality(g,l@w+off),reg,a,r,w,off))
  val,reg,a,r,w,off=max(options,key=lambda t:t[0])
  s=l@w+off
  scale=max([.5,1.,2.,4.,8.],key=lambda k:quality(g,s+k*e[va,j]))
  weights.append(np.r_[w,off,scale,threshold(g,l@prior+old[j,-2]),threshold(g,s),threshold(g,s+scale*e[va,j])])
  info.append(dict(name=c,train_n=len(u),positive=int(v.sum()),hard=int(hard.sum()),dev_n=len(l),dev_pos=int(g.sum()),reg=reg,head=a,prior=r,detector=scale))
  print(info[-1])
 meta=dict(plan=plan,source=read(P/'snapshot.json'),params=info,fit_n=len(x),dev_n=len(z),fit_features=sha(x.tobytes()),calibration_features=sha(z.tobytes()),engine=FMT,
  hashes={f:hashfile(f) for f in ['train2.py','screen.py','freeze.py','common.py','sample2.py','plan.json','private/vru-labels.json','private/picks.json']},detector=hashfile('/opt/ad_mining/weights/yolo26n.pt'),parent_code=hashfile(PREV/'heads.py'))
 version=sha(json.dumps(meta,sort_keys=True).encode())[:16]
 v=Path('versions')/version;v.mkdir(exist_ok=True)
 model=np.stack(weights)
 if not (v/'model.npy').exists():np.save(v/'model.npy',model)
 np.testing.assert_array_equal(model,np.load(v/'model.npy'))
 dump(v/'model.json',dict(meta,version=version,weight=hashfile(v/'model.npy')))
 dump(Path('candidate.json'),dict(version=version,published=False))
 print('frozen',version,flush=True)
 return v
if __name__=='__main__':train()
