"""Country catalog import, read-only upstream. No writes to business databases."""
import zlib,sqlite3,json,hashlib,os,sys,re,subprocess,shutil,datetime,time,fcntl,contextlib,csv,io,collections
from pathlib import Path
BASE=Path(__file__).resolve().parent
D=BASE/'data'
STATE=Path('/data/avsynth/state')
V=STATE/'visual-country-v1'
EXP=STATE.parent/'experiments'
PS=['runuser','-u','postgres','--','/usr/lib/postgresql/16/bin/psql','-XqAt','-v','ON_ERROR_STOP=1','-h',str(BASE/'pg'),'-p','55439','postgres']
def pg(sql):
 return subprocess.run(PS,input=sql,text=True,check=True,stdout=subprocess.PIPE).stdout.strip()
@contextlib.contextmanager
def ro(p):
 p=p.resolve()
 uri=p.as_uri()+'?mode=ro'
 def stamp():
  st=p.stat()
  return (st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
 def quiet():
  return all(not Path(str(p)+suffix).exists() for suffix in ('-wal','-journal'))
 with contextlib.closing(sqlite3.connect(uri,uri=True,timeout=.4)) as db:
  try:
   db.execute('select count(*) from sqlite_master').fetchone()
  except sqlite3.OperationalError as error:
   if 'unable to open database file' not in str(error) or not quiet():raise
  else:
   yield db
   return
 # Closed WAL databases without sidecars cannot create shared memory in the sandbox.
 before=stamp()
 if not quiet():raise RuntimeError('source became active')
 with contextlib.closing(sqlite3.connect(uri+'&immutable=1',uri=True)) as db:
  yield db
 if not quiet() or before!=stamp():raise RuntimeError('source changed during read')
def read(p):return json.loads(p.read_bytes())
def identity(path):
 if not path.startswith('/mnt/logs_new/') or '..' in Path(path).parts:raise ValueError('source outside logs_new')
 media,mark,ref=path.partition('/.ad-ref-v1/')
 if mark:
  version,index,_=ref.split('/',2)
  media+=mark+version+'/'+str(int(index))
 return hashlib.sha256(('logs_new:v1:'+media[len('/mnt/logs_new/'):]).encode()).hexdigest()
def day(path):
 m=re.search('/(20[0-9]{6})(?:/|[-_])',path)
 return m[1] if m else 'unknown'
def copy(name,records):
 f=io.StringIO()
 w=csv.writer(f,quoting=csv.QUOTE_ALL,lineterminator='\n')
 w.writerows(records)
 return 'COPY '+name+' FROM STDIN CSV;\n'+f.getvalue()+'\\.\n'
def fingerprint(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def folders():
 return {'SQ8':V/'db','rollback':V/'versions','TSR':STATE/'frame_screen','Clip':STATE/'clip_flow','obstacle':EXP/'obstacle-loop-20261230','heads':EXP/'obstacle-heads-20261230','vru':EXP/'vru-heads-20261231','catalog':BASE}
def storage():
 out={}
 for label,p in folders().items():
  if p.exists() and p.resolve()==p and p.stat().st_dev==D.stat().st_dev:
   out[label]=int(subprocess.check_output(['du','-sx','-B1',str(p)]).split()[0])
 return out
def location(path):
 parts=path.split('/')
 cc=next((s for s in parts[4:] if re.fullmatch('[A-Z]{2}',s)),'ZZ')
 return cc,parts[3],day(path)
def external(refs,more,family,task,path,h):
 if not path.startswith('/mnt/logs_new/'):return
 uid=identity(path)
 refs.append([family,task,uid,h])
 more[uid]=(uid,*location(path),0,h,'',str(Path(path).parent),-1,'unknown',0,0,0,'not-indexed')
def manifest():
 refs=[];models=[]
 for family,folder,model,report in [('heads','obstacle-heads-20261230','model.json','evaluation.json'),('VRU','vru-heads-20261231','model.json','outcomes.json'),('P1','obstacle-loop-20261230','manifest.json','pr.csv')]:
  for version in (EXP/folder/'versions').glob('*'):
   f=version/model
   if not f.is_file():continue
   val=read(f);ev=version/report
   models.append([family,version.name,fingerprint(f),fingerprint(ev) if ev.is_file() else '',json.dumps(val,ensure_ascii=False)])
 release=V/'versions/sq8-20261231-01/reports/release.json'
 files=read(release)
 observed={p:fingerprint(Path(p)) if Path(p).is_file() else '' for p in files}
 models.append(['index',release.parents[1].name,fingerprint(release),fingerprint(release.parent/'after.json'),json.dumps({'pins':files,'observed':observed})])
 for f in [EXP/'obstacle-loop-20261230'/n for n in ('panel.json','supp.json')]+list((EXP/'obstacle-loop-20261230/batches').glob('*.json')):
  for row in read(f)['rows']:refs.append(['P1',f.stem,identity(row['path']),row['sha']])
 for row in read(EXP/'obstacle-heads-20261230/private/samples.json')['rows']+read(EXP/'obstacle-heads-20261230/private/extra.json'):
  refs.append(['heads',row['split'],identity(row['path']),row['h']])
 p=EXP/'vru-heads-20261231/private';parts={}
 for name,i,j in read(p/'picks.json'):
  if name not in parts:parts[name]=read(p/(name+'.json'))
  r=parts[name][i];refs.append(['VRU',name,identity(r[5]),r[4]])
 return refs,models
def sync():
 if BASE.resolve()!=Path('/opt/ue5_releases/adloop-catalog-20261231') or D.is_symlink() or (BASE/'pg').is_symlink():raise ValueError("unsafe local root")
 if subprocess.check_output(['findmnt','-T',str(BASE),'-no','FSTYPE']).strip()!=b'ext4':raise ValueError('local disk required')
 if shutil.disk_usage(BASE).free<100*1024**3:raise ValueError('disk reserve')
 lease=(D/'refresh.lock').open('a');fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
 pg((BASE/'schema.sql').read_text())
 today=datetime.date.today().isoformat()
 full='--full' in sys.argv or not (D/'last-full').exists() or (D/'last-full').read_text()!=today
 marks=json.loads(pg("""select coalesce(json_object_agg(cc,n),'{}') from (select cc,max(row_id) n from inventory.frames group by cc) s;"""))
 if len(list((V/'db').glob('??.sqlite')))<13:raise ValueError('source shards missing')
 if not full:
  pending=collections.defaultdict(list)
  for pair in json.loads(pg("""select coalesce(json_agg(json_build_array(cc,row_id)),'[]') from inventory.frames where row_id>0 and ready=0;""")):pending[pair[0]].append(int(pair[1]))
 refs,models=manifest();jobs=[];days=set();lines=[];more={}
 for sim in sorted((STATE/'rc10m-loop/jobs').glob('*.json')):
  row=read(sim)
  external(refs,more,'sim',sim.stem,row.get('path',''),row.get('sha',''))
 with ro(STATE/'clip_flow/clips.db') as clips:
  projects=[r[0] for r in clips.execute("select project from snapshots where stamp like 'scene-source-2:%'")]
  for project in projects:
   for uid,blob in clips.execute("select c.id,d.payload from clips c join detail d on c.id=d.id where c.active=1 and c.project=?",(project,)):
    src=json.loads(zlib.decompress(blob))
    hashes=dict(src.get('asset_refs',[]))
    for path in src.get('frame_paths',[]):external(refs,more,'Clip',uid,path,hashes.get(path,''))
 with ro(EXP/'obstacle-loop-20261230/feedback.sqlite') as fb:
  feedback=[list(r) for r in fb.execute('select source,country,category,kind,count(*) from current_feedback group by 1,2,3,4')]
 for job in (STATE/'frame_screen').glob('*/review-corrections-v1.json'):
  rev=read(job);models.append(['review',job.parent.name,fingerprint(job),'',json.dumps(dict(count=len(rev['changes']),binding=rev['version']))])

 for f in sorted((V/'feeds').glob('*.json')):
  for item in read(f):
   for p in item['cameras']:days.add((item['country'],p.split('/')[3],day(p)))
 for p in (STATE/'frame_screen').glob('*/status.json'):
  s=read(p);c=s['config'];source=c.get('source_root','')
  if not source.startswith('/mnt/logs_new/'):continue
  job=p.parent.name;phase=s['state'];ver=''
  if (p.parent/'fine35-2.sqlite3').exists():
   with ro(p.parent/'fine35-2.sqlite3') as db:
    for k,v in db.execute('select name,value from metadata'):
     if k=='binding':ver=json.loads(v)['version']
  jobs.append([job,'TSR' if c.get('tsr_route') else 'object',c.get('task_name') or c.get('target',''),phase,s.get('scanned',0),s.get('matched',0),ver or c.get('policy','')])
  if c.get('tsr_route') and (p.parent/'rows.json').exists():
   for r in read(p.parent/'rows.json'):
    if r['path'].startswith('/mnt/logs_new/'):external(refs,more,'TSR',job,r['path'],r['sha256'])
 with ro(STATE/'clip_flow/scene-jobs.sqlite3') as db:
  for k,spec,state,n,h in db.execute('select id,spec,state,visited,found from jobs'):
   r=json.loads(spec)
   if '/mnt/logs_new/' in r.get('path',''):jobs.append([k,'Clip',r.get('query',''),state,n,h,r.get('version','')])
 for f in sorted((V/'db').glob('??.sqlite')):
  with ro(f) as db:
   db.execute('begin')
   meta=dict(db.execute('select k,v from meta'))
   assert meta.get('codec')=='sq8-faiss-minrange-v2'
   cut=0 if full else int(marks.get(f.stem,0))
   where='' if full else (' where id>? or id in ('+','.join(map(str,pending[f.stem] or [0]))+')')
   rows=db.execute('select id,path,sha,stamp,segment,pos,road,vector is not null,error is not null from frames'+where,() if full else (cut,))
   selected={r[0] for r in db.execute('select sha from fp16')}
   count=0
   for i,path,h,stamp,seg,pos,road,ok,err in rows:
    more.pop(identity(path),None)
    lines.append([identity(path),f.stem,path.split('/')[3],day(path),i,h or '',stamp or '',seg,pos,road,ok,err,int(h in selected),meta['version']]);count+=1
   if full and count!=db.execute('select count(*) from frames').fetchone()[0]:raise ValueError('count mismatch')
   days.add((f.stem,'',''))
 if full:lines.extend(more.values())
 snap=storage();disk=shutil.disk_usage(D)
 issues=[]
 for label,p in folders().items():
  if label not in ('obstacle','heads','vru','rollback'):continue
  for x in p.glob('**/*'):
   if x.suffix not in ('.npz','.npy','.faiss','.f16','.partial','.tmp','.pt') or x.is_symlink() or not x.is_file():continue
   s=x.stat()
   if s.st_size<1024*1024:continue
   issues.append((label,str(x.relative_to(p)),s.st_size,int(s.st_mtime),fingerprint(x) if s.st_size<200000000 and x.stat().st_nlink==1 else ''))
 sql='BEGIN;\nSET LOCAL search_path=inventory;\n'
 for table,items in [('frames',lines),('jobs',jobs),('versions',models),('links',set(map(tuple,refs))),('coverage',days),('files',issues)]:
  sql+='create temp table x (like '+table+' including constraints including indexes) on commit drop;\n'+copy('x',items)
  if full or table not in ('frames','versions','jobs'):sql+='delete from '+table+' a where not exists(select 1 from x b where '+{'frames':'a.id=b.id','jobs':'a.job=b.job','versions':'a.family=b.family and a.version=b.version','coverage':'a.cc=b.cc and a.vehicle=b.vehicle and a.day=b.day','files':'a.business=b.business and a.path=b.path','links':'a.family=b.family and a.ref=b.ref and a.id=b.id and a.sha=b.sha'}[table]+');\n'
  sql+='insert into '+table+' select * from x except select * from '+table+' on conflict '+{'frames':'(id) do update set (cc,vehicle,day,row_id,sha,stamp,segment,pos,road,ready,error,keep,version)=(excluded.cc,excluded.vehicle,excluded.day,excluded.row_id,excluded.sha,excluded.stamp,excluded.segment,excluded.pos,excluded.road,excluded.ready,excluded.error,excluded.keep,excluded.version)','jobs':'(job) do update set (kind,name,state,scanned,hits,version)=(excluded.kind,excluded.name,excluded.state,excluded.scanned,excluded.hits,excluded.version)','versions':'(family,version) do update set (manifest,report,detail)=(excluded.manifest,excluded.report,excluded.detail)','files':'(business,path) do update set (bytes,modified,digest)=(excluded.bytes,excluded.modified,excluded.digest)'}.get(table,'do nothing')+';drop table x;\n'
 if not full:
  sql+="create temp table ext (like frames) on commit drop;\n"+copy('ext',more.values())+"insert into frames select * from ext on conflict(id) do nothing;\n"
 sql+='delete from feedback;\n'+copy('feedback',feedback)
 sql+=copy('usage_log(business,bytes)',list(snap.items())+[('free',disk.free),('total',disk.total)])+'COMMIT;\n'
 pg(sql)
 if full:(D/'last-full').write_text(today)
 print('full' if full else 'incremental',flush=True);print('published',len(lines),len(jobs),len(refs),len(models),flush=True)
if __name__=='__main__':sync()
