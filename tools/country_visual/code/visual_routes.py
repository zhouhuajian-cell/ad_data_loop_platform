"""Country shortlist adapters. Ranking is never a detection or a human label."""
from search import retrieve,checkpath,stamp,VER,sf,hashlib,Path,json
import collections,sys,itertools
CLIP=Path('/opt/ue5_releases/lidar-cache-20261230/scene_panel/tools')
def validate(result,mode):
 if result['mode']!=mode or result['model']!=VER:raise ValueError('query version or mode')
 for h in result['candidates']:
  if stamp(checkpath(h['path']))!=h['version']:raise ValueError('stale frame')
  yield h

def object_hits(result,matcher,batch=4):
 """Accept an existing platform Matcher. Only shortlisted frames enter the detector."""
 from PIL import Image
 import io
 it=validate(result,'object')
 if not 1<=batch<=8:raise ValueError('batch')
 while True:
  items=list(itertools.islice(it,batch))
  if not items:return
  images=[]
  for item in items:
   data=sf.read_bytes(item['path'])
   if hashlib.sha256(data).hexdigest()!=item['sha256']:raise ValueError('source drift')
   with Image.open(io.BytesIO(data)) as im:images.append(im.convert('RGB'))
  predictions=matcher.match(images)
  if len(predictions)!=len(items):raise ValueError('incomplete detection')
  for item,hits in zip(items,predictions):yield dict(frame=item,hits=hits)

def clip_rows(result):
 sys.path.insert(0,str(CLIP))
 import scene_mining
 for h in validate(result,'clip'):
  item={k:h[k] for k in ('clip_id','video_id','start_timestamp','end_timestamp','source_frame_indices','frame_timestamps','frame_paths','source_type')}
  for path in item['frame_paths']:checkpath(path)
  if h['path'] not in item['frame_paths']:raise ValueError('missing anchor')
  item['source_revision']=hashlib.sha256(json.dumps([(p,stamp(p)) for p in item['frame_paths']]).encode()).hexdigest()
  yield dict(id=item['clip_id'],project='logs_new-'+result['country'],video=item['video_id'],src_hash=item['source_revision'],payload=scene_mining._pack(item))

def clip_hits(result,model,held,counts=None):
 """Use only inside a platform job that already owns a lease and supplies the reserved sets."""
 sys.path.insert(0,str(CLIP))
 import scene_raw,scene_language,scene_mining,scene_search
 if counts is None:counts=collections.Counter()
 ids,videos,frames=held
 plan=scene_language.plan_scene(result['query'])
 for row in clip_rows(result):
  if row['id'] in ids or scene_search.digest(row['video']) in videos:continue
  clip=scene_raw.build(row,plan,model,frames,counts,base_objects=True)
  if clip and not any(f['source_sha256'] in frames for f in clip['frames']):
   yield dict(clip=clip,events=scene_language.language_events(clip,plan))
