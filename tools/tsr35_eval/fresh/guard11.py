from gate10 import *
def divider(tile):
 # Compare the vertical white divider with the two blue regions beside it.
 b,g,r=cv2.resize(tile,(48,48)).astype('f').transpose(2,0,1)
 y=np.arange(11,37);peak=0
 for slope in (-.4,-.25,-.12,0,.12,.25,.4):
  for bias in range(18,31):
   x=np.rint((y-24)*slope+bias).astype(int)
   middle=np.maximum.reduce([g[y,x+i] for i in [-1,0,1]])
   delta=middle-np.maximum(g[y,x-4],g[y,x+4])
   peak=max(peak,(delta>np.maximum(12,middle*.15)).mean())
 return float(peak)
def bike_check(before,after,img,score):
 if after!=targets[6]:return after
 a=cv2.resize(img,(48,48))
 b,g,r=a.astype('f').transpose(2,0,1)
 y,x=np.mgrid[:48,:48];outer=((x-24)**2+(y-24)**2)>15**2
 red=(r>g*1.35+8)&(r>b*1.27+7)
 if red[outer].mean()>.13 or divider(a)>.65:return 'Other' if before==after else before
 if before!=after and score<.25:return before
 return after
def repair(hits,items,m,old):
 for (sha,j,b),s,t in zip(items,m,old):
  if not s or not t or s[0]!=t[0] or s[0] not in [targets[1],targets[5]]:continue
  if s[1]<.33 or t[1]<.30 or max(s[2],t[2])<.04:continue
  row=hits[sha][j]
  if row[3]=='max_speed':
   if s[0]!=targets[1] or s[1]<.42 or s[2]<.14:continue
  elif row[3] not in (None,'Other',s[0]):continue
  if any(i!=j and r[3] not in (None,'Other') and overlap(r[0],b)>.45 for i,r in enumerate(hits[sha])):continue
  if row[3]==s[0] and s[0]==targets[1]:continue
  if row[4]=='expanded':continue
  row[0]=b;row[3]=s[0];row[4]='expanded'
