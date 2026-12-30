from train2 import *
def run():
 v=Path('versions')/read('candidate.json')['version']
 w=np.load(v/'model.npy');old=previous()
 output=[['date','category','arm','tp','fp','fn','P','R','F1']]
 for k in ['test03','test05']:
  rs,x=rows(k)
  z,y,det=selection(k,rs,x)
  base=z@old[:,:-2].T+old[:,-2]
  rank=z@w[:,:1152].T+w[:,1152]+det*w[:,1153]
  oldpass=base>=w[:,1154];newpass=rank>=w[:,1156]
  for arm,rule in [('v1',oldpass),('v2',newpass),('union',oldpass|newpass),('guard',oldpass|newpass|(det>=.35))]:
   for j,c in enumerate(classes):
    ok=y[:,j]>=0;gt=y[ok,j];pred=rule[ok,j]
    t=int(gt[pred].sum());f=int(pred.sum())-t;n=int(gt.sum())-t
    output.append([k,c,arm,t,f,n,t/(t+f) if t+f else None,t/(t+n) if t+n else None,2*t/(2*t+f+n) if t+f+n else None])
 for arm in ('v1','v2','union','guard'):
  t,f,n=np.sum([r[3:6] for r in output[1:] if r[2]==arm],axis=0)
  print(arm,t,f,n,round(t/(t+f),3),round(t/(t+n),3))
 buf=io.StringIO();csv.writer(buf).writerows(output)
 output=v/'exploratory.csv'
 raw=buf.getvalue().encode('utf-8-sig')
 if not output.exists():
  with output.open('xb') as f:f.write(raw)
 assert output.read_bytes()==raw
 dump(v/'extension.json',dict(note='Post hoc diagnostic. Same dates. No promotion.',code=hashfile(__file__),report=hashfile(output),version=v.name))
if __name__=='__main__':run()
