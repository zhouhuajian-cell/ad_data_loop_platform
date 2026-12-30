import cv2,numpy as np,json
from pathlib import Path
cv2.setNumThreads(1)
p=Path('/mnt/logs_new/018_LYNK01-001/overseas/Europe/FR/20261126/Vin_device_2M/cam_st_x2f_front')
rows=[]
dirs=sorted(p.glob('M57*'))
print(len(dirs))
for d in dirs[::max(1,len(dirs)//30)][:30]:
 files=sorted(d.glob('*.jpg'),key=lambda f:int(f.name.split('_')[1]))
 for f in files[100::200][:3]:
  im=cv2.imread(str(f))
  if im is None:continue
  h,w=im.shape[:2]
  m=cv2.inRange(cv2.cvtColor(im[:int(.77*h)],cv2.COLOR_BGR2HSV),(92,85,45),(132,255,255))
  for c in cv2.findContours(cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)[0]:
   x,y,a,b=cv2.boundingRect(c)
   if min(a,b)<14 or max(a,b)>210 or not .7<a/b<1.4 or cv2.contourArea(c)<.45*a*b:continue
   rows.append([str(f),[x,y,x+a,y+b]])
   cv2.imwrite('v17/t%d.jpg'%len(rows),cv2.resize(im[max(y-3,0):y+b+3,max(x-3,0):x+a+3],(70,70)))
  print(d.name[-3:],f.name,len(rows))
  Path('v17/route.local').write_text(json.dumps(rows))
