from stage_live import *
import sqlite3,cv2,time,numpy as np
sys.path.insert(1,str(T))
import release_head as head
import candidate
def token(row):
 return row['sha256']+':'+hashlib.sha256(json.dumps([h['box'] for h in row['hits']],separators=(',',':')).encode()).hexdigest()
def check():
 assert sha(D/'rows.json')=='dec11ad2497415293f5f35499b874286168f0239042b6a034c5f0d051b50333e'
 assert sha(D/DB)==sha(R/'before.db')
 assert sha(D/'approved.json')==sha(R/'before-approved.json')
 state=json.loads((D/'status.json').read_bytes())
 assert state['id']==JOB and state['state']=='review'
 assert not any((D/n).exists() for n in ['tsr-human.sqlite3','review-corrections-v1.json','face-review.json','excluded.json',DB+'-wal',DB+'-journal'])
 return state
def main():
 start=time.monotonic();cv2.setNumThreads(1)
 state=check()
 rows=json.loads((D/'rows.json').read_bytes())
 ref=json.loads((RO/'rc2/pred.json').read_bytes())
 assert len(rows)==7932 and len(ref)==20289
 assert not (R/'candidate.db').exists()
 shutil.copy2(R/'before.db',R/'candidate.db')
 db=sqlite3.connect('candidate.db')
 meta={k:json.loads(v) for k,v in db.execute('select name,value from metadata')}
 b=meta['binding'];assert b['version']=='rc16sem-lite-v3' and b['job']==JOB and b['detector']==state['config']['tsr_route']['sha256']
 assert len(b['classes'])==35 and b['review_only'] and meta['progress']['completed']
 codes=head.weights()[0].codes
 assert set(codes[:35])==set(b['classes'])
 pred=dict(db.execute('select id,result from predictions'))
 assert len(pred)==len(rows)
 n=0;counts={};diff=0
 for startrow in range(0,len(rows),32):
  with np.load(RO/(str(startrow)+'.npz')) as a:
   X=a['X'];ims=a['images']
  entries=json.loads((RO/(str(startrow)+'.json')).read_bytes())
  old=[];rc1=[];prior=[];ids=[]
  for i,row in enumerate(rows[startrow:startrow+32],startrow):
   key=token(row);pr=json.loads(pred[key])
   assert len(pr)==len(row['hits'])
   ids.append((key,len(pr)))
   for j,p in enumerate(pr):
    ri,rj,c,score,prev=entries[len(old)]
    assert (ri,rj,c)==(i,j,p['fine_code']) and p['review_box']==row['hits'][j]['box']
    assert p['fine_model']==b['version'] and not p.get('manual_label')
    prior.append(p);old.append(codes.index(c));rc1.append(codes.index(prev['semantic']))
  assert len(ims)==len(old)==len(X)==len(entries)
  out=head.decide(X,ims,prior,np.array(old),np.array(rc1))
  assert len(out)==len(old)
  for r,i in zip(out,old):
   j=codes.index(r['semantic_code'])
   assert j==ref[n][0],(n,j,ref[n])
   counts[j]=counts.get(j,0)+1;diff+=int(j!=i);n+=1
  k=0
  for key,size in ids:
   db.execute('update predictions set result=? where id=?',(json.dumps(out[k:k+size],ensure_ascii=False),key));k+=size
  if startrow%1024==0:print('processed',startrow,n)
 assert n==len(ref)
 b.update(version=head.VERSION,base_version='rc16sem-lite-v3',weights_digest=sha(R/'manifest.json'))
 meta['progress'].update(updated=time.strftime('%F %T'),elapsed_s=round(time.monotonic()-start,2),mode='lite',reused_features=True)
 for k in ['binding','progress']:db.execute('update metadata set value=? where name=?',(json.dumps(meta[k]),k))
 db.commit();assert db.execute('pragma integrity_check').fetchone()==('ok',);db.close()
 print('OK',n,diff,counts,sha(R/'candidate.db'))
if __name__=='__main__':main()
