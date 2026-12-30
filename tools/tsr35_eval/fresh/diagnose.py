from weakcheck import *
W='E_SIGN_PEDESTRIAN_ZONE_END'
xs=load('oracle-keys.json')
a=dict(np.load('oracle.npz'))
for k in ['real','extended','control']:
 a[k]=np.mean([a[k+str(j)] for j in range(1501,1504)],axis=0)
j=CODES.index(W)
for cc in ['FR','IT','SE']:
 ids=[i for i,r in enumerate(xs) if r[3]==W and r[1]==cc]
 sc={k:v[ids] for k,v in a.items()}
 b=[xs[i][2] for i in ids]
 y=recognize(sc,b,'fusion-guard')
 first=recognize(sc,b,'fusion')
 print(cc,len(ids),'fusion',Counter(first),'guard',Counter(y))
 print('extended top',Counter(CODES[v.argmax()] for v in sc['extended']),'p>=.55',sum(sc['extended'][:,j]>=.55),'weak>=.45',sum(np.minimum(sc['weak0'][:,10],sc['weak1'][:,10])>=.45))
print('reasons',Counter((x[1],x[4]) for x in load('oracle-scores.json') if x[0]==W))
