from stage3 import *
import urllib.request,subprocess,time,sqlite3,contextlib
import rc3_live
def get(path):
 with urllib.request.urlopen('http://127.0.0.1:8010/'+path,timeout=25) as r:return json.load(r)
def test():
 version=rc3_live.VERSION
 assert sha(T/'run_fine35_rc16.py')==sha(W/'candidate.py')
 assert sha(T/'tsr_sim_bridge.py')==sha(W/'bridge.py')
 cfg=json.loads((P/'configs/tsr_sem_live.json').read_bytes())
 assert cfg['classification_version']==version and cfg['active_engine']=='rc16'
 for j in [RO,ID]:
  assert sha(D/j/DB)==sha(W/j/DB)
  progress=get('static/rc16/'+j+'.json')
  assert progress['version']==version and progress['published']
  print(j,progress)
  for name in ('rows.json','status.json','approved.json'):
   assert sha(D/j/name)==sha(W/('before-'+j+'-'+name))
 tasks=get('api/tasks/summary')['unified_tasks']
 found={t['job']:t['screen']['runtime_version'] for t in tasks if t.get('screen',{}).get('tsr_active')}
 assert all(version in found[k] for k in [ID,RO])
 assert json.loads((D/AT/'status.json').read_bytes())['state']=='paused'
 print(found)
 subprocess.run(['sha256sum','-c','paused.before'],check=True)
 for _ in range(20):
  c=get('v2/data-management/catalog.json')
  live={i['job']:i['version'] for i in c['jobs']}
  if all(live.get(k)==version for k in [ID,RO]) and any(m['family']=='TSR' and m['version']==version and m['manifest']==sha(W/'manifest.json') for m in c['versions']):
   print('catalog OK',c['asof']);return
  time.sleep(1)
 raise ValueError('catalog refresh missing')
if __name__=='__main__':test()
