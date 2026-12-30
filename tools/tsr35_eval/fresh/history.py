from expert import *
from proposals import batches
from PIL import Image,ImageDraw
def collect():
 model=dict(np.load('expert.npz'));a=[]
 for r,t,sc,im,x in batches('site'):
  gt=[g for g in t['gt'] if g[1] in WEAK]
  if not gt or not len(r['boxes']):continue
  predictions=compute(r,sc,im,x,model)
  for b,lab,*_ in gt:
   ov,j=max((iou(b,u),j) for j,u in enumerate(r['boxes']))
   if ov<.5:continue
   a.append((lab,im[j],predictions[j],sc['ridge'][j],sc['support'][j],r['country']))
 for k in WEAK:
  rows=[r for r in a if r[0]==k];print(k,len(rows),Counter(p[2][0] for p in rows),Counter(CODES[p[3].argmax()] for p in rows))
 im=Image.new('RGB',(960,400),'#eeeeee')
 d=ImageDraw.Draw(im)
 for j,k in enumerate(WEAK):
  for i,r in enumerate([x for x in a if x[0]==k][:12]):
   im.paste(Image.fromarray(r[1][:,:,::-1]).resize((76,76)),(i*80,j*100))
   d.text((i*80,j*100+78),r[-1]+' '+str(round(r[3][CODES.index(k)],2)),fill='black')
 im.save('old-weak.jpg')
collect()
