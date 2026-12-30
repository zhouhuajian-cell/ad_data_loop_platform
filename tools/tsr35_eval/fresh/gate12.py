from guard11 import *
def german_bike(before,after,img,f,pair,q):
 if before not in (targets[6],'Other',None) or after not in (targets[6],'Other',None):return after
 red,dark,blue=evidence(img,[0,0,img.shape[1],img.shape[0]])
 g,start,end,lead=pair
 support=g==3 and start>.36 and start-end>.24 and blue>.17 and red<.10 and q>=.70
 if support and (f>.72 or (f>.40 and lead>.12 and divider(img)<.56)):
  after=targets[6]
 if after!=targets[6]:return after
 sep=divider(img)
 if (sep>.58 and f<.60) or (blue<.10 and f<.50):return 'Other' if before else None
 if support and f>.72 and sep<.72:return after
 return bike_check(before,after,img,f)
