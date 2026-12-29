"""Counterfactual training invariants. No real assets or GPU required."""
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tools'))
import rc11_common as common
import rc11_mine as mine
import rc11_train as train
import rc11_forward as forward
import rc11_schedule as schedule


class TestStudy(unittest.TestCase):
    def test_paired_position_and_budget(self):
        core = ['full_%d'%i for i in range(32768)]
        controls = ['filler_%d'%i for i in range(24)]
        hard = [('hard_%d'%k,'control_%d'%k) for k in range(1060)]
        sim = [('sim_%d'%k,'real_%d'%k,k,0.) for k in range(1060)]
        result = schedule.construct(core,controls,hard,sim,random.Random(123))
        self.assertEqual(set(result),set('ABCD'))
        self.assertEqual(len(result['D']),34912)
        self.assertEqual(len(result['D'])*3//train.ACCUM,3273)
        for a,b,c,d in zip(*(result[arm] for arm in 'ABCD')):
            self.assertEqual(len({a[2],b[2],c[2],d[2]}),1)
            if a[2]=='core':
                self.assertEqual(a,b)
                self.assertEqual(a,c)
                self.assertEqual(a,d)
            elif a[2]=='target':
                self.assertEqual(a,b)
                self.assertEqual(c,d)
                self.assertEqual(c[0],'sim_%d'%a[1])
                self.assertTrue(a[0].startswith('real_'))
            else:
                self.assertEqual(a,c)
                self.assertEqual(b,d)
                self.assertNotEqual(a,b)
        self.assertEqual([n for n,i,s in result['A'] if s=='core'],core+controls)

    def test_ignore_unassigned_produces_zero_gradient(self):
        try:
            import torch
        except ImportError:
            self.skipTest('torch required')
        base = torch.nn.BCEWithLogitsLoss(reduction='none')
        wrapped = train.PartialBCE(base)
        x = torch.tensor([[[10.],[.87],[-4.],[.1]]], requires_grad=True)
        target = torch.tensor([[[0.],[.9],[0.],[.2]]])
        loss = wrapped(x,target)
        self.assertEqual(int(wrapped.assigned),2)
        loss.sum().backward()
        self.assertEqual(float(x.grad[0,0,0]),0.)
        self.assertEqual(float(x.grad[0,2,0]),0.)
        self.assertLess(float(x.grad[0,1,0]),0.)
        self.assertGreater(float(x.grad[0,3,0]),0.)
        with self.assertRaises(ValueError):
            wrapped(x.view(2,2,1),target.view(2,2,1))

    def test_no_background_for_synthetic(self):
        for idx,slot in [(-1,'core'),(0,'replay'),(1,'target')]:
            with self.assertRaisesRegex(ValueError,'supervision'):
                train.read({'kind':'sim'},idx,slot)
        with patch.object(train,'read_real',return_value=(b'data',[[1]*4,[2]*4])):
            self.assertEqual(train.read({'kind':'full'},1,'target'),(b'data',[[2]*4]))
            self.assertEqual(len(train.read({'kind':'full'},-1,'core')[1]),2)
            with self.assertRaisesRegex(ValueError,'missing'):
                train.read({'kind':'full'},2,'target')

    def test_padding_geometry_and_determinism(self):
        try:
            import cv2
            import numpy as np
        except ImportError:
            self.skipTest('opencv and numpy required')
        _,jpeg = cv2.imencode('.jpg',np.full((1080,1920,3),94,np.uint8))
        im,gt = train.augment(jpeg,[[.5,.5,.2,.4]],7,512)
        self.assertEqual(im.shape,(3,288,512))
        self.assertTrue(np.allclose(gt,[[.5,.5,.2,.4]]))
        im,gt = train.augment(jpeg,[[.5,.5,.2,.4]],997,320)
        self.assertEqual(im.shape,(3,192,320))
        self.assertTrue(np.allclose(gt,[[.5,.5,.2,.375]]))
        self.assertTrue(np.array_equal(im,train.augment(jpeg,[],997,320)[0]))

    def test_final_learning_rate(self):
        self.assertLess(train.rate(0),train.rate(95))
        self.assertAlmostEqual(train.rate(95),train.LR)
        self.assertAlmostEqual(train.rate(3272),train.LR*.14)
        self.assertTrue(all(train.rate(k)>=train.rate(k+1) for k in range(96,3272)))

    def test_old_detector_mining(self):
        gt = [[.5,.5,.2,.2],[.7,.7,.25,.25]]
        pred = [[40,40,60,60,.93,0]]
        result = mine.mine_row('x','AT',(100,100),gt,pred)
        self.assertEqual(result['index'],1)
        self.assertEqual(result['conf'],0)
        self.assertEqual(mine.mine_row('x','AT',(100,100),[],pred)['conf'],.93)
        self.assertTrue(mine.mine_row('x','AT',(100,100),[[.1,.1,.01,.01]],pred)['excluded'])

    def test_recover_and_reject_mutated_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'trial.json'
            common.save(path,{'score':0.})
            common.save(path,{'score':0.})
            with self.assertRaises(ValueError):
                common.save(path,{'score':1.})
            self.assertEqual(json.loads(path.read_bytes()),{'score':0.})
            common.save(path,{'progress':1},True)
            self.assertEqual(json.loads(path.read_bytes()),{'progress':1})

    def test_prediction_chunk_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'sample.jsonl'
            rows = [{'sha':'a','detections':[]}]
            forward.write_jsonl(path,rows)
            forward.write_jsonl(path,rows)
            with self.assertRaises(ValueError):
                forward.write_jsonl(path,[{'sha':'b','detections':[]}])
            self.assertFalse(b'\r' in path.read_bytes())


if __name__=='__main__':
    unittest.main()
