from train6 import *
from validate_panel import ev,iou
import csv,copy,sys
from direction9 import *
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
 tab,a=ev(rows,new)
 prev,prior_a=ev(rows,old)
 tab["before"]=prev["after"]
 a=[["before",*r[1:]] for r in prior_a if r[0]=="after"]+[r for r in a if r[0]=="after"]
 result=[]
 for k in targets:
  v,w=[tab[arm]['all']['all'][k] for arm in ('before','after')]
  opposite=targets[targets.index(k)^1]
  wrong=[sum(arm==side and t==k and p==opposite for side,sha,cc,b,t,p in a) for arm in ('before','after')]
  result.append([name,k,v['gt'],v['located'],v['tp_gt'],w['located'],w['tp_gt'],w['pred'],w['pred']-w['tp_pred'],*wrong])
 print(name,'sum',np.array([r[2:] for r in result]).sum(0),flush=True)
 print('business',[tab[arm]['all']['all']['BUSINESS'] for arm in ('before','after')],flush=True)
 Path('v9/'+name+'-audit.local').write_text(json.dumps(a))
 Path('v9/'+name+'-metrics.json').write_text(json.dumps(tab))
 return result
if __name__=='__main__':
 model=dict(np.load('v6/zone.npz'))
 for k in sys.argv[1:]:
  data=evaluate(k,model)
  with open('v9/'+k+'-report.csv','w',encoding='utf-8-sig',newline='') as f:
   w=csv.writer(f);w.writerow(['组别','类别编码','真值','上版定位','上版正确','本版定位','本版正确','本版预测','本版误报','上版起终点反判','本版起终点反判']);w.writerows(data)
