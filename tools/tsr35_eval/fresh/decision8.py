from decision6 import decide,resolve,complete
from pair7 import *
def paired(prev,q,s,p,visual):
 base=decide(prev,q,s) if s else prev
 if base!=prev:return base
 group,start,end,lead=p
 red,dark,blue=visual
 if lead<.12 or start+end<.37 or q<.4:return prev
 if prev not in [None,'Other','E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_END','E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_START']:return prev
 if prev and 'HIGHWAY' in prev and (group!=3 or lead<.38):return prev
 if group==0 and blue>.2:return prev
 if group>0 and blue<.12:return prev
 if group==0 and blue>.075 and red<.2:return prev
 if group==0 and end>.35 and end>start+.16 and lead>.20 and blue<.07 and red<.10:
  return targets[1]
 if group==3 and blue>.30 and start>.4 and start>end+.12 and red<.06 and dark<.22 and lead>.3 and q>.88:
  return targets[6]
 if group==3 and start+end<.65:return prev
 stripe=red>.33 or (group==0 and dark>.42)
 if stripe and end>=.21 and end>start+.045:
  return targets[group*2+1]
 if not stripe and red<.16 and dark<.32 and lead>.28 and start>.29:
  if group==2 and start+end>.68 and blue>.5 and q>.84:return targets[4]
  if start>end+.09 and (group!=3 or start>.60):return targets[group*2]
 return prev
def overlap(a,b):
 l,t,r,u=a;x,y,z,v=b
 return max(0,min(r,z)-max(l,x))*max(0,min(u,v)-max(t,y))/max(1,min((r-l)*(u-t),(z-x)*(v-y)))
def second_pass(hits,proposals):
 for j,pred in sorted(proposals,key=lambda item:-hits[item[0]][1]):
  candidate=hits[j]
  if candidate[3] not in ['Other',None,'E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_END','E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_START']:continue
  b=candidate[0]
  if any(k!=j and z[3] in targets and overlap(z[0],b)>.55 for k,z in enumerate(hits)):continue
  if pred in targets[4:6] and any(k!=j and z[1]>.1 and z[0][3]<=b[1]+.20*(b[3]-b[1]) and b[1]-z[0][3]<.35*(b[3]-b[1]) and abs((b[0]+b[2]-z[0][0]-z[0][2])/2)<.3*(b[2]-b[0]) for k,z in enumerate(hits)):continue
  candidate[3]=pred;candidate[4]='zone6'
