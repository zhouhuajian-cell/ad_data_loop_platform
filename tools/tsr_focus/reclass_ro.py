import sys,json,cv2,torch,hashlib,sqlite3,time,os
import numpy as np
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from classify35 import Head,encode
from scan_all import idle
from transformers import AutoModel
JOB='3511ea6c2dee49b592447f3f630197f4'
src=Path('/data/avsynth/state/frame_screen')/JOB
out=Path('RO-'+JOB)
out.mkdir(exist_ok=True)
def token(r):
 return r['sha256']+':'+hashlib.sha256(json.dumps([h['box'] for h in r['hits']],separators=(',',':')).encode()).hexdigest()
def load(i):
 row=rows[i];path=Path(row['path'])
 assert str(path.resolve()).startswith('/mnt/logs_new/')
 for retry in range(3):
  try:
   raw=path.read_bytes()
   assert hashlib.sha256(raw).hexdigest()==row['sha256']
   im=cv2.imdecode(np.frombuffer(raw,np.uint8),1)
   assert im.shape[:2]==(row['height'],row['width'])
   break
  except Exception:
   if retry==2:raise
   time.sleep(.5)
 crops=[]
 for hit in row['hits']:
  x,y,r,b=hit['box'];dx=.12*(r-x);dy=.12*(b-y)
  crops.append(im[max(0,int(y-dy)):int(np.ceil(b+dy)),max(0,int(x-dx)):int(np.ceil(r+dx))].copy())
 return crops
if __name__=='__main__':
 assert idle()
 cv2.setNumThreads(1);torch.set_num_threads(2);torch.cuda.set_per_process_memory_fraction(.25)
 rows=json.loads((src/'rows.json').read_bytes())
 db=sqlite3.connect((src/'fine35-2.sqlite3').as_uri()+'?mode=ro&immutable=1',uri=True)
 preds=dict(db.execute('select id,result from predictions'));db.close()
 assert all(token(r) in preds for r in rows)
 print('ready',len(rows),len(preds),flush=True)
 net=AutoModel.from_pretrained('/opt/ue5_releases/ae5cc6c-1797910931064/models',local_files_only=True).eval().cuda()
 head=Head('.')
 with ThreadPoolExecutor(5) as pool:
  for start in range(0,len(rows),32):
   path=out/(str(start)+'.json')
   if path.exists():continue
   if start%128==0:
    print(time.strftime('%T'),start,flush=True)
    if not idle():raise SystemExit('yield')
   keys=[];tiles=[];old=[];scores=[]
   rr=range(start,min(start+32,len(rows)))
   for i,imgs in zip(rr,pool.map(load,rr)):
    prior=json.loads(preds[token(rows[i])]);assert len(prior)==len(imgs)
    for j,(crop,p) in enumerate(zip(imgs,prior)):
     assert p['fine_model']=='rc16sem-lite-v3'
     keys.append([i,j]);tiles.append(crop);old.append(p['fine_code']);scores.append(p['fine_conf'])
   X=np.vstack([encode(tiles[j:j+32],net,'cuda') for j in range(0,len(tiles),32)])
   new=head.infer(X,np.array(old),tiles)
   result=[]
   for key,c,o,conf,p in zip(keys,tiles,old,scores,new):
    i,j=key
    if min(c.shape[:2])<11 and p['code']!=o:
     p.update(code=o,semantic=o,source='tiny_keep',review=True)
    result.append([i,j,o,conf,p])
   tmp=path.with_suffix('.tmp')
   np.savez_compressed(out/(str(start)+'.npz'),X=X,images=np.stack([cv2.resize(c,(80,80)) for c in tiles]))
   tmp.write_text(json.dumps(result,ensure_ascii=False));tmp.replace(path)
   time.sleep(.04)
 print('done')
