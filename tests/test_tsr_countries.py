import json
from pathlib import Path
import tempfile
import sys
from unittest import TestCase, main
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
import rc10m_countries as co

class CountryTest(TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        self.config=co.rules()
        for mock in (patch.object(co,'REVIEWS',self.root),patch.object(co,'countries',return_value={
                'FR':'France','BR':'Brazil','DE':'Germany','GB':'United Kingdom','AQ':'Antarctica'})):
            mock.start()
            self.addCleanup(mock.stop)
        self.config['aliases']={'UK':'GB'}
    def test_auto(self):
        for path in ['/data/FR/2026',r'X:\Europe\fr\2026','/mnt/France/2026']:
            self.assertEqual(co.choose('AUTO',path,self.config),'FR')
        self.assertEqual(co.choose('AUTO','/data/UK',self.config),'GB')
        self.assertEqual(co.threshold('FR',self.config),.89)
        self.assertEqual(co.threshold('DE',self.config),.85)
    def test_conflicts(self):
        for code,path in [('BR','/data/FR'),('AUTO','/data/BR/DE'),('AUTO','/data/FREE'),('ZZ','/data'),('../FR','/data')]:
            with self.assertRaises(ValueError):co.choose(code,path,self.config)
    def test_library(self):
        for folder in ['FR_bak','FR_法国','FR_法兰西','BR']:(self.root/folder).mkdir()
        with self.assertRaises(ValueError):co.country_folder(self.root,'FR')
        (self.root/'FR').mkdir()
        self.assertEqual(co.country_folder(self.root,'FR'),self.root/'FR')
        with self.assertRaises(ValueError):co.country_folder(self.root,'AQ')
    def test_review(self):
        rec=dict(country='FR',task='123456789a',stem='rc10m_123456789a_000001',sha='test')
        with self.assertRaises(ValueError):co.check_review(rec)
        f=self.root/'tsr_rc10m_123456789a.json'
        for status,note in [('approved','BR:test'),('approved','FR:old'),('issue','FR:test')]:
            f.write_text(json.dumps({rec['stem']:dict(status=status,note=note)}))
            with self.assertRaises(ValueError):co.check_review(rec)
        f.write_text(json.dumps({rec['stem']:dict(status='approved',note='FR:test')}))
        co.check_review(rec)
    def test_original(self):
        for c in 'BR DE AT CZ RU SK TH ID RO'.split():
            co.check_review(dict(country=c,task='aa00001111',stem='old'))
if __name__=='__main__':main()
