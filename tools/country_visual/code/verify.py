from visual_routes import *
from shared import connect,ROOT
from search import rank
import numpy as np
from follow import sample
assert list(sample([['highway',100,10],['urban',100,34],['uncertain',100,33]]))[-1][0]==298
assert len(list(sample([['highway',100,10]])))==10
class Spy:
 def match(self,images):
  assert all(i.mode=='RGB' for i in images)
  self.n=len(images)
  return [[] for i in images]
for cc in ['RO','AT']:
 db=connect(cc)
 row=db.execute('select path,vector from frames where vector is not null order by id limit 1').fetchone()
 q=np.frombuffer(row[1],dtype='<f2')
 def get(mode):
  result=next(rank(db,q,2,mode=='clip'))
  result.update(country=cc,query='行人',mode=mode,model=VER)
  assert result['candidates'][0]['path']==row[0]
  return result
 obj=get('object')
 spy=Spy()
 assert len(list(object_hits(obj,spy)))==spy.n==2
 obj['candidates'][0]['version']='bad'
 try:list(object_hits(obj,spy));raise AssertionError('stale')
 except ValueError:pass
 result=get('clip')
 rows=list(clip_rows(result))
 import scene_mining
 item=scene_mining._unpack(rows[0]['payload'])
 times=item['frame_timestamps']
 assert len(times)>1 and all(0<b-a<=2 for a,b in zip(times,times[1:]))
 class Scene:
  identity='dry-run-no-model'
  def objects(self,images):return [[] for _ in images]
  def contrast(self,images,phrases):return [[0.]*len(phrases) for _ in images]
 result['query']='有行人'
 counts=collections.Counter()
 tests=list(clip_hits(result,Scene(),(set(),set(),set()),counts))
 print('Clip',len(tests),counts)
 assert tests
 print(cc,result['indexed'],result['registered'],len(rows),len(times))
print('OK')