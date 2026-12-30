from shared import *
guard()
legacy='ef00e91d7db24961b16ba092eb9bc6f2'
folder=Path('/data/avsynth/state/frame_screen')/legacy
cfg=json.loads((folder/'status.json').read_bytes())['config']
d=Path(checkpath(cfg['source_root']))
assert cfg['per_second'] and cfg['source_format']=='image' and cfg['selected_2m']
files=[]
def fail(e):raise e
for path,dirs,names in os.walk(d,onerror=fail):
 dirs[:]=sorted(i for i in dirs if '8m' not in i.lower())
 for name in sorted(names):
  if name.lower().endswith(('.jpg','.jpeg','.webp','.png')) and re.search(r'(?<![a-z0-9])2mp?(?![a-z0-9])',str(Path(path,name).relative_to(d)),re.I):
   files.append(str(Path(path,name)))
msg('source files',len(files),cfg['source_files'])
assert len(files)==cfg['source_files']
picked=files[::10]
rows=json.loads((folder/'rows.json').read_bytes())
missing={x['path'] for x in rows}-set(picked)
msg('selected',len(picked),'hits missing',len(missing))
assert not missing and len(picked)==24715
db=connect('RO',True)
for start in range(0,len(picked),500):
 batch=[(s,str(Path(s).parent),i*10,'legacy-1fps') for i,s in enumerate(picked[start:start+500],start)]
 add(db,legacy,batch)
msg('RO done',len(picked))
