from guard5 import *
from core35 import *
import csv
def analyze(key,trial):
 data=load('v5/'+key+'.local')
 sc=dict(np.load('v5/'+key+'.npz'))
 from rc12_signnet import crop
 import cv2
 for i,t in enumerate(load('v5/'+trial+'.local')):
  img=crop(cv2.imread(t[-2]),t[-1])
  if data[i][-1]=='Other' and child(sc,i,img):data[i][-1]=CH
 return data
def report():
 main=analyze('check','sims')
 extra=analyze('swcheck','sweep')
 data=main+extra;bykey={}
 for i,t in enumerate(data):
  if t[-1]!=t[-2]:continue
  key=(t[0],t[1])
  if key not in bykey or (t[6]=='strict' and bykey[key][6]!='strict'):bykey[key]=t+['sim'+str(i) if i<len(main) else 'sweep'+str(i-len(main))]
 out=[]
 for f in ['review-final.csv','review-real.csv']:
  rows=list(csv.reader(open(f,encoding='utf-8-sig')))[1:]
  for r in rows:
   key=('.' if f=='review-final.csv' else 'real35',int(r[1]))
   z=bykey.get(key)
   if z:
    status='原门槛通过' if z[6]=='strict' else '原图对照候选'
    out.append(r[:5]+[r[-1],z[4],z[5],z[7],z[-2],status,z[-1]])
   else:out.append(r[:5]+[r[-1]]+['']*4+['此前通过' if '一致' in r[-1] and '不一致' not in r[-1] else '继续拦截',''])
 with open('v5/sim-review.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['组别','编号','国家','形状','原始素材','上次结果','备选素材','方式','框IoU','给定框分类','本次结果','实验编号']);w.writerows(out)
 print(collections.Counter((t[0],t[-2]) for t in out))
 print([t[1:] for t in out if '类别不一致' in t[5]])
if __name__=='__main__':report()
