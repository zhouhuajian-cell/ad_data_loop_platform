"""Ingest the bytes and image already decoded by the scanner. Never writes to the source tree."""
from shared import *
import io
from PIL import Image
def stage(cc,job,path,segment,position,road,raw,image):
 checkpath(path)
 if image.mode!='RGB' or type(position)!=int or position<0:raise ValueError("decoded RGB and segment position required")
 guard()
 h=hashlib.sha256(raw).hexdigest()
 # Canonical 384x384 RGB is the SigLIP processor's bicubic input, not an original for review.
 spool=ROOT/'tmp'/'pixels'
 spool.mkdir(exist_ok=True)
 if spool.is_symlink():raise ValueError('unsafe cache')
 with contextlib.closing(connect(cc,True)) as db:
  st=stamp(path)
  hit=db.execute("select sha,stamp,vector is not null from frames where path=?",(path,)).fetchone()
  add(db,job,[(path,segment,position,road)])
  if hit and hit==(h,st,1):return 'hit'
  dst=spool/h
  if not dst.exists():
   scaled=image.resize((384,384),Image.Resampling.BICUBIC)
   buf=io.BytesIO();scaled.save(buf,format='PNG',compress_level=1)
   data=buf.getvalue()
   temp=spool/(h+'.'+str(os.getpid()))
   temp.write_bytes(hashlib.sha256(data).digest()+data)
   temp.replace(dst)
  with db:
   db.execute('update frames set sha=?,stamp=?,vector=null,attempts=0,retry=0,error=null where path=?',(h,st,path))
 return 'staged'
