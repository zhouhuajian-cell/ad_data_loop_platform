from shared import *
import status,signal
def launch(name):
 env=dict(os.environ,AD_VIN_DISK_CACHE='0',OMP_NUM_THREADS='5',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='5',TOKENIZERS_PARALLELISM='false',HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',CUDA_VISIBLE_DEVICES='',TMPDIR=str(ROOT/'tmp'),XDG_CACHE_HOME=str(ROOT/'tmp'))
 return subprocess.Popen([sys.executable,'-Bu',str(HERE/(name+'.py'))],env=env,cwd=ROOT)
def alive(name):
 with (ROOT/(name+'.lock')).open('a') as f:
  try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:return True
  return False
if __name__=='__main__':
 guard();lease=lock('supervisor')
 request=ROOT/'switch-sq8'
 if request.is_file():
  action=request.read_text().strip()
  assert action in ('upgrade','revert')
  token=ROOT/('switch-sq8-'+action+'.claimed')
  assert not token.exists()
  request.replace(token)
  folder=ROOT/'versions/sq8-20261231-01'
  with (folder/'reports'/(action+'.log')).open('ab') as log:
   result=subprocess.run([sys.executable,'-Bu',str(folder/'cutover.py'),action],stdout=log,stderr=log)
   if result.returncode:msg('cutover aborted, keeping active database',result.returncode)

 jobs={'encode':'gpu','follow':'follow'}
 procs={};after={};prev=None;changed={}
 while True:
  s=status.run()
  for name,script in jobs.items():
   p=procs.get(name)
   if p is not None and p.poll() is not None:
    msg(name,'exit',p.returncode);del procs[name];after[name]=time.time()+60
   if name not in procs and not alive(name) and time.time()>=after.get(name,0):
    procs[name]=launch(script);msg('started',name,procs[name].pid)
  for k in ('frames','vectors'):
   if prev is None or prev[k]!=s[k]:changed[k]=time.time()
  if s['frames']>s['vectors'] and time.time()-changed['vectors']>600:msg('ALERT: no embedding progress for 10 min')
  prev=s
  time.sleep(45)
