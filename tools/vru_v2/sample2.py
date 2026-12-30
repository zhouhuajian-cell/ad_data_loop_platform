from common import *
from PIL import Image,ImageDraw
import random,io
def select(part,limits):
 rows,x,s=restore(part)
 # Each class combines the previous selected head, three text prompts and confusable negatives.
 aug=np.column_stack([s[:,3+j*3:6+j*3].mean(1) for j in range(3)])
 rng=np.random.default_rng(120631)
 streams=[s[:,j] for j in range(3)]+[aug[:,j] for j in range(3)]+[s[:,12+j] for j in range(3)]+[rng.random(len(rows))]
 order=[iter(np.argsort(-v,kind='stable')) for v in streams]
 picks=[];local=collections.defaultdict(list);used=[];counts=collections.Counter()
 for t in range(max(limits)):
  for j,it in enumerate(order):
   if counts[j]>=limits[j]:continue
   for i in it:
    cc,seg,pos,st,h,p=rows[i]
    if len(local[seg])>=3 or any(abs(pos-q)<130 for q in local[seg]):continue
    z=x[i].astype('f')
    if used and np.max(np.stack(used)@z)>.975:continue
    used.append(z);local[seg].append(pos);picks.append([part,int(i),j]);counts[j]+=1;break
 print(part,len(picks),dict(counts))
 return picks
def fetch(r):
 cc,seg,pos,st,h,p=r
 path=P/(h+'.jpg')
 if path.exists():return path
 if stamp(checkpath(p))!=st:raise ValueError('stale source')
 raw=sf.read_bytes(p)
 if sha(raw)!=h:raise ValueError('source drift')
 im=Image.open(io.BytesIO(raw)).convert('RGB')
 im.thumbnail((1152,648))
 im.save(path,quality=92)
 time.sleep(.12)
 return path
def sheet(items,name,offset):
 for i in range(0,len(items),20):
  a=Image.new('RGB',(1600,5*176))
  for j,path in enumerate(items[i:i+20]):
   im=Image.open(path).resize((400,225)).crop((0,28,400,204))
   d=ImageDraw.Draw(im);d.rectangle((0,0,38,18),fill='black');d.text((3,1),str(offset+i+j),fill='white')
   a.paste(im,((j%4)*400,(j//4)*176))
  a.save('preview/'+name+str(offset+i)+'.jpg',quality=92)
if __name__=='__main__':
 picks=[]
 for part,limits in [('train',[22]*6+[10]*3+[18]),('dev',[9]*6+[4]*3+[14]),('test03',[8]*6+[4]*3+[20]),('test05',[6]*6+[3]*3+[15])]:
  selected=select(part,limits);picks+=selected
 dump(P/'picks.json',picks)
 for part in ('train','dev','test03','test05'):
  rows=read(P/(part+'.json'))
  group_items=[(i,rows[j]) for i,(d,j,_) in enumerate(picks) if d==part]
  for start in range(0,len(group_items),20):
   block=group_items[start:start+20]
   sheet([fetch(r) for i,r in block],'b',block[0][0]);print('ready',block[0][0],flush=True)
