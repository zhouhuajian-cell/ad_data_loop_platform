from ro_report import *
D,crops,X=prepare()
for label in [6,3,30,20,21,35,36]:
 idx=[i for i,r in enumerate(D) if label in r[2:4]]
 print(label,len(idx))
 for j in range(0,len(idx),144):contact(crops,idx[j:j+144],out/('label%d-%d.jpg'%(label,j)),54)
for i,j in enumerate(['ad','rock','cona']):
 m=np.load('semantic35.npz');z=X-m['mu'];z/=np.linalg.norm(z,axis=1,keepdims=True).clip(1e-8);v=z@m['prototypes'][i]
 top=np.argsort(-v)[:24];contact(crops,top,out/('near_'+j+'.jpg'))
print('cross',[(n,r[2:5]) for n,r in enumerate(D) if r[2]!=r[3] and (3 in r[2:4] or 30 in r[2:4] or 6 in r[2:4])][:30])
