from scan import *
import numpy as np
from motif5 import strong
import cv2,csv
def check():
 seen=used()
 for d in ['real35','r2','v5']:seen.update(r['sha'] for r in read(Path(d)/'test.json'))
 seen.update(p.stem for p in Path('images').glob('*.jpg'))
 for f in ['reserve-labels.json','dev-labels.json']:seen.update(r[1] for r in read(Path(f)))
 seen.update(x['sha'] for x in read(M/'rc15-20261229/extra/source.json')['samples'])
 for f in (M/'rc19_20261230/dataset/images').glob('*/*'):seen.update(re.findall('[a-f0-9]{64}',f.name))
 counts=collections.Counter();out=[]
 for pack in sorted(B.glob('202612*simulation*')):
  cc=pack.name.split('_')[3]
  cat=files(pack,cc)
  for code in ['Warning_Child','Warning_ConstructionSign','Warning_SideWalk','WARNING_TURNLEFT','WARNING_TURNRIGHT']:
   paths=list((pack/'annotation_txt'/cc/'img_txt_1').glob('*/'+code+'/**/*.txt'))
   for t in sorted(paths,key=lambda p:h(('independent5'+p.name).encode())):
    match=re.match(r'\d+_\d+_(\d{9,11}\.\d+)',t.name)
    if not match:continue
    p=cat.get(match[1])
    if not p:continue
    gt,_=labels(p)
    boxes=[b for b,k,_ in gt if k==code and min(b[2]-b[0],b[3]-b[1])>=16]
    if not boxes:continue
    raw=p.with_suffix('.jpg').read_bytes();sha=h(raw)
    if sha in seen:continue
    seen.add(sha)
    a=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
    l,t,r,u=map(round,boxes[0])
    if not(0<=l<r<=a.shape[1] and 0<=t<u<=a.shape[0]):continue
    vote=strong(a[t:u,l:r],cc)
    out.append((cc,code,vote));counts[cc,code]+=1
    if counts[cc,code]>=(10 if code=='Warning_Child' else 3):break
  print(cc,counts,flush=True)
 with open('v5/new-child.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['国家','原类别','样本框数','儿童模板命中'])
  for (cc,k),n in counts.items():w.writerow([cc,k,n,sum(v for c,t,v in out if c==cc and t==k)])
if __name__=='__main__':check()
