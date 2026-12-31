import numpy as np
C=['E_SIGN_PROHIBITION_SPEED_LIMIT_ZONE_CANCEL','E_SIGN_GUIDE_UNNUMBERED_HIGHWAY_START','Ban_Stop','Warning_Child','Warning_ConstructionSign']
def norm(x):
 return x/np.maximum(1e-6,np.linalg.norm(x,axis=-1,keepdims=True))
def predict(X,old,model):
 z=norm(X-model['mean'])
 s=z@model['weight']+model['bias']
 # Only recover rejected predictions or suppress verified confusions.
 result=old.astype('<U90').copy()
 winner=s.argmax(1);top=s.max(1);margin=top-np.partition(s,-2,axis=1)[:,-2]
 for i,c in enumerate(C):
  choose=(old=='Other')&(winner==i)&(top>=model['cuts'][i])&(margin>.20)
  result[choose]=c
 if 'zone' in model:
  # Ambiguous start/end requires two independent scores and a matching CONA layout.
  check=(old=='Other')&(winner==0)&(top>.41)&(margin>.13)&((z@model['zone'])>.34)
  result[check]=C[0]
 # A compact bank of hard negatives protects non-target classes.
 if 'guard' in model:
  eligible=np.where((old=='Other')&(result!='Other'))[0]
  if len(eligible):
   votes=z[eligible]@model['guard']+model['intercept']
   for a,j in enumerate(eligible):
    label=winner[j]
    if votes[a,label]<model['floor'][label] or (label==4 and s[j,5]>.12):result[j]='Other'
 rock=(winner==5)&(top>.25)&(margin>.07)
 if 'cliff' in model:
  rock |= ((z@model['cliff'])>.79)&(s[:,5]>.10)&(s[:,4]<.33)
  rock |= (s[:,5]>.30)&(s[:,5]>s[:,4]+.1)&(s[:,3]<.4)
 result[rock&np.isin(old,C[3:])]='Other'
 logo=(z@model['logo']>.79)&(s[:,2]<.55)
 if 'triangle' in model:
  votes=z@model['triangle']+model['tri_bias']
  for j in (3,4):
   v=votes[:,j-3]
   weak=(v<.45)|(v<votes[:,2]+.25)
   result[(old=='Other')&(result==C[j])&weak]='Other'
  result[logo&(result=='Ban_NoEntry')]='Other'
 result[logo&(old==C[2])]='Other'
 return result,s
