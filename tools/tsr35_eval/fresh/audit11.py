from train6 import *
import cv2,hashlib
cv2.setNumThreads(1)
hist=list(map(json.loads,open('panel.jsonl')))+read('de.json')+sum([read(k+'/test.json') for k in ['real35','r2','v5','v6','v7','v9','v10']],[])
rows=read('v11/test.json');sha={r['sha'] for r in hist}
assert not sha&{r['sha'] for r in rows}
def time(r):
 try:return float(Path(r['source']).stem)
 except:return -1
s=[time(r) for r in hist]
nearest=[]
for r in rows:
 assert hashlib.sha256(Path('v11/images/'+r['sha']+'.jpg').read_bytes()).hexdigest()==r['sha']
 nearest.append(min(abs(time(r)-v) for v in s))
 s.append(time(r))
print('time gap',min(nearest),'images',len(rows),'groups',sum(r['shared'] for r in rows))
allpix=[]
for d in ['v5','v6','v7','v9','v10','v11']:
 for r in read(d+'/test.json'):
  a=cv2.imread(d+'/images/'+r['sha']+'.jpg',cv2.IMREAD_REDUCED_GRAYSCALE_8)
  b=cv2.resize(a,(33,18))
  v=b[:,1:]>b[:,:-1]
  if d=='v11':print('distance',min(np.count_nonzero(u!=v) for u in allpix))
  allpix.append(v)
