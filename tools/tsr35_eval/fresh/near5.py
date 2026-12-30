from core35 import *
from proposals import batches
pe='E_SIGN_PEDESTRIAN_ZONE_END'
xs=[];rows=[]
for r,t,sc,imgs,x in batches('site'):
 for b,q in r['M']:
  j=r['boxes'].index(b)
  g=max([(iou(b,a[0]),a[1]) for a in t['gt']]+[(0,'none')])
  xs.append(x[j]);rows.append([r['country'],r['sha'],g[1] if g[0]>=.5 else 'none',b])
x=np.stack(xs);np.save('v5/site.npy',x)
Path('v5/site.local').write_text(json.dumps(rows))
