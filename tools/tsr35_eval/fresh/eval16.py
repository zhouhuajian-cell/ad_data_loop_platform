from train6 import *
from validate_panel import ev,iou
import csv,copy,sys
from route16 import *
def evaluate(name,model):
 d=Path(name);rows=read(d/'test.json');old=read(d/'baseline6.local');new=copy.deepcopy(old)
 secondary={sha:[] for sha in new};directional={}
 for n in range(0,len(rows),12):
  keys=read(d/'sem'/f'{n}.json')
  if not keys:continue
  x=np.load(d/'sem'/f'{n}.npz')['features'];vals=score(x,model)
  indices=Counter()
  last=None
  for (sha,j),s,pair in zip(keys,vals,classify(x,model)):
   idx=indices[sha];indices[sha]+=1
   r=new[sha][idx];b,q,orig,prev,why=r
   if s is None and pair[-1]<.12:continue
   if last!=sha:im=cv2.imread(str(d/"images"/(sha+".jpg")));last=sha
   visual=evidence(im,b)
   if pair[0]==2 and pair[-1]>.38:directional[sha,idx]=(pair,visual,list(b))
   pred=decide(prev,q,s) if s else prev
   if pred==prev:
    alt=paired(prev,q,s,pair,evidence(im,b))
    if alt!=prev:secondary[sha].append((idx,alt))
    continue
   if pred and not prev and any(z[3] and z[3]!="Other" and iou(z[0],b)>=.4 for z in new[sha]):continue
   if pred!=prev:r[4]="zone6"
   r[3]=pred
 path=Path("v6")/(name+"-expand.local")
 if path.exists():complete(new,read(path),score(np.load(path.with_suffix(".npz"))["features"],model),iou)
 for sha in new:
  second_pass(new[sha],secondary[sha])
  for j,item in enumerate(new[sha]):
   if (sha,j) not in directional:continue
   pair,vis,b=directional[sha,j]
   if item[0]!=b:continue
   prev=item[3]
   replacement=direction(prev,item[1],pair,vis)
   if replacement==prev:continue
   if not prev and any(z[3] and overlap(b,z[0])>.5 for z in new[sha]):continue
   item[3]=replacement;item[4]='zone6'
  resolve(new[sha])
  for r,z in zip(new[sha],old[sha]):r[2]=z[3]
 old=copy.deepcopy(new)
 bk=dict(np.load('v11/bike.npz'));bike={}
 patch=dict(np.load('v10/model.npz'))
 for n in range(0,len(rows),12):
  keys=read(d/'sem'/f'{n}.json')
  if not keys:continue
  x=np.load(d/'sem'/f'{n}.npz')['features'];pos=Counter()
  last=None
  for (sha,j),s,p,f in zip(keys,score(x,patch),classify(x,patch),norm(x-bk["mean"])@bk["beta"]):
   ix=pos[sha];pos[sha]+=1;bike[sha,ix]=(f,p)
   b,q,_,previous,_=new[sha][ix]
   if previous not in ('Other',None) or q<.22 or s is None or s[0] not in focus:continue
   if last!=sha:im=cv2.imread(str(d/'images'/(sha+'.jpg')));last=sha
   alt=recovery(previous,q,p,evidence(im,b),s)
   if alt==previous:continue
   if any(z[3] not in (None,'Other') and overlap(b,z[0])>.5 for z in new[sha]):continue
   new[sha][ix][3:]=[alt,'zone6']
 for sha,rs in new.items():
  if not any(r['sha']==sha and r['country']=='DE' for r in rows):continue
  im=None
  for j,r in enumerate(rs):
   if r[3]!=targets[6] and (r[3] not in [None,'Other'] or bike[sha,j][1][0]!=3 or r[1]<.70):continue
   if im is None:im=cv2.imread(str(d/'images'/(sha+'.jpg')))
   l,t,u,v=map(round,r[0]);label=german_bike(old[sha][j][3],r[3],im[t:v,l:u],*bike[sha,j],r[1])
   if label==targets[6] and r[3]!=label and any(i!=j and z[3] not in (None,'Other') and overlap(z[0],r[0])>.45 for i,z in enumerate(rs)):continue
   r[3]=label
 path=Path('v11')/(name+'-box.local')
 items=read(path)
 if items:
  x=np.load(path.with_suffix('.npz'))['features']
  repair(new,items,score(x,patch),score(x,model))
 for sha in new:resolve(new[sha])
 old=copy.deepcopy(new)
 rerank(d,new)
 Path('v16/'+name+'-results.local').write_text(json.dumps([old,new]))
 tab,a=ev(rows,new)
 prev,prior_a=ev(rows,old)
 tab["before"]=prev["after"]
 a=[["before",*r[1:]] for r in prior_a if r[0]=="after"]+[r for r in a if r[0]=="after"]
 result=[]
 for k in targets+labels[2:4]:
  v,w=[tab[arm]['all']['all'][k] for arm in ('before','after')]
  opposite=targets[targets.index(k)^1] if k in targets else labels[labels.index(k)^1]
  wrong=[sum(arm==side and t==k and p==opposite for side,sha,cc,b,t,p in a) for arm in ('before','after')]
  result.append([name,k,v['gt'],v['located'],v['tp_gt'],w['located'],w['tp_gt'],w['pred'],w['pred']-w['tp_pred'],*wrong])
 print(name,'sum',np.array([r[2:] for r in result]).sum(0),flush=True)
 print('business',[tab[arm]['all']['all']['BUSINESS'] for arm in ('before','after')],flush=True)
 Path('v16/'+name+'-audit.local').write_text(json.dumps(a))
 Path('v16/'+name+'-metrics.json').write_text(json.dumps(tab))
 return result
if __name__=='__main__':
 model=dict(np.load('v6/zone.npz'))
 for k in sys.argv[1:]:
  data=evaluate(k,model)
  with open('v16/'+k+'-report.csv','w',encoding='utf-8-sig',newline='') as f:
   w=csv.writer(f);w.writerow(['组别','类别编码','真值','上版定位','上版正确','本版定位','本版正确','本版预测','本版误报','上版起终点反判','本版起终点反判']);w.writerows(data)
