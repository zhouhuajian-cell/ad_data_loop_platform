from stage3 import *
import sqlite3,time,collections
import rc3_live as model
import numpy as np
model.validate()
start=time.monotonic()
rows=json.loads((D/RO/'rows.json').read_bytes())
assert sha(D/RO/DB)=='e8fb11122c3c65aa9e6ca7206325d3fb70099ce50e60514ee64f034ec1ee6393'
dest=W/RO/DB
assert not dest.exists()
tmp=W/RO/'db.tmp'
shutil.copy2(D/RO/DB,tmp)
db=sqlite3.connect(str(tmp))
db.execute('create table aux(id TEXT primary key,x blob,v blob)')
data=dict(db.execute('select id,result from predictions'))
m=np.load(E/'ro_feats.npz');X=m['X'];im=m['im']
b=json.loads(db.execute("select value from metadata where name='binding'").fetchone()[0])
assert b['version']=='semantic35-1.0.0-rc.2'
b.update(version=model.VERSION,weights_digest=sha(W/'manifest.json'))
n=0
for r in rows:
 k=model.token(r)
 prior=json.loads(data[k]);assert len(prior)==len(r['hits'])
 for a in prior:a['fine_model']=model.VERSION
 stop=n+len(prior)
 model.store(db,k,prior,X[n:stop],im[n:stop])
 db.execute('update predictions set result=? where id=?',(json.dumps(prior),k))
 n=stop
assert n==len(X)==20289
recovered=model.finish(db,rows)
progress=dict(mode='lite',errors=0,completed=True,updated=time.strftime('%F %T'),recovered=recovered,reused_features=True,elapsed_s=round(time.monotonic()-start,2))
for name,v in [('binding',b),('progress',progress)]:db.execute('update metadata set value=? where name=?',(json.dumps(v),name))
db.commit();db.execute('VACUUM')
assert db.execute('pragma integrity_check').fetchone()[0]=='ok'
new=dict(db.execute('select id,result from predictions'));db.close()
actual={};old_count=new_count=0;stats=collections.Counter()
for i,r in enumerate(rows):
 k=model.token(r)
 old=json.loads(data[k]);after=json.loads(new[k])
 old_count+=all(v['fine_code']=='Other' for v in old)
 new_count+=all(v['fine_code']=='Other' for v in after)
 for j,(a,c) in enumerate(zip(old,after)):
  if a['fine_code']!=c['fine_code']:
   actual[i,j]=c['fine_code'];stats[c['fine_code']]+=1
codes=model.rc2.weights()[0].codes
ref=json.loads((A/'audit.local').read_bytes())
expect={(i,j):codes[v] for i,j,_,_,v,*_ in ref['data'] if v}
print('recovered',recovered,stats,'Other',old_count,new_count,'differences',len(set(expect.items())^set(actual.items())))
assert actual==expect
tmp.replace(dest)
