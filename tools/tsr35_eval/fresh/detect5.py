from pathlib import Path
import os,sys,json,hashlib,time,io
import numpy as np
from PIL import Image
M=Path('/data/models/tsr_sign_global/runs')
sys.path[:0]=[str(M/p) for p in ('rc10_1228/src','tsr-recovery-rc8-20261227/pkg01','tsr-single-rc9-20261227/src','v4-rc5-20261227','v4-rc3-20261226/rc4','v4-rc3-20261226','tsr-first-stage-20261227','v3-ro-20261226')]
from tsr_rc8_forward import infer
from tsr_rc8_eval import attach,select
from tsr_rc8_features import encoder
from tsr_rc8_face import checked_heads
from ultralytics import YOLO
import torch,cv2
torch.set_num_threads(2);cv2.setNumThreads(1)
assert not torch.cuda.is_available()
m=M/'rc10_1228';base=m/'serial1/rc10m';weight=base/'fit/fit/weights/best.pt'
identity=hashlib.sha256(weight.read_bytes()).hexdigest()
assert identity=='4178ea42ca6b7bb0a6ccbf054671657936e05f974269181a368fe3f059c81bb7'
state=json.load(open(base/'policy/policy.json'));params=dict(state['choice']['params'],cut=.001)
heads=checked_heads(m/'heads1',state['face'])
net=YOLO(str(weight)); enc=encoder('cpu')
Path('det').mkdir(exist_ok=True)
def process(r):
 dst=Path('det')/(r['sha']+'.json')
 if dst.exists():return
 raw=(Path('images')/(r['sha']+'.jpg')).read_bytes()
 assert hashlib.sha256(raw).hexdigest()==r['sha']
 image=np.asarray(Image.open(io.BytesIO(raw)).convert('RGB'))[:,:,::-1].copy()
 torch.set_num_threads(2);z=infer(net,image,1536,'cpu','tiles')
 z.update(single_front=True,sha=r['sha'])
 hits=attach([(image,z)],enc,heads)[0]['hits']
 boxes=select(hits,params,identity)
 small=[dict(box=x['box'],q=x['score'],views=x['scores'],face=x['face_score']) for x in boxes]
 dst.with_suffix('.part').write_text(json.dumps(small))
 dst.with_suffix('.part').replace(dst)
with torch.inference_mode():
 start=time.monotonic()
 for i,r in enumerate(json.load(open(sys.argv[1]))):
  process(r)
  if i%10==0:print(i+1,round(time.monotonic()-start,1),flush=True)
 print('done',i+1,flush=True)
