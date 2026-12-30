from direction9 import *
focus=(targets[1],targets[5],targets[6])
def recovery(previous,prob,pair,visual,similarity):
 g,a,b,lead=pair
 red,dark,blue=visual
 if previous not in (None,'Other') or prob<.22 or g==1:return previous
 if lead<.12 or not similarity:return previous
 code,conf,gap,near,margin=similarity
 if code not in focus or code!=targets[2*g+int(b>a)]:return previous
 if g==0:
  # Require a neutral plate and evidence of cancellation, or a clearly visible slash.
  if prob<.55 or blue>.075:return previous
  if red>.29 and b>a+.06 and b>.26:return code
  if red<.08 and b>.34 and gap>.12 and lead>.20 and b>a+.14 and near>.39:return code
 if g==2:
  # A blue patch by itself cannot establish the end of a pedestrian zone.
  if blue<.09 or red<.12 or b<a+.08:return previous
  if prob<.55 and (lead<.32 or b<.42 or near<.56):return previous
  if b>.34 and (red>.26 or gap>.15) and near>.48:return code
 if g==3:
  if prob>=.70 and blue>.20 and red<.08 and dark<.28 and a>.33 and a>b+.08 and near>.4 and gap>.10 and lead>.19:return code
 return previous
