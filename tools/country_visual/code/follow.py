from shared import *
from collections import defaultdict
root=Path('/data/avsynth/state/frame_screen')
def paths(d,key,count):
 folder=d/key
 files=[]
 if folder.is_dir() and not folder.is_symlink():
  files=[str(x) for x in folder.iterdir() if x.suffix.lower() in ('.jpeg','.jpg','.png') and not x.is_symlink()]
  files.sort(key=lambda f:(int(Path(f).stem.split('_')[1]) if len(Path(f).stem.split('_'))>1 and Path(f).stem.split('_')[1].isdigit() else 0,f))
 if not files:
  videos=[x for x in d.glob(key+'.*') if x.suffix.lower() in ('.vin','.mp4','.avi') and not x.is_symlink()]
  if len(videos)!=1:raise ValueError('missing segment '+key)
  v=str(videos[0]);reader=sf.reader();ver=reader.version(v);prefix=reader.source_id(v)
  files=[reader.video_ref(v,ver,i,f'{prefix}_{i:010d}.jpg') for i in range(count)]
 if len(files)!=count:raise ValueError('source count changed '+key)
 return files
def sample(blocks):
 i=pos=0;last=None
 for kind,n,m in blocks:
  if kind not in ('highway','urban','uncertain') or not 1<=n<=100:raise ValueError('block')
  step=10 if kind=='highway' else 3
  if step!=last:pos=0;last=step
  indices=range(i+(-pos)%step,i+n,step)
  if len(indices)!=m:raise ValueError('stride mismatch')
  for j in indices:yield j,kind
  i+=n;pos+=n
def follow(job):
 cc,key,source,dirs=job
 db=dbs[cc]
 file=source/(key+'.blocks')
 if not file.exists():return
 offset=(db.execute("select offset from offsets where job=?",(key,)).fetchone() or [0])[0]
 if file.stat().st_size<offset:raise ValueError('truncated journal')
 with file.open('rb') as f:
  f.seek(offset)
  for _ in range(12):
   raw=f.readline()
   if not raw.endswith(b'\n'):return
   group,blocks=json.loads(raw)
   if '/' in group or group in ('.','..'):raise ValueError('unexpected segment')
   count=sum(b[1] for b in blocks)
   d=last.get((cc,group.rsplit('_',1)[0]))
   found=False
   for camera in ([d] if d else [])+[x for x in dirs if x!=d]:
    if camera not in listing:
     listing[camera]={x.stem for x in camera.iterdir() if not x.is_symlink()}
    if group in listing[camera]:
     last[cc,group.rsplit('_',1)[0]]=camera
     files=paths(camera,group,count);found=True;break
   if not found:raise ValueError('segment missing '+group)
   rows=[(checkpath(files[i]),str(camera/group),i,kind) for i,kind in sample(blocks)]
   add(db,key,rows)
   with db:db.execute('insert or replace into offsets values(?,?)',(key,f.tell()))
   msg(cc,group,len(rows),count)
   time.sleep(.05)
if __name__=='__main__':
 guard();lease=lock('follow')
 dbs={};jobs=[];listing={};last={}
 while True:
  guard()
  for feed in sorted((ROOT/'feeds').glob('*.json')):
   for r in json.loads(feed.read_bytes()):
    cc=r['country'];key=r['job']
    if any(a[1]==key for a in jobs):continue
    if not re.fullmatch('[a-f0-9]{32}',key):raise ValueError(key)
    cfg=json.loads((root/key/'config.json').read_bytes())
    src=Path(checkpath(cfg['source_root']))
    assert src.name==cc and cfg['eu_country']==cc and cfg['eu_sampling']['highway']==10 and cfg['eu_sampling']['urban']==3
    dirs=sorted(set(Path(checkpath(x)) for x in r['cameras']))
    assert all(src in x.parents and '2m' in str(x).lower() and '8m' not in str(x).lower() for x in dirs)
    if cc not in dbs:dbs[cc]=connect(cc,True)
    jobs.append((cc,key,Path(r['journal']),dirs))
  for j in jobs:
   try:follow(j)
   except Exception as e:
    msg(j[0],type(e).__name__,str(e)[:200]);listing.clear()
  time.sleep(8)
