from stage3 import *
import collections,sqlite3,urllib.request
sys.path.extend([str(P/'dashboard'),str(T)])
import bridge,frame_screen as screen,frame_results,frame_delivery
import rc3_live as live
def check(job,remote=False):
 root=D/job if remote else W/job
 if not remote:
  for name in ('status.json','config.json','rows.json','approved.json'):
   copy(D/job/name,root/name)
 state=json.loads((root/'status.json').read_bytes())
 rows=json.loads((root/'rows.json').read_bytes())
 assert state['state']=='review' and state['matched']==len(rows)
 with sqlite3.connect((root/DB).as_uri()+'?mode=ro&immutable=1',uri=True) as db:
  assert db.execute('pragma integrity_check').fetchone()==('ok',)
  assert not db.execute("select 1 from sqlite_master where name='aux'").fetchone()
  meta={k:json.loads(v) for k,v in db.execute('select name,value from metadata')}
  data=dict(db.execute('select id,result from predictions'))
 b=meta['binding'];p=meta['progress']
 assert b['version']==live.VERSION and b['job']==job and b['weights_digest']==sha(W/'manifest.json')
 assert b['detector']==state['config']['tsr_route']['sha256'] and len(b['classes'])==35
 assert p['completed'] and not p['errors'] and len(data)==len(rows)
 byframe=collections.Counter();det=collections.Counter();changes=collections.Counter()
 for row in rows:
  hits=json.loads(data[live.token(row)])
  assert len(hits)==len(row['hits'])
  for hit,src in zip(hits,row['hits']):
   assert hit['review_box']==src['box'] and hit['fine_model']==live.VERSION and hit['fine_code'] in b['classes']
   det[hit['fine_code']]+=1
   if hit['fine_decision']=='semantic35_rc3_recovery':
    assert hit['needs_review']
    changes[hit['fine_code']]+=1
  byframe.update({v['fine_code'] for v in hits}-{'Other'} or {'Other'})
 assert sum(changes.values())==p['recovered']
 print(job,len(rows),sum(det.values()),'recovered',changes,'Other',byframe['Other'],flush=True)
 if job==RO:assert byframe['Other']==3932 and p['recovered']==110
 detail=frame_results.fast_detail(screen,root,1,'Other','score_desc')
 assert detail['filtered']==byframe['Other'] and detail['fine35']['version']==live.VERSION
 assert all(detail['label_counts'][k]==byframe[k] for k in b['classes'])
 assert all(h['fine_code']=='Other' for r in detail['rows'] for h in r['hits'])
 for label in ['WARNING_WINDINGROAD','Ban_Overtaking','Other']:
  assert len(frame_delivery.candidates(screen,root,state['config'],label))==byframe[label]
 country='RO' if job==RO else 'ID'
 sim=bridge.build_candidates(root,country)
 assert sim['model']==live.VERSION and not sim['records']
 print('review, delivery, simulation checks passed',byframe['WARNING_WINDINGROAD'],byframe['Ban_Overtaking'],flush=True)
 if remote:
  for tag in ['WARNING_WINDINGROAD','Ban_Overtaking','Other']:
   with urllib.request.urlopen('http://localhost:8010/api/frame-screen?id='+job+'&sort=score_desc&filter_label='+tag,timeout=35) as r:
    result=json.load(r)['job']
   assert result['filtered']==byframe[tag] and result['fine35']['version']==live.VERSION and result['fine35']['completed']
   assert result['fine35']['classified']==sum(det.values())
  print('8010 OK')
if __name__=='__main__':
 live.validate()
 check(sys.argv[1],'live' in sys.argv)
