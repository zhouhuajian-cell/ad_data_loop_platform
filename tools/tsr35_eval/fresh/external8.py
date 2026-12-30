from decision8 import *
import csv
def evaluate():
 x=np.load('v8/hold.npz')['features'];pics=np.load('v8/hold.npy')
 m=dict(np.load('v6/zone.npz'));gt=read('v8/hold.local')
 out=[]
 for img,k,s,p in zip(pics,gt,score(x,m),classify(x,m)):
  out.append((k,paired('Other',1.,s,p,evidence(img,[0,0,64,64]))))
 with open('v8/external.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['类别编码','样本','正确或阴性未触发','反判','未判定','其他错误'])
  for k in sorted(set(gt)):
   q=[p for t,p in out if t==k];opp=targets[targets.index(k)^1] if k in targets else None
   correct=q.count(k);wrong=q.count(opp);skip=q.count('Other') if k!='Other' else 0
   w.writerow([k,len(q),correct,wrong,skip,len(q)-correct-wrong-skip])
if __name__=='__main__':evaluate()
