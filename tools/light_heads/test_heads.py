import unittest,tempfile,os,contextlib
from pathlib import Path
import numpy as np
from heads import *
from approved import partition
from train import validate,put,restore
class Ranker(unittest.TestCase):
    def setUp(self):
        self.x=np.array([[1.,1,0],[2,1,0],[-1,0,1],[-2,0,1]])
        self.y=np.array([[1],[1],[0],[0]])
        self.cfg=dict(regularization=3,min_train_pos=2,min_train_neg=2,classes=['truck'],mix_weights=[0,.5,1])
        self.prompt=np.array([[-1,0,0]])
    def model(self,y=None,v=None):
        return fit(self.x,self.y if y is None else y,self.x,self.y if v is None else v,self.prompt,self.cfg)
    def test_fit(self):
        w,r=self.model()
        self.assertTrue(r[0]['trained'])
        self.assertGreater(r[0]['mix'],0)
        self.assertGreater(predict(self.x,w)[1,0],predict(self.x,w)[2,0])
    def test_determinism(self):np.testing.assert_equal(self.model()[0],self.model()[0])
    def test_no_eval_training(self):
        w1,_=self.model();w2,_=self.model(v=1-self.y)
        np.testing.assert_equal(w1[:,1,:-1],w2[:,1,:-1])
    def test_missing(self):
        y=self.y.copy();y[0,0]=-1
        w,r=self.model(y=y)
        self.assertFalse(r[0]['trained'])
        np.testing.assert_equal(w[0,2],w[0,0])
    def test_no_dev(self):
        w,r=self.model(v=np.zeros_like(self.y))
        self.assertTrue(np.isnan(w[0,2,-1]));self.assertEqual(r[0]['mix'],0)
    def test_metric(self):
        a=metrics(np.array([1,0,1]),np.array([.8,.7,.2]),.5)
        self.assertEqual((a['tp'],a['fp'],a['fn'],a['hits']),(1,1,1,1))
        self.assertAlmostEqual(a['ap'],5/6)
    def test_ties(self):self.assertEqual(average_precision(np.array([0,1]),np.ones(2)),.5)
    def test_invalid(self):
        with self.assertRaises(ValueError):unit(np.zeros((1,3)))
        with self.assertRaises(ValueError):unit(np.array([[np.nan]]))
    def test_guard(self):
        r=dict(idx=0,h='a',seg='s_002',path='/mnt/logs_new/AT/2M/i.jpg',split='train')
        with self.assertRaises(ValueError):validate(dict(rows=[r],held=['s_0']))
        with self.assertRaises(ValueError):validate(dict(rows=[r,dict(r,idx=1,h='b',seg='s_001',split='test')],held=[]))
        with self.assertRaises(ValueError):validate(dict(rows=[r,dict(r,idx=1)],held=[]))
    def test_immutable(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'x';put(f,b'old');put(f,b'old')
            with self.assertRaises(ValueError):put(f,b'new')
    def test_gate(self):
        row=dict(sha='a',arm='car',country='AT',source='human',reviewer='test',complete=['car'],scope='near-v1',
                 ignore=[],segment='s_001',gt=[],approve_training=True,revision=1)
        self.assertFalse(any(r[2]=='train' for r in partition({'a':row},[],['car'])))
        audit=dict(row,sha='b',arm='random',segment='s_002')
        self.assertEqual(partition({'a':row,'b':audit},[row,audit],['car']),[('b','AT','test',[0])])
        self.assertEqual(partition({'a':dict(row,source='assistant_visual')},[row],['car']),[])
    def test_mismatch(self):
        with self.assertRaises(ValueError):predict(np.ones((1,2)),self.model()[0])
if __name__=='__main__':unittest.main()
