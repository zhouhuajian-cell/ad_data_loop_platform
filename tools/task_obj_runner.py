import fcntl,sys,subprocess,os
from task_provenance import verify_source_files, record_integrity_failure
from production_perception import prepare_task
import json
with open(sys.argv[1],encoding='utf8') as f: cfg=json.load(f)
with open('/data/render_hybrid/.objtask.lock','w') as lock:
 print('waiting for render queue',flush=True)
 fcntl.flock(lock,fcntl.LOCK_EX)
 print('render started',flush=True)
 try:
  verify_source_files(cfg['out'])
  prepare_task(cfg['out'])
  r=subprocess.run(['/opt/ad_mining/venv/bin/python','-u','/opt/ue5_synth/tools/render_obj_task.py','--config',sys.argv[1]],env=os.environ)
  verify_source_files(cfg['out'])
 except (OSError,ValueError) as exc:
  record_integrity_failure(cfg['out'],exc)
  print(str(exc),flush=True)
  sys.exit(1)
 sys.exit(r.returncode)
