from pathlib import Path
import sys,hashlib,json,os,io,random
import numpy as np
from PIL import Image,ImageDraw
sys.path.insert(0,'/data/avsynth/state/visual-country-v1/code')
from search import embed,connect,rank,VER,stamp,checkpath,sf
queries={'pedestrian':'a pedestrian walking beside the roadway or on a crosswalk','rider':'a bicyclist riding on the street close to the camera','motorcycle':'a motorcyclist riding a motorcycle or scooter in traffic','car':'a passenger car close ahead on the road','truck':'a large freight truck or a semi-trailer truck on the highway'}
D=Path('images')
def digest(b):return hashlib.sha256(b).hexdigest()
def sample():
 assert not Path('panel.json').exists()
 vectors=embed(list(queries.values()))
 records=[];seen=set();snap={}
 for cc in ['AT','RO']:
  db=connect(cc);db.execute('begin')
  pool=db.execute('select path,stamp,sha,segment,road from frames where vector is not null order by id').fetchall()
  snap[cc]=dict(indexed=len(pool),registered=db.execute('select count(*) from frames').fetchone()[0])
  random.Random(3611).shuffle(pool)
  used=set()
  def add(p,rev,h,seg,road,arm):
   if seg in used or h in seen:return False
   if stamp(checkpath(p))!=rev:return False
   b=sf.read_bytes(p)
   if digest(b)!=h:raise RuntimeError('source drift')
   (D/(h+'.jpg')).write_bytes(b)
   used.add(seg);seen.add(h)
   records.append(dict(country=cc,path=p,segment=seg,sha=h,arm=arm,road=road,revision=rev))
   return True
  for row in pool:
   add(*row,'random')
   if len(used)>=4:break
  rankings=list(rank(db,vectors,240))
  for label,n,res in zip(queries,[3,3,2,2,2],rankings):
   for a in res['candidates']:
    if add(a['path'],a['version'],a['sha256'],a['segment'],a['road'],label):n-=1
    if n==0:break
  db.close();print(cc,len(used),snap[cc])
 assert len(records)==32
 for i,r in enumerate(records):r['id']=i
 panel=dict(sources=snap,model=VER,queries=queries,rows=records)
 Path('panel.json').write_text(json.dumps(panel,ensure_ascii=False,sort_keys=True))
 for offset in range(0,32,8):
  a=Image.new('RGB',(1280,4*360))
  for r in records[offset:offset+8]:
   im=Image.open(D/(r['sha']+'.jpg')).convert('RGB').resize((640,360))
   draw=ImageDraw.Draw(im);draw.rectangle((0,0,38,20),fill='black');draw.text((6,4),str(r['id']),fill='white')
   j=r['id']-offset;a.paste(im,((j%2)*640,(j//2)*360))
  a.save('review/blind%d.jpg'%offset,quality=91)
if __name__=='__main__':sample()
