from common import *
from search import embed
queries=[
 'several pedestrians walking across the street at a crosswalk','people standing at a bus stop on the sidewalk','a pedestrian walking beside a road',
 'a cyclist riding a bicycle on a city street','a scooter rider in front of a dashcam','a person riding a two wheeler',
 'an oncoming motorbike with rider in a helmet','a motorcycle on the road ahead','a scooter in busy city traffic',
 'an empty zebra crossing on a street','a bicycle rack with parked bicycles','parked motorcycles on a sidewalk']
def freeze():
 assert not (P/'snapshot.json').exists()
 old={group(r['seg']) for r in priorrows()}
 old.update(group(r['segment']) for r in read(PREV/'private/new.json')['hits'])
 for name in ('panel','supp'):
  old.update(group(r['segment']) for r in read(PREV.parent/'obstacle-loop-20261230'/(name+'.json'))['rows'])
 q=embed(queries);np.save(P/'prompts.npy',q)
 w=previous()
 print('prompts ready')
 counts={};seen=set();meta=collections.defaultdict(list);vectors=collections.defaultdict(list)
 for cc in ['AT','RO']:
  with contextlib.closing(connect(cc)) as db:
   db.execute('begin')
   for path,seg,pos,st,h,v in db.execute('select path,segment,pos,stamp,sha,vector from frames where vector is not null order by id'):
    part=partition(path)
    if not part or group(seg) in old or h in seen:continue
    if seg not in path or not re.fullmatch('[a-f0-9]{64}',h):raise ValueError('reference')
    seen.add(h)
    meta[part].append([cc,seg,pos,st,h,path]);vectors[part].append(v)
  print(cc,len(seen))
 for part,rows in meta.items():
  x=np.frombuffer(b''.join(vectors.pop(part)),dtype='<f2').reshape(-1,1152)
  raw=norm(x.astype('f'))
  if len(x)!=len(rows) or not np.isfinite(raw).all():raise ValueError('feature mismatch')
  s=np.column_stack((raw@w[:,:-2].T+w[:,-2],raw@q.T))
  np.savez(P/(part+'.npz'),x=x,s=s)
  dump(P/(part+'.json'),rows)
  counts[part]=[len(rows),len(set(group(r[1]) for r in rows)),hashfile(P/(part+'.json')),hashfile(P/(part+'.npz'))]
  print(part,counts[part][:2])
 dump(P/'snapshot.json',dict(parts=counts,encoder=VER,queries=queries,query_sha=hashfile(P/'prompts.npy'),previous='d4ddb0a5806192f8'))
if __name__=='__main__':freeze()
