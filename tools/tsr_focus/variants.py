import cv2,json
from pathlib import Path
for name,pre,b in [('ad','3a57',(270,219,293,242)),('rock','e4eb',(436,178,457,198)),('cona','6a3e',(57,51,96,91))]:
 im=cv2.imread(str(next(Path('.').glob('codex-clipboard-'+pre+'*'))))
 x,y,r,b=b
 for pad in [1,3,5,7]:
  for off in [-2,0,2]:
   cv2.imwrite('crop/var_'+name+'_'+str(pad)+'_'+str(off)+'.png',im[y-pad+off:b+pad+off,x-pad:r+pad])
