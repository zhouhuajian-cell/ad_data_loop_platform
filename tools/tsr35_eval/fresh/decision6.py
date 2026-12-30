from targets6 import targets
def decide(prev,q,s):
 key,confidence,lead,near,margin=s
 if prev=='E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_END' and key==targets[7] and lead>.17 and near>.84 and margin>.06:return key
 if prev not in [None,'Other',*targets]:return prev
 if prev==key:return prev
 if prev in targets and (targets.index(prev)//2!=targets.index(key)//2 or lead<.18 or margin<.09):return prev
 if key in targets[4:6] and near<.72:return prev
 if q<.6 and not (q>=.12 and near>.85 and lead>.25 and margin>.12):return prev
 if (confidence>.25 and lead>.07 and near>.73 and margin>.06) or (confidence>.44 and lead>.22 and margin>.08 and near>.60):return key
 return prev
def resolve(hits):
 # Replace a redundant inner symbol only when the complete plate is supported.
 for b,q,orig,label,reason in hits:
  if label not in targets or reason!='zone6':continue
  l,t,r,u=b
  for item in hits:
   if item[3]!='Other':continue
   x,y,z,v=item[0]
   area=(z-x)*(v-y)
   inter=max(0,min(z,r)-max(x,l))*max(0,min(v,u)-max(y,t))
   if .17*(r-l)*(u-t)<area<.72*(r-l)*(u-t) and inter>.92*area:
    item[3]=None
def complete(new,items,values,iou):
 # Never create a duplicate when the detector already found the entire sign.
 for (sha,j,b,group),s in zip(items,values):
  if not s or targets.index(s[0])//2!=group:continue
  key,conf,lead,near,delta=s
  if conf<.30 or near<.8 or delta<.18 or (lead<.05 and delta<.22):continue
  src=new[sha][j]
  if src[3]!='Other':continue
  if any(z[3] not in [None,'Other'] and iou(z[0],b)>.32 for z in new[sha]):continue
  src[0]=b;src[3]=key;src[4]='zone6'
