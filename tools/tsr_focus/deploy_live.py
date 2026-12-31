from stage_live import *
import time,subprocess,fcntl,urllib.request,sqlite3,contextlib
rollback='rollback' in sys.argv
version='semantic35-1.0.0-rc.2'
def command(*args):return subprocess.check_output(args,text=True).strip()
def idle():
 since=float(Path('/var/lib/ue5-rc16/since').read_text())
 for path in D.parent.glob('*/status.json'):
  s=json.loads(path.read_bytes())
  if s.get('config',{}).get('tsr_route') and s['created']>=since and not (path.parent/DB).exists():
   if s['state'] in ('review','ready','running','queued','packing'):raise RuntimeError('pending task')
def swap(src,dst):
 temp=dst.with_name('.'+dst.name+'.rc2-switch')
 assert not temp.exists() and not dst.is_symlink()
 with temp.open('xb') as f:
  f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
 temp.chmod(dst.stat().st_mode&0o777)
 assert sha(temp)==sha(src)
 temp.replace(dst)
def active():
 return command('systemctl','is-active','ue5-rc16')=='active'
def verify(v):
 for page in (1,529):
  with urllib.request.urlopen('http://localhost:8010/api/frame-screen?id='+JOB+'&sort=score_desc&page='+str(page),timeout=30) as r:
   job=json.load(r)['job']
   assert job['fine35']['version']==v and job['fine35']['completed'] and job['filtered']==7932
   assert job['fine35']['boxes']==20289
   print(page,job['fine35'],{k:job['label_counts'].get(k) for k in ['Ban_Stop','Warning_Child','Warning_ConstructionSign']})
def main():
 assert Path.cwd()==R
 for p in (D,T,R):
  assert p.resolve()==p and command('findmnt','-T',str(p),'-no','FSTYPE')=='ext4'
 for file,digest in json.loads((R/'manifest.json').read_bytes()).items():assert sha(R/file)==digest
 assert sha(R/'candidate.db')=='e8fb11122c3c65aa9e6ca7206325d3fb70099ce50e60514ee64f034ec1ee6393'
 assert sha(R/'candidate.py')=='6adc622973be5adb517437261c19fe1c75316433b298a1720d683a2369ee8d9b'
 assert sha(R/'before.py')=='6a1bc37504b83650e9fea18517f4edc007ce7b8693ff1add0f49de0e93a8dd59'
 assert sha(R/'before.db')=='76610007aa19a2ecbef4d595fc7f248ed311e8bc3c9960a46797df005ae86a9d'
 old,new=('candidate','before') if rollback else ('before','candidate')
 assert sha(runner)==sha(R/(old+'.py')) and active()
 assert sha(T/'tsr_sem_rc16.py')=='a125d30ef4637d4378c220a837afb9992883dbb10baf39e6d2337ac4033e4c3f'
 others={p:sha(p) for p in D.parent.glob('*/'+DB) if p.parent!=D}
 idle()
 fd=os.open(D,os.O_DIRECTORY|os.O_RDONLY)
 with (D/'review.lock').open('a') as lock:
  fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
  fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
  assert sha(D/DB)==sha(R/(old+'.db')) and sha(D/'approved.json')==sha(R/'before-approved.json')
  assert sha(D/'rows.json')=='dec11ad2497415293f5f35499b874286168f0239042b6a034c5f0d051b50333e'
  assert not any((D/n).exists() for n in ['tsr-human.sqlite3','review-corrections-v1.json','face-review.json','excluded.json',DB+'-wal',DB+'-journal'])
  assert json.loads((D/'status.json').read_bytes())['state']=='review'
  idle()
  try:
   swap(R/(new+'.py'),runner)
   command('systemctl','restart','ue5-rc16')
   time.sleep(5)
   assert active()
   swap(R/(new+'.db'),D/DB)
   os.fsync(fd)
   verify('rc16sem-lite-v3' if rollback else version)
   assert active()
   assert all(sha(p)==v for p,v in others.items())
   print('other databases unchanged',len(others))
  except BaseException:
   if sha(D/DB)==sha(R/(new+'.db')):swap(R/(old+'.db'),D/DB)
   if sha(runner)==sha(R/(new+'.py')):swap(R/(old+'.py'),runner)
   command('systemctl','restart','ue5-rc16')
   raise
 os.close(fd)
if __name__=='__main__':main()
