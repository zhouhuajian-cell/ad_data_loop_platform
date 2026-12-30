from pathlib import Path
import os,sys,time,tempfile,sqlite3,collections,hashlib,json
from unittest.mock import patch
from types import SimpleNamespace
D=Path('/data/avsynth/state/visual-country-v1/versions/sq8-20261231-01')
active=json.loads(Path('/opt/ue5_synth/dashboard/scene_panel.json').read_bytes())
assert Path(active['release'])==D/'scene_panel'
sys.path[:0]=[str(D/'scene_panel/tools'),'/opt/ue5_synth/tools']
assert all(hashlib.sha256((D/'scene_panel/tools'/name).read_bytes()).hexdigest()==value for name,value in active['files'].items())
import country_reuse as lib,scene_search,scene_mining,scene_indexed,scene_jobs,raw_intake
import numpy as np
import torch
db=sqlite3.connect((lib.ROOT/'AT.sqlite').as_uri()+'?mode=ro',uri=True)
rows=db.execute("select path,vector from frames where vector is not null order by id limit 72").fetchall()
paths=[r[0] for r in rows]
q=np.frombuffer(__import__("visual_sq8").get(db).decode(rows[25][1]),dtype='<f2').astype('f')[None,:]
class Ground:
 identity='test'
 def texts(self,labels):
  return q
matcher=SimpleNamespace(condition=SimpleNamespace(text=torch.tensor(q)))
st={}
out=list(lib.ordered_frames(paths,matcher,st))
assert out[0]==paths[25] and sorted(out)==sorted(paths)
assert st['country_vectors']==72
with patch.object(lib,'ROOT',D/'nonexistent'):
 assert list(lib.ordered_frames(paths,matcher,{}))==paths
with patch.object(lib,'lookup',side_effect=OSError):
 assert list(lib.ordered_frames(paths,matcher,{}))==paths
print('object rank and fallback OK')
with tempfile.TemporaryDirectory() as tmp:
 root=Path(tmp)
 con=sqlite3.connect(root/'clips.db')
 con.executescript('create table clips(id text,project,src_hash,video,active);create table detail(id,payload);create table evidence_records(id,source_hash,evidence,context,policy,confirmed);')
 for i,p in enumerate(paths):
  k='%064x'%(i+1)
  con.execute('insert into clips values(?,?,?,?,1)',(k,'test',k,p))
  con.execute('insert into detail values(?,?)',(k,scene_mining._pack(dict(frame_paths=[p],asset_clip=k))))
 con.commit();con.close()
 spec=dict(mode='indexed',country_index=1,queued_mining=True,query='有行人',project='test',cursor='',size=2)
 seen=[];metrics=collections.Counter()
 def record(root,row,*a,**kw):
  seen.append(row['video'])
 with patch.object(scene_indexed,'build',side_effect=record):
  for step in range(50):
   result=scene_search._page(root,spec,Ground(),None)
   nxt=result['next'];metrics.update(result['coverage'])
   if not nxt:break
   assert spec['cursor']<nxt and len(nxt)<=160
   spec.update(cursor=nxt,plan_id=result['plan_id'])
 print('clip',len(seen),metrics,'first',paths.index(seen[0]))
 assert sorted(seen)==sorted(paths) and not nxt and seen[0]==paths[25]
 pics=sorted(Path(paths[0]).parent.glob('*.jpg'))[:50]
 data=lib.camera_clips(pics)
 assert sum(len(x['frame_paths']) for x in data)==len(pics)
 print('camera timestamp test OK')
import frame_cached_worker as wrapper
assert Path(wrapper.__file__)==Path('/opt/ue5_synth/tools/frame_cached_worker.py')
assert hashlib.sha256(Path('/opt/ue5_synth/tools/country_reuse.py').read_bytes()).digest()==hashlib.sha256(Path(lib.__file__).read_bytes()).digest()
from types import SimpleNamespace
class History:
 def filter(self,p,stop):return iter(p)
class Matcher:
 def __init__(self):self.condition=matcher.condition
class Store:
 def __init__(self,*a):pass
 def close(self):pass
def native(*args,**kw):
 engine=screen.Matcher()
 return list(History().filter(paths,None))
screen=SimpleNamespace(Matcher=Matcher,ScanHistory=History,_screen=native,reviewed_batches=None,ROOT=D)
with patch.object(wrapper,'FrameCache',Store),wrapper.installed(screen,D/'frame_cached_worker.py'):
 for cfg,active in [(dict(mode='object',source_root='/mnt/logs_new/car'),True),(dict(mode='object',source_root='/mnt/other'),False),(dict(mode='object',source_root='/mnt/logs_new/car',tsr_route={'x':1}),False)]:
  state={'created':time.time()+3}
  got=screen._screen(None,cfg,state)
  assert (got[0]==paths[25])==active and sorted(got)==sorted(paths),state
  assert screen._screen(None,cfg,{'created':1})==paths
print('object integration, older jobs, unrelated mounts and TSR isolation OK')