from taxonomy import *
from panel import sheet
keys,info,X,old=readrows();m=np.load('base35.npz');sc=scores(unit(X-m['mu']),m['w'])
print(len(keys))
gallery=[]
for label in range(1,35):
 best={}
 for i,(folder,t,sha,box) in enumerate(info):
  if byname.get(folder)!=label:continue
  group=t//10
  value=sc[i,label]+.25*(old[i]==codes[label])+.06*box[4]
  if group not in best or value>best[group][0]:best[group]=(value,i)
 rank=[keys[i] for v,i in sorted(best.values(),reverse=True)]
 gallery.extend((rank[:6]+rank[6:][::max(1,(len(rank)-6)//4)][:4]+['blank']*10)[:10])
 print(label,len(best),sum(sc[i,label]>.3 for v,i in best.values()))
import cv2
cv2.imwrite('crop/blank.png',np.zeros((12,12,3),np.uint8))
def draw(num,rows):
 imgs=[]
 for j in range(0,len(rows),10):
  row=np.zeros((67,720,3),np.uint8)
  cv2.putText(row,str(j//10+num),(5,35),0,.8,(0,220,220),2)
  for a,key in enumerate(rows[j:j+10]):
   im=cv2.imread('crop/'+key+'.png');row[:64,50+67*a:114+67*a]=cv2.resize(im,(64,64))
  imgs.append(row)
 cv2.imwrite('proof'+str(num)+'.jpg',np.vstack(imgs))
draw(1,gallery[:170]);draw(18,gallery[170:])
Path('proof.local').write_text(json.dumps(gallery))
