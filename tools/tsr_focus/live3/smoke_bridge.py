from stage3 import *
import tempfile,sqlite3
sys.path.extend([str(T),str(P/'dashboard')])
import bridge,rc3_live
def test(k,country):
 # Build an in-memory plan only. The review marker is a private fixture.
 using=W/k
 with tempfile.TemporaryDirectory(dir=W) as tmp:
  fixture=Path(tmp)/k;fixture.mkdir()
  for name in ['rows.json','status.json','config.json',DB]:copy(using/name,fixture/name)
  rows=json.load(open(fixture/'rows.json'))
  with sqlite3.connect((fixture/DB).as_uri()+'?mode=ro&immutable=1',uri=True) as db:
   recs=dict(db.execute('select id,result from predictions'))
  def pick(row):
   return any(h.get('fine_decision')=='semantic35_rc3_recovery' for h in json.loads(recs[rc3_live.token(row)]))
  keys=[r['sha256'] for r in rows[:3]]+[r['sha256'] for r in rows if pick(r)][:10]
  (fixture/'approved.json').write_text(json.dumps(keys))
  plan=bridge.build_candidates(fixture,country)
  print('in-memory',country,plan['model'],len(keys),plan['summary'])
  assert plan['model']==rc3_live.VERSION
  assert all(r['fine_model']==rc3_live.VERSION for r in plan['records'])
  assert all(r['sha'] in keys for r in plan['records'])
  print([r['reason'] for r in plan['audit'] if r['reason']!='unapproved'][:4])
  return plan['summary']['eligible_boxes']
if __name__=='__main__':test(sys.argv[1],sys.argv[2])
