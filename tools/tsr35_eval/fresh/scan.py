from pathlib import Path
import json,os,re,hashlib,sys,collections,concurrent.futures as cf,xml.etree.ElementTree as ET
from PIL import Image
from io import BytesIO
M=Path('/data/models/tsr_sign_global/runs')
sys.path.insert(0,str(M/'rc15-20261229/code'))
from rc12_sign_data import sign_bounds,map_xml_object_to_class
B=Path('/mnt/done_data_new/05_tlts/TLTS_overseas/ocr_overseas_label_done')
T=Path('/mnt/to_label_new/05_tlts/overseas_tsr')
def h(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
tax=read(M/'rc12_small_20261229/sign-data/rc12_36.json')['classes']
names={str(x['source_id']):x['code'] for x in tax}
def used():
 seen=set()
 for p in [M/'rc10_1228/data1/rows.jsonl',M/'tsr-recovery-rc8-20261227/gt02/ledger.jsonl',*list((M/'tsr-recovery-rc8-20261227/panels1').glob('*.jsonl')),M/'tsr-recovery-rc8-20261227/negcal1/negative.jsonl',*[M/'rc12_small_20261229/sign-data'/(s+'.jsonl') for s in ['train','val']]]:
  for line in p.open('rb'):
   r=json.loads(line)
   for k in ('sha','sha256','image_sha','source_sha','pixel_sha'):
    if r.get(k):seen.add(r[k])
 seen.update(read(M/'v3-ro-20261226/sources.json')['selected'])
 for p in [*(M/'rc15-20261229/cache').glob('*/index.json'),*(M/'rc18_20261230/cache').glob('*/index.json'),*(M/'rc18_20261230/locked').glob('*.inputs'),*(M/'rc15-20261229/locked').glob('*.inputs')]:
  for r in read(p):seen.add(r['sha'])
 for p in Path('/data/avsynth/state/frame_screen').glob('*/rows.json'):
  if p.stat().st_size<70000000:
   for r in read(p):seen.add(r.get('sha256'))
 return seen
def labels(p):
 doc=ET.fromstring(p.read_bytes())
 gt=[];ignore=[]
 for o in doc.findall('.//TrafficSign/Object'):
  a=o.attrib
  try:b=list(sign_bounds(a))
  except Exception:continue
  code=map_xml_object_to_class(a)
  if a.get('labelType')=='POS' and a.get('isVirtualScene')=='false' and code in names.values() and code!='Hard_recog':gt.append([b,code,None])
  else:ignore.append(b)
 return gt,ignore
def files(pack,cc):
 by=collections.defaultdict(list)
 for sub in sorted((pack/cc).iterdir()):
  if sub.is_dir():
   for p in sub.glob('*.xml'):by[p.stem].append(p)
 return {k:v[0] for k,v in by.items() if len(v)==1}
def select(cc,date):
 pack=next(B.glob(date+'*_'+cc+'_*'))
 catalog=files(pack,cc)
 lab=pack/'annotation_txt'/cc/'img_txt_1'
 choices=collections.defaultdict(list)
 for part in sorted(lab.iterdir()):
  if not part.is_dir():continue
  for c in sorted(part.iterdir()):
   if not c.is_dir():continue
   for f in c.rglob('*.txt'):
    m=re.match(r'(\d+)_\d+_(\d{9,11}\.\d+)',f.name)
    if m and m[2] in catalog and m[1] in names:choices[names[m[1]]].append(catalog[m[2]])
 print(cc,len(catalog),{k:len(set(v)) for k,v in choices.items()},flush=True)
 records={}
 for code,paths in choices.items():
  options=sorted(set(paths),key=lambda p:h(p.name.encode()))
  n=12 if code in ['E_SIGN_BICYCLE_STREET_START','E_SIGN_BICYCLE_STREET_END','E_SIGN_PEDESTRIAN_ZONE_END','E_SIGN_CITY_LIMIT'] else (3 if cc in ['IT','ID'] else 2)
  for p in options[:n]:records[str(p)]=cc
 return records
def fetch(row):
 path,cc=row;p=Path(path)
 try:
  gt,ig=labels(p)
  raw=p.with_suffix('.jpg').read_bytes()
  sha=h(raw)
  if sha in existing:return 'duplicate'
  im=Image.open(BytesIO(raw));w,hgt=im.size
  im.verify()
  dest=Path('images')/(sha+'.jpg')
  if not dest.exists():dest.write_bytes(raw)
  return dict(sha=sha,country=cc,group=p.parent.name,source=p.name,gt=gt,ignore=ig,size=[w,hgt])
 except Exception as exc:return str(exc)[:70]
if __name__=='__main__':
 os.umask(0o077)
 Path('images').mkdir(exist_ok=True)
 existing=used()
 print('prior',len(existing),flush=True)
 selected={}
 for cc,date in [('IT','20261230'),('FR','20261223'),('ID','20261127'),('MX','20261130'),('SE','20261218')]:
  out=select(cc,date)
  selected.update(out)
  Path('selected-inputs.json').write_text(json.dumps(selected))
  with cf.ThreadPoolExecutor(3) as pool:
   with open('panel.jsonl','a') as f:
    for r in pool.map(fetch,out.items()):print(json.dumps(r),file=f,flush=True)
  print('finished',cc,len(out),flush=True)
