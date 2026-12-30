from guard5 import *
from validate_panel import *
from fewshot import recommend
from proposals import batches
from collections import Counter
import csv
def evaluate(k):
 oldmodel=dict(np.load('expert2.npz'));m=dict(np.load('expert3.npz'))
 stats0=Counter()
 for r,t,sc,imgs,x in batches(k):
  idx=[r['boxes'].index(b) for b,q in r['M']]
  if not idx:continue
  scores={key:v[idx] for key,v in sc.items()}
  em=x[idx];im=imgs[idx];scores['features']=em
  cand=[j for j,bq in enumerate(r['M']) if (scores['whole'][j,CODES.index(CH)]>.88 or scores['probe'][j,CODES.index(CH)]>.50) and child(scores,j,im[j])]
  if not cand:continue
  old=compute(dict(country=r['country'],boxes=[b for b,q in r['M']]),scores,im,em,oldmodel)
  tags=score_tags(em);extra=hints(em,oldmodel,scores);new=recommend(em,m)
  for j in cand:
   b,q=r['M'][j];first=predict(old[j],extra[j],tags[j],b,q,[],0)[0]
   prior=new[j] if new[j] and old[j][0]=='Other' else first
   if prior!='Other':continue
   truth=max([(iou(b,a[0]),a[1])for a in t['gt']]+[(0,'none')])
   if truth[1]!=CH:print('negative',k,r['country'],b,round(float(scores['whole'][j,CODES.index(CH)]),3),round(float(scores['probe'][j,CODES.index(CH)]),3),flush=True)
   stats0[truth[1] if truth[0]>=.5 else 'none']+=1
 print(k,stats0,flush=True)
 return [k,stats0[CH],sum(stats0.values())-stats0[CH]]
if __name__=='__main__':
 with open('v5/child-history.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['历史组','新增匹配儿童框','其他或无匹配']);w.writerows(evaluate(k) for k in ('hold','auxiliary','cal','extended','site'))
