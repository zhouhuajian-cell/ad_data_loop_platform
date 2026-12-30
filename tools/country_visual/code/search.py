from shared import *
import numpy as np,heapq,argparse,functools
PHRASES={'行人':'pedestrians walking along or crossing the road','车辆':'cars and trucks on the road','摩托车':'a person riding a motorcycle','障碍物':'debris or an obstacle lying on the road','自行车':'a cyclist riding a bicycle','高速':'a divided highway with a guardrail','城区':'an urban street with pedestrians and buildings','行人过马路':'pedestrians crossing a street in front of traffic'}
def embed(query):
 import torch
 from transformers import SiglipModel,SiglipProcessor
 torch.set_num_threads(2)
 proc=SiglipProcessor.from_pretrained(str(MODEL),local_files_only=True)
 net=SiglipModel.from_pretrained(str(MODEL),local_files_only=True).eval()
 with torch.inference_mode():
  tokens=proc(text=[PHRASES.get(s,s) for s in query],padding='max_length',truncation=True,return_tensors='pt')
  return torch.nn.functional.normalize(net.get_text_features(**tokens).float(),dim=-1).numpy()
def rank(db,q,k,window=False):
 q=np.atleast_2d(q).astype('f')
 if q.shape[1]!=1152 or not np.isfinite(q).all() or not 1<=k<=100000:raise ValueError('query')
 top=[[] for _ in q];last=0;total=0
 limit=db.execute('select max(id) from frames').fetchone()[0] or 0
 while last<limit:
  data=db.execute('select id,vector from frames where id>? and id<=? and vector is not null order by id limit 2048',(last,limit)).fetchall()
  if not data:break
  last=data[-1][0]
  mat=np.frombuffer(b''.join(x[1] for x in data),dtype='<f2').reshape(len(data),1152).astype('f')
  if not np.isfinite(mat).all():raise ValueError('bad vector')
  scores=q@mat.T
  for i,row in enumerate(scores):
   for j in np.argpartition(row,-min(len(row),k*5))[-k*5:]:
    pair=(float(row[j]),data[j][0])
    if len(top[i])<k*5:heapq.heappush(top[i],pair)
    elif pair>top[i][0]:heapq.heapreplace(top[i],pair)
  total+=len(data)
 for candidates in top:
  picked=[];seen=set()
  for score,idx in sorted(candidates,reverse=True):
   path,segment,pos,road,rev,h=db.execute('select path,segment,pos,road,stamp,sha from frames where id=?',(idx,)).fetchone()
   dedup=(segment,pos//100) if window else h
   if dedup in seen:continue
   try:
    if stamp(checkpath(path))!=rev:continue
   except OSError:continue
   rec=dict(path=path,segment=segment,position=pos,road=road,sha256=h,version=rev,similarity=round(score,6))
   if window:
    clip=timeline(db,segment,pos)
    if not clip:continue
    rec.update(clip)
   picked.append(rec);seen.add(dedup)
   if len(picked)==k:break
  yield dict(indexed=total,registered=limit,candidates=picked)
@functools.lru_cache(maxsize=4)
def vin_clock(path,ver):
 reader=sf.reader()
 from vin_reader import index
 return index(path,ver)
def timestamp(path,pos):
 if sf.is_reference(path):
  reader=sf.reader();raw=reader.source_path(path)
  if not reader.is_vin(raw):return None
  ver=reader.version(raw)
  if '/.ad-ref-v1/'+ver+'/' not in path:return None
  return vin_clock(raw,ver)[pos].ns/1e9
 m=re.match(r'^\d+_(\d{13})_',Path(path).name)
 return int(m[1])/1000 if m else None
def timeline(db,seg,center):
 rows=db.execute('select pos,path from frames where segment=? and pos between ? and ? order by pos',(seg,center-50,center+50)).fetchall()
 run=[];last=None
 for pos,path in rows:
  ts=timestamp(path,pos)
  if ts is None or (last is not None and not 0<ts-last<=2):
   if run and run[-1][0]>=center:break
   run=[]
  if ts is not None:run.append((pos,path,ts))
  last=ts
 if len(run)<2 or center not in {x[0] for x in run}:return None
 return dict(clip_id=hashlib.sha256(json.dumps(run).encode()).hexdigest(),video_id=seg,source_type='timestamped_images',frame_paths=[x[1] for x in run],frame_timestamps=[x[2] for x in run],source_frame_indices=[x[0] for x in run],start_timestamp=run[0][2],end_timestamp=run[-1][2])
def retrieve(cc,query,kind,k=20):
 with contextlib.closing(connect(cc)) as db:
  for text,r in zip(query,rank(db,embed(query),k,kind=='clip')):
   yield dict(country=cc,query=text,mode=kind,model=VER,**r)
if __name__=='__main__':
 ap=argparse.ArgumentParser()
 ap.add_argument('country',choices=countries())
 ap.add_argument('mode',choices=['object','clip'])
 ap.add_argument('query',nargs='+')
 ap.add_argument('-k',type=int,default=20)
 args=ap.parse_args()
 for r in retrieve(args.country,args.query,args.mode,args.k):
  print(json.dumps(r,ensure_ascii=False))
