from sample import *
previous=json.loads(Path('panel.json').read_bytes())
exclude={r['segment'] for r in previous['rows']}
seen={r['sha'] for r in previous['rows']}
def fingerprint(im):return np.asarray(im.convert('L').resize((48,27)),dtype='f')
sigs=[fingerprint(Image.open(D/(sha+'.jpg'))) for sha in seen]
new=[]
prompts=['pedestrians standing on a city sidewalk near traffic lights','a rider on a bicycle in the city street','oncoming motorbikes in the lane']
vec=embed(prompts)
for cc in ('AT','RO'):
 db=connect(cc);db.execute('begin')
 pool=db.execute('select path,stamp,sha,segment,road from frames where vector is null order by id').fetchall()
 random.Random(1097).shuffle(pool)
 def add(p,rev,h,seg,road,arm):
  if seg in exclude or h in seen:return False
  if rev and stamp(checkpath(p))!=rev:return False
  b=sf.read_bytes(checkpath(p));sha=digest(b)
  if h and h!=sha:raise ValueError('drift')
  if sha in seen:return False
  signature=fingerprint(Image.open(io.BytesIO(b)))
  if min(np.abs(signature-s).mean() for s in sigs)<11:return False
  sigs.append(signature)
  (D/(sha+'.jpg')).write_bytes(b)
  exclude.add(seg);seen.add(sha)
  new.append(dict(id=32+len(new),sha=sha,path=p,road=road,country=cc,segment=seg,revision=rev or stamp(p),arm=arm))
  return True
 for row in pool:
  add(*row,'unindexed_random')
  if sum(r['country']==cc for r in new)>=4:break
 for lab,n,res in zip(['pedestrian','rider','motorcycle'],[2,1,1],rank(db,vec,120)):
  for a in res['candidates']:
   if add(a['path'],a['version'],a['sha256'],a['segment'],a['road'],lab):n-=1
   if n==0:break
 db.close()
 print(cc,len(new))
Path('supp.json').write_text(json.dumps(dict(rows=new,queries=prompts),sort_keys=True))
for offset in range(0,len(new),8):
 a=Image.new('RGB',(1280,1440))
 for j,r in enumerate(new[offset:offset+8]):
  im=Image.open(D/(r['sha']+'.jpg')).convert('RGB').resize((640,360))
  draw=ImageDraw.Draw(im);draw.rectangle((0,0,38,20),fill='black');draw.text((6,4),str(r['id']),fill='white')
  a.paste(im,((j%2)*640,(j//2)*360))
 a.save('review/blind%d.jpg'%(offset+32),quality=90)
