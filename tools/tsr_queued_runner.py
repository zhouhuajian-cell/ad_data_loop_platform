#!/usr/bin/env python3
import fcntl,json,os,runpy,sys,traceback
# Respect explicit overrides. The panel's isolated XDG cache has no model weights.
if os.path.isdir("/root/.cache/huggingface/hub/models--openai--clip-vit-large-patch14"):
    os.environ.setdefault("HF_HOME","/root/.cache/huggingface")
    os.environ.setdefault("HF_HUB_CACHE",os.path.join(os.environ["HF_HOME"],"hub"))
from task_provenance import verify_source_files
import tsr_stop
with open(sys.argv[1],encoding='utf8') as f: cfg=json.load(f)
os.environ['HF_HUB_OFFLINE']='1';os.environ['TRANSFORMERS_OFFLINE']='1'
# Local model, no Hub access. All outputs are in the local render directory.
progress=cfg['progress']
with open('/data/render_hybrid/.objtask.lock','w') as lock:
 print('waiting for render queue',flush=True)
 try:
  tsr_stop.wait_for_slot(lock, cfg['out'], lambda fd: fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB))
 except SystemExit:
  tsr_stop.mark_stopped(progress)
  raise
 print('render started',flush=True)
 # Prevent global incremental index from suppressing this explicit test clip.
 sys.modules['walk_index']=None
 # Optional helpers are absent on this deployment. The renderer already falls
 # back to fixed grow; SD refinement is not enabled for these tasks.
 import importlib.util,types
 if importlib.util.find_spec('fix_grow') is None:
  m=types.ModuleType('fix_grow');m.grow_for_frame=lambda image,bbox,fallback=1.12:fallback;sys.modules['fix_grow']=m
 if importlib.util.find_spec('sd_refine') is None:
  m=types.ModuleType('sd_refine')
  def unavailable(*args,**kwargs):raise RuntimeError('optional SD refinement is unavailable')
  m.refine=unavailable;m.make_sign_mask=unavailable;m.strength_for_size=unavailable;sys.modules['sd_refine']=m
 sys.argv=[os.path.join(os.path.dirname(os.path.abspath(__file__)),'batch_walk.py'),'--images',cfg['images'],
   '--country',cfg['country'],'--out',cfg['out'],'--limit', str(int(cfg.get('limit') or 0)),
   '--min-sign',str(cfg.get('min_sign') or 16),'--conf',str(cfg.get('conf') or .15),'--signs-dir',cfg['signs_dir'],
   '--jobs-progress',progress,'--vary-class']
 if cfg.get('quotas'):sys.argv+=['--quotas',json.dumps(cfg['quotas'])]
 if cfg.get('image_manifest'):sys.argv+=['--image-manifest',cfg['image_manifest']]
 if cfg.get('pin_class'):sys.argv+=['--pin-class',cfg['pin_class']]
 if cfg.get('pin_material'):sys.argv+=['--pin-material',cfg['pin_material']]
 if cfg.get('gate4',True):sys.argv+=['--gate4']
 # VLM-SHAPE-RUNNER: 用 Qwen2-VL 判定原牌形状，并按素材语义筛选（形状/底色/单牌）
 if cfg.get('vlm_shape', True):
  sys.argv+=['--vlm-shape','--asset-semantic']
  if cfg.get('shape_cache'):
   sys.argv+=['--shape-cache',cfg['shape_cache']]
 try:
  verify_source_files(cfg['out'])
  tsr_stop.checkpoint(cfg['out'])
  from perception_engine import prepare_task
  prepare_task(cfg['out'])
  tsr_stop.checkpoint(cfg['out'])
  os.environ['TSR_COOPERATIVE_OUT'] = cfg['out']
  runpy.run_path(sys.argv[0],run_name='__main__')
 except SystemExit as e:
  if e.code not in (None,0) and not (cfg.get("quotas") and os.path.isfile(os.path.join(cfg["out"],"distribution_stats.json"))):
   with open(progress,'w') as f:json.dump({'phase':'failed','done':0,'total':cfg['frames'],'error':'batch_walk exit '+str(e.code)},f)
  raise
 except Exception as e:
  traceback.print_exc()
  with open(progress,'w') as f:json.dump({'phase':'failed','done':0,'total':cfg['frames'],'error':str(e)},f)
  raise
 finally:
  try:
   verify_source_files(cfg['out'])
  except (OSError, ValueError) as e:
   with open(progress,'w',encoding='utf8') as f:json.dump({'phase':'failed','done':0,'total':cfg['frames'],'error':str(e)},f,ensure_ascii=False)
   raise
  try:
   if tsr_stop.decision(cfg['out']) == 'stop':
    tsr_stop.mark_stopped(progress)
    raise SystemExit(0)
   import clip_flow
   _ph=json.load(open(progress,encoding='utf-8')).get('phase')
   _job=os.path.basename(cfg['out'])
   if _job.startswith('walk_'): _job=_job[5:]
   clip_flow.record_simulation(cfg.get('pool_id'),_job,'tsr',
                               'done' if _ph=='done' else 'failed' if _ph=='failed' else 'unverified',cfg['out'])
  except Exception as e:
   print("Clip traceback registration failed:",str(e),flush=True)
