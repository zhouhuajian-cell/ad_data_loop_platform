from stage3 import *
import os,fcntl,subprocess,time,sqlite3,contextlib
from contextlib import ExitStack
from rc3_live import VERSION
def unit(*args):
 return subprocess.check_output(['systemctl',*args],text=True).strip()
def local(p):
 assert p.resolve()==p
 assert subprocess.check_output(['findmnt','-T',str(p),'-no','FSTYPE'],text=True).strip()=='ext4'
def switch(src,dst):
 temp=dst.parent/('.'+dst.name+'.rc3-stage')
 assert not temp.exists() and not temp.is_symlink() and not dst.is_symlink()
 with temp.open('xb') as f:
  f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
 temp.chmod(dst.stat().st_mode&0o777)
 assert sha(temp)==sha(src)
 os.replace(temp,dst)
def dirlock(folder):
 fd=os.open(folder,os.O_RDONLY|os.O_DIRECTORY)
 try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
 except BaseException:
  os.close(fd);raise
 return fd
def worker_idle():
 assert unit('is-active','ue5-rc16')=='active'
 since=float(Path('/var/lib/ue5-rc16/since').read_text())
 for p in D.glob('*/status.json'):
  s=json.loads(p.read_bytes())
  if s['config'].get('tsr_route') and not (p.parent/DB).exists() and s['created']>=since:
   assert s['state'] not in ('review','ready','running','queued','packing'),p
def jobsafe(k):
 for n in ['approved.json','rows.json','status.json']:
  assert sha(D/k/n)==sha(W/('before-'+k+'-'+n)),(k,n)
 for n in ['tsr-human.sqlite3','face-review.json','review-corrections-v1.json','excluded.json',DB+'-wal',DB+'-journal',DB+'-shm']:
  assert not (D/k/n).exists(),n
 assert (D/k/'approved.json').read_text().strip()=='[]'
def run(rollback=False):
 assert W==Path.cwd()
 for p in [T,W,D,D/RO,D/ID,P/'configs',P/'dashboard/static/rc16']:local(p)
 assert sha(W/'candidate.py')=='b322314b2ed810411950b30a0a7d06a931843522b7d2e8df18cb041e5a248172'
 assert sha(W/'manifest.json')=='d80a6d8a4b1d7f2b3319d109463d9eddb0a092bb65e44a10c7163cb6d8887591'
 assert sha(W/'bridge.py')=='8f7a09eb55f8f638cd0c645af3c17a5cd4ebf30ce6086d53fe426920f0861a75'
 assert sha(W/'config.json')=='dd2bd8a0e56be036a561510ae68f5a1fc59c24ac7632801fda0f421b74969de7'
 paths=[(T/'tsr_sim_bridge.py',W/'before-tsr_sim_bridge.py',W/'bridge.py'),(P/'configs/tsr_sem_live.json',W/'before-tsr_sem_live.json',W/'config.json'),(T/'run_fine35_rc16.py',W/'before-run_fine35_rc16.py',W/'candidate.py')]
 assert sha(W/'render.py')=='c9d9646d82e0da8480bee25cc265613a4995c13522b6f3c349f06d2471bf3f9e'
 paths.append((T/'render_selected.py',W/'before-render_selected.py',W/'render.py'))
 from register3 import cat,report
 assert sha(W/'catalog-next.py')=='b3d6f761b65c46df76c3472e775c581e860bd645584449b35e6b58929b072152'
 local(cat.parent)
 if not rollback:report()
 paths.append((cat,W/'before-catalog.py',W/'catalog-next.py'))
 for k in [RO,ID]:
  path=P/'dashboard/static/rc16'/(k+'.json')
  n=len(json.loads((D/k/'rows.json').read_bytes()))
  if not rollback:copy(path,W/('progress-'+k+'.old'))
  with contextlib.closing(sqlite3.connect((W/k/DB).as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
   meta={a:json.loads(b) for a,b in db.execute('select name,value from metadata')}
   assert meta['binding']['job']==k and meta['binding']['version']==VERSION
   assert meta['progress']['completed'] and db.execute('select count(*) from predictions').fetchone()[0]==n
  report=W/('progress-'+k+'.json')
  report.write_text(json.dumps(dict(done=n,total=n,version=VERSION,published=True)))
  paths.extend([(D/k/DB,W/('before-'+k+'-'+DB),W/k/DB),(path,W/('progress-'+k+'.old'),report)])
 if rollback:paths=[(p,b,a) for p,a,b in paths]
 worker_idle()
 with ExitStack() as stack:
  for k in [RO,ID]:
   fd=dirlock(D/k);stack.callback(os.close,fd)
   assert not (D/k/'review.lock').is_symlink()
   lock=stack.enter_context((D/k/'review.lock').open('a'))
   fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
   jobsafe(k)
  for p,a,b in paths:
   assert sha(p)==sha(a),p
  changed=[]
  try:
   for p,a,b in paths:
    switch(b,p);changed.append((p,a))
   unit('restart','ue5-rc16');time.sleep(5)
   assert unit('is-active','ue5-rc16')=='active'
   for p,a,b in paths:assert sha(p)==sha(b)
   if not rollback:
    for k in [RO,ID]:
     jobsafe(k)
     subprocess.run([sys.executable,'-B','verify3.py',k,'live'],check=True,timeout=120)
  except BaseException:
   for p,a in reversed(changed):switch(a,p)
   unit('restart','ue5-rc16')
   raise
 print('rollback' if rollback else 'published',unit('show','ue5-rc16','-p','MainPID'))
if __name__=='__main__':run('rollback' in sys.argv)
