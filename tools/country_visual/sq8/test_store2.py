from pathlib import Path
import hashlib,json,sys,sqlite3,contextlib,shutil,tempfile
D=Path(__file__).resolve().parent;R=D.parents[1]
sys.path[:0]=[str(D/'code'),str(R/'code')]
import visual_sq8 as sq,retention,shared
import numpy as np
with tempfile.TemporaryDirectory(dir=D) as td:
 t=Path(td);(t/'db').mkdir()
 (t/'versions'/sq.REV).mkdir(parents=True)
 shutil.copy(D/'sq8.cal',t/'versions'/sq.REV/'sq8.cal')
 shared.ROOT=t
 db=shared.connect('ZZ',True)
 a=np.random.default_rng(123).normal(size=sq.D)
 raw=(a/np.linalg.norm(a)).astype('<f2').tobytes()
 c=sq.get(db);code=c.encode(raw)
 assert len(code)==1153 and code[:1]==b'S'
 assert np.dot(a/np.linalg.norm(a),np.frombuffer(c.decode(code),'<f2'))>.995
 shared.add(db,'job',[('s','seg',1,'urban')])
 h='a'*64
 with db:
  db.execute("update frames set sha=?,vector=?,stamp='1'",(h,code))
 try:
  with db:db.execute('update frames set vector=?',(raw,))
  raise AssertionError('raw allowed')
 except sqlite3.IntegrityError:pass
 try:sq.training_vector(db,h);raise AssertionError()
 except ValueError:pass
 retention.refresh(db,{h:{'test'}})
 assert retention.backfill(db,None,lambda r:(1,'1',h,None,None),lambda *a:[np.frombuffer(raw,'<f2')],sq.retain)
 assert sq.training_vector(db,h)==raw
 db.close()
 with contextlib.closing(shared.connect('ZZ')) as d:
  assert d.execute('select vector from frames').fetchone()[0]==c.decode(code)
  assert sq.training_vector(d,h)==raw
  try:d.execute('delete from frames');raise AssertionError()
  except sqlite3.OperationalError:pass
 try:sq.Codec(b'bad');raise AssertionError()
 except ValueError:pass
 print('new shard, raw rejection, exact retention, read-only adapter and drift guards OK')
from importlib import import_module
sys.path.insert(0,str(D/'scene_panel/tools'))
import country_reuse as cr
for folder in (R/'db',D/'dbstage'):
 cr.ROOT=folder
 with contextlib.closing(sqlite3.connect((folder/'AT.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
  ps=[r[0] for r in db.execute('select path from frames where vector is not null order by id limit 32')]
  hits=cr.lookup(ps)
  assert len(hits)==32,len(hits)
  print(folder.name,len(hits))
