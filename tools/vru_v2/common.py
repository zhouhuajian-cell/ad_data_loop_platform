from pathlib import Path
import json,hashlib,sys,os,time,contextlib,re,collections
import numpy as np
P=Path('private')
PREV=Path('/data/avsynth/experiments/obstacle-heads-20261230')
OLD=PREV/'versions/d4ddb0a5806192f8'
sys.path.insert(0,'/data/avsynth/state/visual-country-v1/code')
from shared import connect,checkpath,sf,stamp,VER
classes=['pedestrian','rider','motorcycle']
def read(p):return json.loads(Path(p).read_bytes())
def sha(x):return hashlib.sha256(x).hexdigest()
def hashfile(p):return sha(Path(p).read_bytes())
def dump(p,obj):
 raw=json.dumps(obj,sort_keys=True,allow_nan=False,ensure_ascii=False).encode()
 if p.exists():
  if p.read_bytes()!=raw:raise ValueError('snapshot changed: '+str(p))
 else:
  with p.open('xb') as f:f.write(raw)
def group(seg):
 prefix,k=seg.rsplit('_',1)
 return prefix+'_'+str(int(k)//3)
def previous():
 assert hashfile(OLD/'weights.npy')=='b4a0f231f228ee58c2b9fca7d28311f1e8b648eaaee1dc3bfc444b33457aa688'
 assert read(OLD/'model.json')['manifest']['encoder']==VER
 return np.load(OLD/'weights.npy')[:3,2]
def priorrows():
 return read(PREV/'private/samples.json')['rows']+read(PREV/'private/extra.json')
def get_day(p):
 return re.search(r'/Europe/[A-Z]{2}/(\d{8})',p)[1]
def partition(p):
 if not p.startswith('/mnt/logs_new/018_LYNK01-001/overseas/Europe/') or '无用' in p or '8m' in p.lower() or '2m' not in p.lower():return ''
 day=get_day(p)
 if day=='20260903':return 'test03'
 if day=='20260905':return 'test05'
 if day=='20260904':return 'dev' if '_0904_2_' in p else 'train'
 if day=='20260902' or day=='20260916':return 'train'
 return ''
def norm(x):return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-10)
def restore(part):
 z=np.load(P/(part+'.npz'))
 return read(P/(part+'.json')),z['x'],z['s']
