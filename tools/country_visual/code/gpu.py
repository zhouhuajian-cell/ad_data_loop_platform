from hub import *
import concurrent.futures as cf

def load_one(row):
 i,path,known,rev=row
 try:
  checkpath(path)
  st=stamp(path)
  if known and re.fullmatch('[0-9a-f]{64}',known) and st==rev:
   f=ROOT/'tmp'/'pixels'/known
   if f.is_file():
    body=f.read_bytes()
    if hashlib.sha256(body[32:]).digest()==body[:32]:return i,st,known,pixels(body[32:]),rev
  raw=sf.read_bytes(path)
  if stamp(path)!=st:raise OSError('frame drift')
  return i,st,hashlib.sha256(raw).hexdigest(),pixels(raw),rev
 except (OSError,ValueError,RuntimeError) as exc:return i,str(exc)[:180]

def pending(db,newest):
 order='desc' if newest else 'asc'
 return db.execute('select id,path,sha,stamp from frames where vector is null and retry=0 order by id '+order+' limit 4').fetchall()
def run(api):
 pin=json.loads((ROOT/'hub.json').read_bytes())
 if pin['version']!=VER or pin['encoder']!=api.capabilities['vectors'] or pin['identity']!=api.identity:raise RuntimeError('recalibrate production model')
 dbs={};cycle=0;done=collections.Counter();started=time.monotonic();last=started
 with cf.ThreadPoolExecutor(2) as pool:
  while True:
   if (ROOT/'pause-vectors').exists():time.sleep(15);continue
   if cycle%30==0:guard()
   busy=False;cycle+=1
   for cc in countries():
    if cc not in dbs:dbs[cc]=connect(cc,True)
    db=dbs[cc]
    todo=pending(db,cycle%4==0)
    if not todo or cycle%60==0:
     todo=db.execute('select id,path,sha,stamp from frames where vector is null and retry>0 and retry<=? limit 4',(int(time.time()),)).fetchall() or todo
    if not todo:continue
    busy=True;items=[];batch={}
    for rec in pool.map(load_one,todo):
     if len(rec)==2:
      with db:db.execute('update frames set attempts=attempts+1,retry=?,error=? where id=?',(int(time.time())+900,rec[1],rec[0]))
      msg(cc,'deferred',rec[0],rec[1]);continue
     i,st,h,im,prev=rec
     items.append((i,st,h,prev))
     if h not in batch:
      old=db.execute('select vector from frames where sha=? and vector is not null limit 1',(h,)).fetchone()
      batch[h]=old[0] if old else im
    ids=[h for h,x in batch.items() if not isinstance(x,bytes)]
    for j in range(0,len(ids),2):
     keys=ids[j:j+2]
     before=time.monotonic()
     z=vector(api,[batch[k] for k in keys])
     elapsed=time.monotonic()-before
     for k,v in zip(keys,z):batch[k]=v.astype('<f2').tobytes()
     time.sleep(.18 if elapsed<.15 else min(3,elapsed*2))
    with db:
     for i,st,h,prev in items:
      res=db.execute('update frames set vector=?,sha=?,stamp=?,error=null,retry=0 where id=? and vector is null and stamp is ?',(batch[h],h,st,i,prev))
      done[cc]+=res.rowcount
    for h in batch:
     p=ROOT/'tmp'/'pixels'/h
     if p.is_file() and not p.is_symlink():p.unlink()
    now=time.monotonic()
    if now-last>=15 or sum(done.values())<=8:
     msg('Hub',dict(done),round(sum(done.values())/(now-started),2),'fps');last=now
   if not busy:time.sleep(8)
if __name__=='__main__':
 guard();lease=lock('encode')
 with client() as api:run(api)
