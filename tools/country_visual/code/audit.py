from shared import *
from collections import Counter
import numpy as np
def audit():
 guard()
 for cc in countries():
  with contextlib.closing(connect(cc)) as db:
   assert db.execute("pragma quick_check").fetchone()[0]=='ok'
   assert not db.execute("select 1 from frames where path not like '/mnt/logs_new/%' or path like '%/../%' or (vector is not null and (length(vector) not in (1152,1153) or sha is null or stamp is null)) limit 1").fetchone()
   assert not db.execute('select 1 from origins o left join frames f on f.id=o.frame where f.id is null limit 1').fetchone()
   samples=db.execute('select path,sha,stamp,vector from frames where vector is not null order by id limit 32').fetchall()
   if not samples:continue
   for path,h,st,b in samples:
    assert stamp(path)==st and len(h)==64 and abs(float(np.linalg.norm(np.frombuffer(b,dtype='<f2').astype('f')))-1)<.002
   msg(cc,len(samples),'versions and vectors OK')
   for job, in db.execute("select distinct job from origins"):
    file=Path('/data/avsynth/state/frame_screen')/job/'resume.sqlite3'
    if not file.exists():continue
    with contextlib.closing(sqlite3.connect(file.as_uri()+'?mode=ro&immutable=1',uri=True)) as checkpoint:
     tokens=set(r[0] for r in checkpoint.execute('select token from frames'))
    n=0;hits=0
    for path,st in db.execute("select path,stamp from frames join origins on id=frame where job=? and vector is not null order by id limit 32",(job,)):
     token=hashlib.sha256(os.fsencode(path)+b'\0'+(b'' if sf.is_reference(path) else st.encode())).digest()
     hits+=int(token in tokens);n+=1
    msg(cc,'checkpoint intersection',hits,n)
 msg('integrity complete')
if __name__=='__main__':audit()
