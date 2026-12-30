from pathlib import Path
import sqlite3,sys,json,os,time,statistics
import numpy as np
D=Path(__file__).resolve().parent;root=D.parents[1]
sys.path.insert(0,'/opt/ue5_synth/tools')
import country_reuse as reader,visual_sq8 as sq
import cv2
cv2.setNumThreads(1)
def run():
 assert 'ro' in __import__('subprocess').check_output(['findmnt','-T','/mnt/logs_new','-no','VFS-OPTIONS'],text=True).strip().split(',')
 out={}
 def emit(k,vals):
  out[k]=[round(float(x),3) for x in np.percentile(np.array(vals),[50,95])]
  print(k,out[k])
 for cc in ['AT','RO']:
  p=root/'db'/(cc+'.sqlite')
  t=time.monotonic();db=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)
  c=sq.get(db);n=db.execute('select max(id) from frames').fetchone()[0]
  out[cc+'open_ms']=round((time.monotonic()-t)*1000,3)
  rng=np.random.default_rng(3012)
  paths=[];durs=[];decs=[];dots=[];pipeline=[];refs=[]
  for j in range(16):
   start=int(rng.integers(1,n-650))
   names=[r[0] for r in db.execute('select path from frames where id>=? and vector is not null order by id limit 256',(start,))]
   sql="select path,stamp,vector from frames where vector is not null and path in ("+','.join('?'*len(names))+")"
   t=time.monotonic();r=db.execute(sql,names).fetchall()
   durs.append((time.monotonic()-t)*1000)
   t=time.monotonic();z=c.unpack(np.frombuffer(b''.join(v for a,b,v in r),'u1').reshape(-1,1152))
   decs.append((time.monotonic()-t)*1000)
   q=z[0]
   t=time.monotonic();ids=np.argsort(-(z@q));dots.append((time.monotonic()-t)*1000)
   refs.append(r[0]);paths.append(names)
  for g in paths[:4]:
   t=time.monotonic();hits=reader.lookup(g)
   if len(hits)!=len(g):raise ValueError(len(hits))
   np.argsort(-(np.stack(list(hits.values()))@q))
   pipeline.append((time.monotonic()-t)*1000);time.sleep(.15)
  for k,v in zip(['db','decode','rank','path_pipeline'],[durs,decs,dots,pipeline]):emit(cc+'_'+k,v)
  start=time.monotonic();cur=db.execute('select vector from frames where vector is not null');count=0;best=[]
  while True:
   rr=cur.fetchmany(2048)
   if not rr:break
   a=c.unpack(np.frombuffer(b''.join(r[0] for r in rr),'u1').reshape(-1,1152))
   best.append(np.sort(a@q)[-100:]);count+=len(rr)
  np.sort(np.hstack(best))[-100:]
  out[cc+'_batch']=[count,round(time.monotonic()-start,3)]
  print(cc,'batch',out[cc+'_batch'])
  raw=[];jpg=[]
  for path,st,b in refs:
   if not path.startswith('/mnt/logs_new/') or not path.lower().endswith('.jpg'):continue
   t=time.monotonic()
   with open(path,'rb') as f:data=f.read()
   raw.append((time.monotonic()-t)*1000)
   t=time.monotonic();im=cv2.imdecode(np.frombuffer(data,'u1'),1);assert im is not None
   jpg.append((time.monotonic()-t)*1000);time.sleep(.12)
  emit(cc+'_smb',raw);emit(cc+'_jpg',jpg)
  out[cc+'_media_n']=len(raw)
  db.close()
 (D/'reports/perf.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':run()
