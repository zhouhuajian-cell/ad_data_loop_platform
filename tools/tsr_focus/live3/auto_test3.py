from stage3 import *
import sqlite3,tempfile
sys.path.append(str(T))
import torch,cv2,candidate,rc3_live
torch.set_num_threads(2);cv2.setNumThreads(1);torch.cuda.set_per_process_memory_fraction(.24)
state=json.load(open(D/RO/'status.json'))
det=state['config']['tsr_route']['sha256']
rows=json.load(open(D/RO/'rows.json'))[:36]
with tempfile.TemporaryDirectory(dir=W) as tmp:
 d=Path(tmp)/RO
 d.mkdir()
 (d/'status.json').write_text(json.dumps(state))
 (d/'rows.json').write_text(json.dumps(rows))
 original=candidate.predict
 calls=[]
 def fail(*args):
    calls.append(1)
    if len(calls)==34:raise candidate.InferenceError('test checkpoint')
    return original(*args)
 candidate.predict=fail
 try:candidate.run_job(d,rows,det,automatic=True)
 except candidate.InferenceError:pass
 else:raise AssertionError('expected failure')
 assert not (d/DB).exists()
 calls.clear()
 def ok(*args):
    calls.append(1)
    return original(*args)
 candidate.predict=ok
 r=candidate.run_job(d,rows,det,automatic=True)
 assert r['completed'] and len(calls)==4
 assert r['version']==rc3_live.VERSION and not list(d.glob('*.partial'))
 h=sha(d/DB)
 assert candidate.run_job(d,rows,det,automatic=True) is None and h==sha(d/DB)
 print('auto OK',r['frames'],r['boxes'],r['version'],'resumed',len(calls))
