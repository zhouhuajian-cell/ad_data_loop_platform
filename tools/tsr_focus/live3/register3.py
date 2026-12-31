from stage3 import *
import subprocess
cat=W.parent/'adloop-catalog-20261231'/'catalog.py'
def stage():
 assert sha(cat)=='ae9299abee342b2fa24cb79ed16e453ad9dd48084a6c537d51aa20971976c0d2'
 copy(cat,W/'before-catalog.py')
 text=cat.read_text()
 anchor=' refs=[];models=[]'
 assert text.count(anchor)==1
 text=text.replace(anchor,anchor+'''
 # Only aggregate, pinned model metadata; no source imagery or task manifests.
 for tag in ('rc2','rc3'):
  folder=Path('/opt/ue5_releases')/('semantic35-'+tag+'-1231')
  f=folder/'manifest.json'
  if not f.is_file():continue
  report=folder/'release.json'
  ver='semantic35-1.0.0-rc.'+tag[-1]
  detail={'pins':read(f),'parent':'rc16sem-lite-v3' if tag=='rc2' else 'semantic35-1.0.0-rc.2'}
  if report.is_file():detail['validation']=read(report)
  models.append(['TSR',ver,fingerprint(f),fingerprint(report) if report.is_file() else '',json.dumps(detail)])
 ''')
 compile(text,'catalog.py','exec')
 (W/'catalog-next.py').write_text(text)
def report():
 import sqlite3,contextlib
 record={'version':'semantic35-1.0.0-rc.3','manifest':sha(W/'manifest.json'),'fixed_boxes':True,'jobs':[]}
 for job in [ID,RO]:
  with contextlib.closing(sqlite3.connect((W/job/DB).as_uri()+'?immutable=1&mode=ro',uri=True)) as db:
   p=json.loads(db.execute("select value from metadata where name='progress'").fetchone()[0])
   assert p['completed'] and not p['errors']
   record['jobs'].append(dict(frames=db.execute('select count(*) from predictions').fetchone()[0],recovered=p['recovered'],checksum=sha(W/job/DB)))
 (W/'release.json').write_text(json.dumps(record,indent=2))
if __name__=='__main__':stage()
