from prepare import *
import subprocess,tempfile
sdk=D/'scene/tools'
panel=live/'dashboard/scene_panel.json'
tools=live/'tools'
frame=tools/'frame_cached_worker.py'
module=tools/'country_reuse.py'
def swap(src,dst):
 assert not dst.is_symlink() and dst.parent.resolve()==dst.parent
 assert subprocess.check_output(['findmnt','-T',str(dst.parent),'-no','FSTYPE']).strip()==b'ext4'
 t=dst.with_name('.'+dst.name+'.new-country-v1')
 with t.open('xb') as f:
  f.write(src.read_bytes());f.flush();os.fsync(f.fileno())
 os.chmod(t,0o644)
 assert sha(t)==sha(src)
 t.replace(dst)
def publish():
 assert sha(panel)==sha(D/'previous.json') and sha(frame)==sha(D/'frame_cached_worker.old')
 assert not module.exists()
 cfg=json.loads((D/'candidate.json').read_bytes())
 for name,v in cfg['files'].items():
  assert sha(sdk/name)==v,name
 assert cfg['release']==str(D/'scene')
 swap(sdk/module.name,module)
 try:
  swap(D/frame.name,frame)
  swap(D/'candidate.json',panel)
 except Exception:
  if sha(frame)==sha(D/frame.name):swap(D/'frame_cached_worker.old',frame)
  raise
 print('published',cfg['release'],sha(panel),sha(frame))
def rollback():
 assert sha(panel)==sha(D/'candidate.json') and sha(frame)==sha(D/frame.name)
 swap(D/'previous.json',panel)
 swap(D/'frame_cached_worker.old',frame)
if __name__=='__main__':
 if sys.argv[1:]==['publish']:publish()
 elif sys.argv[1:]==['rollback']:rollback()
 else:raise ValueError('argument')
