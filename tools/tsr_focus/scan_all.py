from pathlib import Path
import os,json,hashlib,sys,time,urllib.request,concurrent.futures,collections
import torch,cv2,numpy as np
from ultralytics import YOLO
root=Path('/mnt/to_label_new/05_tlts/overseas_tsr/20261231_overseas_tsr_pre-label_7898')
def idle():
 try:
  with urllib.request.urlopen('http://localhost:8010/api/tasks/summary',timeout=5) as r:
   return not any(t['state'] in ('running','queued','packing') for t in json.load(r)['unified_tasks'])
 except Exception:return False
def read(p):
 try:
  if p.is_symlink() or root not in p.resolve().parents:return None
  b=p.read_bytes();h=hashlib.sha256(b).hexdigest()
  return (p,h,None if h in known else cv2.imdecode(np.frombuffer(b,np.uint8),1))
 except OSError:return None
def run():
 global known
 torch.cuda.set_per_process_memory_fraction(.24)
 torch.set_num_threads(2);cv2.setNumThreads(1)
 known={json.load(open(p))['sha']:p.stem for p in Path('crop').glob('*.json')}
 groups={}
 for p in root.rglob('*'):
  if p.suffix.lower() not in ('.jpg','.jpeg','.png') or '判废' in p.parts:continue
  groups.setdefault(p.relative_to(root).parts[0],[]).append(p)
 groups={k:sorted(v,key=lambda p:hashlib.sha256(p.name.encode()).digest()) for k,v in groups.items()}
 paths=[v[i] for i in range(max(map(len,groups.values()))) for v in groups.values() if i<len(v)]
 print('planned',len(paths),{k:len(v) for k,v in groups.items()})
 manifest=Path('inventory.local')
 done=json.loads(manifest.read_bytes()) if manifest.exists() else {}
 snapshot={str(p.relative_to(root)) for p in paths}
 done={f:v for f,v in done.items() if f in snapshot}
 paths=[p for p in paths if str(p.relative_to(root)) not in done]
 if not idle():raise SystemExit('busy')
 model=YOLO('/data/models/tsr_sign_global/runs/rc10_1228/serial1/rc10m/fit/fit/weights/best.pt')
 with concurrent.futures.ThreadPoolExecutor(4) as pool:
  for i in range(0,len(paths),12):
   if i%120==0:
    print(time.strftime('%T'),i,len(done),len(known))
    if not idle():raise SystemExit('yield')
   samples=[a for a in pool.map(read,paths[i:i+12]) if a]
   for offset in range(0,len(samples),4):
    batch=[a for a in samples[offset:offset+4] if a[1] not in known and a[2] is not None]
    if not batch:continue
    det=model.predict([a[2] for a in batch],imgsz=960,conf=.22,device=0,verbose=False,max_det=12)
    for (p,h,im),res in zip(batch,det):
     key='all_'+h
     boxes=res.boxes.data.tolist()
     for j,(x,y,r,b,pr,c) in enumerate(boxes):
      pad=int(max(r-x,b-y)*.12)
      crop=im[max(0,int(y)-pad):int(b)+pad,max(0,int(x)-pad):int(r)+pad]
      if min(crop.shape[:2])>=11:cv2.imwrite('crop/'+key+'_'+str(j)+'.png',crop)
     Path('crop',key+'.json').write_text(json.dumps(dict(file=str(p.relative_to(root)),sha=h,shape=im.shape,boxes=boxes)))
     known[h]=key
    time.sleep(.04)
   for p,h,im in samples:
    if h in known:done[str(p.relative_to(root))]=known[h]
   if i%120==0 or i+12>=len(paths):
    tmp=manifest.with_suffix('.tmp');tmp.write_text(json.dumps(done,ensure_ascii=False));tmp.replace(manifest)
 tmp=manifest.with_suffix('.tmp');tmp.write_text(json.dumps(done,ensure_ascii=False));tmp.replace(manifest)
 print('done',len(done),'missing',len(snapshot-set(done)))
if __name__=='__main__':run()
