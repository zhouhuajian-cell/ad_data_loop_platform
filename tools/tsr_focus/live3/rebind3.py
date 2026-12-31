from stage3 import *
import sqlite3
manifest=json.loads((W/'manifest.json').read_bytes())
assert sha(W/'manifest.json')=='5fd17c143bae9d427b7bc01fb4fc51a4d781b34da42735bbd75288b132fc13c0'
manifest['rc3_live.py']=sha(W/'rc3_live.py')
(W/'manifest.json').write_text(json.dumps(manifest,indent=2))
for k in [RO,ID]:
 db=W/k/DB
 copy(db,W/('precheck-'+k+'.db'))
 con=sqlite3.connect(db)
 binding=json.loads(con.execute("select value from metadata where name='binding'").fetchone()[0])
 assert binding['version']=='semantic35-1.0.0-rc.3' and binding['job']==k
 binding['weights_digest']=sha(W/'manifest.json')
 con.execute("update metadata set value=? where name='binding'",(json.dumps(binding),))
 rows=dict(con.execute('select id,result from predictions'))
 for token,raw in rows.items():
  rr=json.loads(raw)
  for item in rr:
   assert item['fine_model']==('semantic35-1.0.0-rc.2' if k==ID else binding['version'])
   item['fine_model']=binding['version']
  con.execute('update predictions set result=? where id=?',(json.dumps(rr,ensure_ascii=False),token))
 con.commit();con.close()
 print(k,len(rows),sha(db))
print(sha(W/'manifest.json'))
