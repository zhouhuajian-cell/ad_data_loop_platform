from assess5 import *
from scan import used
from guard5 import child,CH
from pe_guard import classify,stats
from fewshot import recommend
import zipfile,io,csv
from PIL import Image
keys={'city:start':'E_SIGN_CITY_LIMIT','city:end':'E_SIGN_CITY_LIMIT_CANCEL','bicycle:start':'E_SIGN_BICYCLE_STREET_START','bicycle:end':'E_SIGN_BICYCLE_STREET_END','zone:30':'E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE','zone:30:end':'E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE_CANCEL','zone:pedestrian':'E_SIGN_PEDESTRIAN_ZONE_START','hazard:school':CH,'hazard:left_turn':'WARNING_TURNLEFT'}
ban=used()
for r in load(ROOT/'extra/source.json')['samples']:ban.update([r['sha'],r['pixel']])
for f in ('dev-labels.json','reserve-labels.json'):ban.update(r[1] for r in load(f))
for f in ('r2/test.json','real35/test.json','v5/test.json'):ban.update(r['sha'] for r in load(f))
ban.update(p.stem for p in Path('images').glob('*.jpg'))
count=Counter();meta=[];crops=[];wides=[];boxes=[]
for f in sorted(Path('/opt/datasets/tsr_more').glob('Panoramax*/val.zip')):
 cc=f.parent.name.split('_')[2].upper()
 assert 'cc-by-sa-4.0' in (f.parent/'README.md').read_text()
 with zipfile.ZipFile(f) as z:
  for n in sorted(z.namelist(),key=lambda n:hashlib.sha256(n.encode()).digest()):
   if n.endswith('/') or n.count('/')!=2:continue
   k=n.split('/')[1]
   if k not in keys or count[k]>=12:continue
   if cc=='NL' and k in ['zone:pedestrian','bicycle:end','bicycle:start','zone:30:end']:continue
   raw=z.read(n);pic=Image.open(io.BytesIO(raw)).convert('RGB')
   ids={hashlib.sha256(q).hexdigest() for q in (raw,pic.tobytes())}
   if ban&ids:continue
   ban.update(ids);count[k]+=1
   a=cv2.cvtColor(np.asarray(pic),cv2.COLOR_RGB2BGR)
   crops.append(cv2.resize(a,(64,64)));wides.append(cv2.resize(a,(88,88)));boxes.append([0,0,*pic.size]);meta.append([cc,k,keys[k]])
print(count,flush=True)
pred,sc=infer5(crops,wides,boxes,'v5/ind')
x=sc['features'];m=dict(np.load('expert3.npz'));old=dict(np.load('expert2.npz'))
hint=hints(x,old,sc);reco=recommend(x,m);tags=score_tags(x)
data=[]
for i,(cc,k,gt) in enumerate(meta):
 v=predict(pred[i],hint[i],tags[i],boxes[i],1,[],.89)[0]
 if reco[i] and pred[i][0]=='Other':v=reco[i]
 v=classify(v,stats(sc,m,i,crops[i]))
 after=CH if v=='Other' and child(sc,i,crops[i]) else v
 data.append([gt,cc,v,after])
with open('v5/independent.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['类别编码','国家','此前正确','新正确','总数'])
 for gt in keys.values():
  a=[r for r in data if r[0]==gt]
  w.writerow([gt,'/'.join(sorted({r[1] for r in a})),sum(r[2]==gt for r in a),sum(r[3]==gt for r in a),len(a)])
print('done',len(data))
