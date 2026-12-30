from decision8 import *
def direction(label,q,p,visual):
 # Square blue pedestrian-zone family. No positive start inference on gray, faded or dark striped signs.
 group,start,end,lead=p
 red,dark,blue=visual
 if group!=2 or lead<.38 or q<.80 or label not in (targets[4],targets[5]):return label
 if red>.36 and end>.28 and blue>.16:return targets[5]
 if blue>.63 and red<.035 and dark<.31 and start>.25 and start+end>.67:return targets[4]
 return label
