from shared import *
os.environ['HF_HOME']=str(MODEL.parents[3])
import numpy as np,io,collections
from PIL import Image
import scene_adapter
config=Path('/opt/ue5_synth/dashboard/scene_panel.json')
@contextlib.contextmanager
def client():
 cfg=json.loads(config.read_bytes())
 registry=Path(cfg['registry'])
 if sha(registry)!=cfg['pin']:raise RuntimeError('hub manifest drift')
 spec=json.loads(registry.read_bytes())['profiles']['production']
 with scene_adapter._client_process(spec,'production',cfg['pin']) as api:
  if not api.capabilities.get('vectors'):raise RuntimeError('no vector capability')
  yield api
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pixels(data):
 with Image.open(io.BytesIO(data)) as im:
  return np.asarray(im.convert('RGB').resize((384,384),Image.Resampling.BICUBIC))
def vector(api,views):
 a=np.asarray(api.vectors(views),np.float32)
 if a.shape!=(len(views),1152) or not np.isfinite(a).all() or np.max(np.abs(np.linalg.norm(a,axis=1)-1))>.005:raise ValueError('invalid visual embedding')
 return a
def calibration(api):
 scores=[]
 for cc in ('AT','RO'):
  with contextlib.closing(connect(cc)) as db:
   rows=db.execute('select path,sha,vector from frames where vector is not null order by id limit 6').fetchall()
  for j in range(0,len(rows),2):
   x=rows[j:j+2];views=[]
   for p,h,b in x:
    raw=sf.read_bytes(checkpath(p))
    assert hashlib.sha256(raw).hexdigest()==h
    views.append(pixels(raw))
   start=time.monotonic()
   z=vector(api,views)
   old=np.stack([np.frombuffer(b,dtype='<f2').astype('f') for _,_,b in x])
   sims=(z*old).sum(1)/np.linalg.norm(old,axis=1)/np.linalg.norm(z,axis=1)
   msg(cc,'cosines',sims.tolist(),'rpc_s',round(time.monotonic()-start,3))
   scores.extend(sims.tolist());time.sleep(.35)
 assert len(scores)==12 and min(scores)>=.995
 info=dict(encoder=api.capabilities['vectors'],identity=api.identity,version=VER,minimum=min(scores),n=len(scores))
 dst=ROOT/'hub.json'
 if dst.exists():assert json.loads(dst.read_bytes())['encoder']==info['encoder']
 else:dst.write_text(json.dumps(info))
 msg('PASS',info)
if __name__=='__main__':
 guard()
 with client() as api:calibration(api)
