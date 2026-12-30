from anchor import *
from collections import Counter
import csv
trials={x['i']:x for x in json.load(open('trial.json'))}
counts=Counter()
with open('geometry.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow('实验号,国家,形状,素材,原渲染框IoU,贴图掩膜IoU,掩膜宽差%,掩膜高差%,掩膜中心差px,XML顶点最大差px,几何门控,图像质检,阻断原因'.split(','))
 for z in json.load(open('render.local')):
  r=trials[z['i']]
  img=cv2.imread('images/'+z['src']+'.jpg')
  out=cv2.imread('trial/'+str(z['i'])+'/readback/'+z['src']+'.jpg')
  passed,meta=qc_check(img,out,z['gt'],z['shape'])
  assert passed==r['qc']
  why=meta['reason'].split(':')[0].split(' ')[0]
  counts[why]+=1
  w.writerow([z['i'],z['cc'],z['shape'],z['cls'],z['metrics'][0],*r['alpha'][:4],r['point_max'],r['geometry_ok'],passed,meta['reason']])
print(counts.most_common(10))
