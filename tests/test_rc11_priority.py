import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import rc11_priority as logic
from tsr_precision_index import FORMAT, PriorityIndex,load_profile


class IndexTests(unittest.TestCase):
    def test_boundaries(self):
        def classify(w,h,score):
            return logic.route([0,0,w,h],score,.89,'large16')
        self.assertEqual(classify(15,66,1.),'reserve')
        self.assertEqual(classify(16,16,.89),'priority')
        self.assertEqual(classify(99,10,.88),'excluded')
        self.assertEqual(classify(16,100,.88999),'excluded')
        for value in [False,True,0/1-1,float('nan'),float('inf'),'0.95']:
            with self.assertRaises(ValueError):
                classify(16,100,value)
        for bad in [-1,False,None,0.]:
            with self.assertRaises(ValueError):
                classify(bad,30,.98)

    def test_gray_level_is_not_deleted(self):
        for rule in logic.RULES:
            for s in [9,15,16,20,24,32]:
                before=[dict(bbox=[1,2,s+1,s+2],conf=.96,usable=s>=24)]
                result=logic.annotate(before,.89,rule)
                self.assertEqual(len(result),len(before))
                self.assertIn(result[0]['precision'],('priority','reserve'))
                self.assertEqual(before[0]['usable'],result[0]['usable'])
                self.assertNotIn('precision',before[0])

    def test_no_config_means_no_implicit_activation(self):
        with tempfile.TemporaryDirectory() as work:
            cfg=Path(work)/'config.json'
            self.assertIsNone(load_profile('m','w','p',cfg))
            data=dict(schema=FORMAT,version='m',weight='w',policy='p',validation='accepted',
                      rule='large16',receipt='a'*64,
                      gate_sha=hashlib.sha256(Path(logic.__file__).read_bytes()).hexdigest())
            receipt=cfg.with_name('tsr_priority_receipt.json')
            receipt.write_text(json.dumps(dict(data,schema='tsr-approval-1',accepted=True)),encoding='utf8')
            data['receipt']=hashlib.sha256(receipt.read_bytes()).hexdigest()
            cfg.write_text(json.dumps(data),encoding='utf8')
            self.assertEqual(load_profile('m','w','p',cfg)['rule'],'large16')
            for k,v in [('weight','changed'),('policy','wrong'),('validation','pending'),
                        ('gate_sha','unknown'),('rule','missing')]:
                cfg.write_text(json.dumps(dict(data,**{k:v})),encoding='utf8')
                with self.assertRaises(ValueError):
                    load_profile('m','w','p',cfg)

    def test_accounting_and_old_metadata(self):
        view=PriorityIndex(dict(version='model',rule='large16',revision='123'),
                           'a123456789','RO',.89)
        hit=dict(bbox=[0,0,16,20],conf=.9,shape='unknown',usable=False)
        small=dict(bbox=[0,0,15,40],conf=.91,shape='unknown',usable=False)
        big=dict(bbox=[20,10,50,40],conf=.96,shape='circle',usable=True)
        samples=[[small],[hit,small],[big],[]]
        for idx,boxes in enumerate(samples):
            view.add('rc10m_a123456789_%06d'%idx,Path('image.jpg'),'d'*64,100,90,boxes)
        state=dict(model='model',country='RO',cut=.89,hits=3,usable=1)
        out=view.finish(state)
        self.assertEqual(out['meta']['primary'],2)
        self.assertEqual(out['meta']['reserve_only'],1)
        self.assertEqual(out['meta']['primary_boxes'],2)
        self.assertEqual(out['meta']['reserve_boxes'],2)
        self.assertEqual(len(out['rows']),3)
        self.assertNotIn('group',big)
        self.assertFalse(out['training_eligible'])
        for k,v in [('hits',4),('usable',0),('country','SK'),('cut',.90)]:
            with self.assertRaises(ValueError):
                view.finish(dict(state,**{k:v}))
        with self.assertRaises(ValueError):
            view.add('rc10m_a123456789_000002',Path('same.jpg'),'a'*64,100,100,[big])

    def test_inconsistent_rows(self):
        view=PriorityIndex(dict(version='m',rule='large16',revision='123'),
                           'a123456789','RO',.89)
        target=dict(bbox=[0,0,50,60],conf=.89,shape='circle',usable=True)
        for item in (dict(target,bbox=[0,0,55,101]),dict(target,conf=.88),dict(target,usable=1)):
            with self.assertRaises(ValueError):
                view.add('rc10m_a123456789_000001',Path('1.jpg'),'a'*64,50,100,[item])
        self.assertEqual(view.rows,[])


if __name__=='__main__':
    unittest.main()
