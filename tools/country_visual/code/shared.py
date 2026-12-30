from pathlib import Path
import os,sys,time,json,sqlite3,hashlib,re,shutil,subprocess,fcntl,contextlib
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
SDK=Path('/opt/ue5_releases/mining-two-20261230/rc10_frame_fast/tools')
sys.path.insert(0,str(SDK))
import source_frames as sf
MODEL=Path('/root/.cache/huggingface/hub/models--google--siglip-so400m-patch14-384/snapshots/9fdffc58afc957d1a03a25b10dba0329ab15c2a3')
VER='siglip-so400m-384@'+MODEL.name+':rgb-normalized-f16-v1'
def guard():
 if ROOT!=Path('/data/avsynth/state/visual-country-v1') or any(p.is_symlink() for p in (ROOT/'db',ROOT/'tmp',ROOT/'logs',ROOT/'feeds')):raise RuntimeError('storage')
 if subprocess.check_output(['findmnt','-T',str(ROOT),'-no','FSTYPE']).strip()!=b'ext4':raise RuntimeError('not local')
 if shutil.disk_usage(ROOT).free<80*1024**3:raise RuntimeError('disk reserve')
def countries():
 return sorted(p.stem for p in (ROOT/'db').glob('??.sqlite'))
def connect(cc,write=False):
 if not re.fullmatch('[A-Z]{2}',cc):raise ValueError(cc)
 p=ROOT/'db'/(cc+'.sqlite')
 if p.is_symlink():raise ValueError('path')
 import visual_sq8
 if not write or not p.exists() or p.stat().st_size==0:
  return visual_sq8.opening(p,write,ROOT)
 with contextlib.closing(sqlite3.connect(p.as_uri()+'?mode=ro',uri=True)) as probe:
  if visual_sq8.get(probe) is not None:return visual_sq8.opening(p,True,ROOT)
 db=sqlite3.connect(p.as_uri()+('?mode=rwc' if write else '?mode=ro'),timeout=10)
 db.execute('pragma temp_store=memory')
 if write:
  db.executescript("""pragma journal_mode=WAL;
  pragma synchronous=NORMAL;
  create table if not exists meta(k text primary key,v text);
  create table if not exists frames(id integer primary key,path text unique,segment text,pos integer,road text,stamp text,sha text,vector blob,attempts integer default 0,retry integer default 0,error text);
  create index if not exists timeline on frames(segment,pos);
  create index if not exists backlog on frames(retry,id) where vector is null;
  create index if not exists hashed on frames(sha);
  create table if not exists origins(job text,frame integer,primary key(job,frame)) without rowid;
  create table if not exists offsets(job text primary key,offset integer);
  """)
  db.execute("insert or ignore into meta values('model',?)",(VER,));db.commit()
 if db.execute("select v from meta where k='model'").fetchone()!=(VER,):raise RuntimeError('model mismatch')
 return db
def add(db,job,rows):
 with db:
  db.executemany("insert or ignore into frames(path,segment,pos,road) values(?,?,?,?)",rows)
  db.executemany("insert or ignore into origins select ?,id from frames where path=?",[(job,x[0]) for x in rows])
def stamp(path):
 s=sf.stat(path)
 return f'{s.st_size}:{s.st_mtime_ns}'
def lock(name):
 f=(ROOT/(name+'.lock')).open('a')
 fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
 return f
def msg(*a):print(time.strftime('%F %T'),*a,flush=True)
def checkpath(s):
 if not s.startswith('/mnt/logs_new/') or '..' in Path(s).parts:raise ValueError('source')
 return s
