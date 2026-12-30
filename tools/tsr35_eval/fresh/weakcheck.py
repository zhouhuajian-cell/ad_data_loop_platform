from specialist import *
from proposals import batches
def hints(x,model,sc):
 a=normalize(x-model['mean']);p=np.c_[a,np.ones(len(x),'f')]@model['beta']
 sim=a@model['aux'].T
 out=[]
 for i,v in enumerate(p):
  j=int(v.argmax()); cls=CODES[j]
  if cls not in WEAK:out.append(None);continue
  vote=sc['support'][i,LABELS.index(cls)]
  out.append([cls,float(v[j]),float(v[j]-np.partition(v,-2)[-2]),float(sim[i,model['labels']==j].max(initial=0)),float(sim[i,model['labels']!=j].max(initial=0)),float(vote),float(sc['probe'][i,j]),float(sc['fusion'][i,j])])
 return out
def main():
 model=dict(np.load('expert2.npz'))
 out=[]
 for key in ['cal','hold','extended','auxiliary','site']:
  for r,t,sc,imgs,x in batches(key):
   if not r['boxes']:continue
   old=compute(r,sc,imgs,x,model)
   cues=hints(x,model,sc)
   for b,q in r['M']:
    j=r['boxes'].index(b)
    if old[j][0]!='Other' or not cues[j]:continue
    ov,truth=max([(iou(b,u[0]),u[1])for u in t['gt']]+[(0.,'missing')])
    out.append([key,truth if ov>=.50 else 'missing',b,q,old[j][1],*cues[j]])
  print(key,len(out),flush=True)
 Path('dev-check.json').write_text(json.dumps(out))
if __name__=='__main__':main()
