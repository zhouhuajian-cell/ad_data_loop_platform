import unittest,tempfile,os,json,sqlite3,contextlib,hashlib
from pathlib import Path
from cycle import training_candidates,ingest,VERS,CATS,PIN,read
from relay import init
class Lifecycle(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.addCleanup(self.tmp.cleanup)
  self.addCleanup(os.chdir,os.getcwd());os.chdir(self.tmp.name)
  for d in ('review','results','images','human','inbox','alerts'):Path(d).mkdir()
  self.db=sqlite3.connect(':memory:');self.addCleanup(self.db.close);init(self.db)
  self.sha=hashlib.sha256(b'example').hexdigest()
  self.r=dict(sha=self.sha,country='RO',segment='unit-a',arm='random')
  self.put('panel.json',dict(rows=[self.r]));self.put('supp.json',dict(rows=[]))
  (Path('images')/(self.sha+'.jpg')).write_bytes(b'example')
  self.put('results/'+self.sha+'-960.json',dict(sha=self.sha,weights=PIN,imgsz=960,boxes=[['truck',.95,[0,0,60,80]]]))
  self.a=dict(self.r,scope='near-v1',source='human',reviewer='test-only',run=VERS,revision=1,withdrawn=False,complete=CATS,gt=[['car',[0,0,60,80]]],ignore=[])
 def put(self,name,data):Path(name).write_text(json.dumps(data))
 def sync(self):
  self.put('inbox/sample.json',self.a);ingest(self.db)
  return list(self.db.execute("select kind,payload from current_feedback order by kind"))
 def test_cycle(self):
  self.assertEqual(ingest(self.db),(0,1))
  items=self.sync();self.assertEqual([k for k,_ in items],['FN','FP'])
  self.assertTrue(all(not json.loads(p)['training_eligible'] for _,p in items))
  self.assertEqual(self.sync(),items)
  self.a.update(revision=2,gt=[['truck',[0,0,60,80]]])
  self.assertEqual(self.sync(),[])
  self.assertEqual(self.db.execute('select count(*) from events').fetchone()[0],2)
  self.a.update(revision=3,withdrawn=True);self.sync()
  self.assertEqual(read('human/current.json')['verified_frames'],0)
 def test_reserve(self):
  a=dict(self.a,approve_training=True)
  self.assertEqual(training_candidates({self.sha:self.r},{self.sha:a}),[])
  dev=dict(self.r,arm='car')
  self.assertEqual(len(training_candidates({self.sha:dev},{self.sha:a})),1)
  self.assertEqual(training_candidates({self.sha:dev,'other':self.r},{self.sha:a}),[])
  self.assertEqual(training_candidates({self.sha:dev},{self.sha:dict(a,approve_training=False)}),[])
 def test_revision_rollback(self):
  self.a.update(revision=2);self.sync()
  self.a.update(revision=1,gt=[]);self.assertEqual(len(self.sync()),2)
  self.a.update(revision=2)
  with self.assertRaises(RuntimeError):self.sync()
 def test_no_partial_metrics(self):
  self.a['complete']=['car']
  with self.assertRaises(ValueError):self.sync()
 def test_no_model_as_human(self):
  self.a['source']='assistant_visual'
  with self.assertRaises(ValueError):self.sync()
 def test_unrelated_country(self):
  self.a['country']='AT'
  with self.assertRaises(ValueError):self.sync()
 def test_drift(self):
  (Path('images')/(self.sha+'.jpg')).write_bytes(b'bad')
  with self.assertRaises(ValueError):self.sync()
if __name__=='__main__':unittest.main()
