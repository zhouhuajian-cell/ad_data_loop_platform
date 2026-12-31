from pathlib import Path
import time,cv2,hashlib,json,numpy as np,csv,collections,base64,zipfile,io
JOB='3511ea6c2dee49b592447f3f630197f4'
src=Path('/data/avsynth/state/frame_screen')/JOB
out=Path('RO-'+JOB)
rows=json.load(open(src/'rows.json'))
names={r[1]:r[2] for r in list(csv.reader(open('taxonomy.csv',encoding='utf-8-sig')))[1:]}
codes=list(names)
def prepare(strict=True):
 D=[];crops=[];feat=[]
 for start in range(0,len(rows),32):
  f=out/(str(start)+'.json')
  if not f.exists():
   if strict:raise ValueError('not complete')
   break
  results=json.load(open(f))
  with np.load(f.with_suffix('.npz')) as z:
   images=z['images'];X=z['X']
   assert len(images)==len(results)==len(X)
   feat.append(X);crops.extend(images)
  for i,j,o,c,p in results:
   r=rows[i];box=r['hits'][j]['box']
   D.append([i,j,codes.index(o),codes.index(p['semantic']),int(p['review']),box,p['source']])
 if strict:assert [(v[0],v[1]) for v in D]==[(i,j) for i,r in enumerate(rows) for j in range(len(r['hits']))]
 return D,np.array(crops),np.vstack(feat)
def stats(D):
 print('total',len(D),'changed',sum(a!=b for i,j,a,b,*_ in D),'frames',len({i for i,j,a,b,*_ in D if a!=b}))
 for q in [6,3,30,20,21,35,36,5,7,24,25]:
  print(names[codes[q]],sum(a==q for i,j,a,b,*_ in D),sum(b==q for i,j,a,b,*_ in D),sum(b==q and a!=b for i,j,a,b,*_ in D))
 print(collections.Counter((a,b) for i,j,a,b,*_ in D if a!=b).most_common(25))
def contact(crops,ids,path,w=64):
 sheet=np.zeros(((len(ids)+11)//12*(w+15),12*(w+2),3),np.uint8)
 for pos,id in enumerate(ids):
  x=pos%12*(w+2);y=pos//12*(w+15)
  sheet[y:y+w,x:x+w]=cv2.resize(crops[id],(w,w))
  cv2.putText(sheet,str(id),(x+1,y+w+12),0,.4,(255,255,255),1)
 if len(ids):cv2.imwrite(str(path),sheet)
if __name__=='__main__':
 import sys
 strict='full' in sys.argv
 D,crops,X=prepare(strict);stats(D)
 focus=[6,3,30,20,21,35,36]
 ids=sorted([i for i,r in enumerate(D) if r[2]!=r[3] and (r[2] in focus or r[3] in focus)],key=lambda i:(D[i][3],i))
 contact(crops,ids[:144],out/'first.jpg')
 print('focus changes',len(ids))
 for name in ('ad','rock','cona'):
  m=np.load('semantic35.npz');z=X-m['mu'];z/=np.linalg.norm(z,axis=1,keepdims=True).clip(1e-8)
  v=z@m['prototypes'][['ad','rock','cona'].index(name)]
  q=np.argsort(-v)[:12];contact(crops,q,out/(name+'.jpg'))
  print(name,[(int(i),round(float(v[i]),2),D[i][2:4]) for i in q[:5]])
 if not strict:sys.exit()
 with open(out/'boxes.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['编号','任务行','框号','旧版','新语义','兼容编码','变化','建议复核','来源','左','上','右','下','原图文件名','SHA256'])
  for idx,(i,j,a,b,r,box,tag) in enumerate(D):
   w.writerow([idx,i+1,j+1,names[codes[a]],names[codes[b]],codes[b] if b<35 else 'Other',int(a!=b),r,tag,*box,Path(rows[i]['path']).name,rows[i]['sha256']])
 with open(out/'counts.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f);w.writerow(['类别','旧版框','新版框','新增','移出','新版涉及帧'])
  for q,c in enumerate(codes):
   w.writerow([names[c],sum(a==q for i,j,a,b,*_ in D),sum(b==q for i,j,a,b,*_ in D),sum(b==q and a!=b for i,j,a,b,*_ in D),sum(a==q and a!=b for i,j,a,b,*_ in D),len({i for i,j,a,b,*_ in D if b==q})])
 with zipfile.ZipFile(out/'comparison.zip','w',zipfile.ZIP_DEFLATED) as z:
  for n in ['boxes.csv','counts.csv']:z.write(out/n,n)
 imgs=[]
 for i in range(0,len(D),100):
  tile=np.zeros((800,800,3),np.uint8)
  for j,a in enumerate(crops[i:i+100]):tile[j//10*80:j//10*80+80,j%10*80:j%10*80+80]=a
  imgs.append(base64.b64encode(cv2.imencode('.jpg',tile,[cv2.IMWRITE_JPEG_QUALITY,85])[1]).decode())
 obj=dict(D=D,labels=list(names.values()),images=imgs,files=[[Path(r['path']).name,r['sha256']] for r in rows])
 (out/'data.local').write_text(json.dumps(obj,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c'))
 print('saved')
