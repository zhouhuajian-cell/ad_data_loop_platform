import unittest,sqlite3,contextlib
from core import *
from relay import delta,init,refresh
import tempfile
from pathlib import Path
from evaluate import CATS
B=[0,0,80,80]
class Review(unittest.TestCase):
    def test_repeated(self):
        stats,m,e=score_frame(CATS,[['car',B]],[],[['car',.7,B],['car',.9,B]])
        self.assertEqual(pr(stats['car']),(.5,1.,2/3))
        self.assertEqual(e[0]['score'],.7)
    def test_wrong_class(self):
        s,m,e=score_frame(CATS,[['car',B]],[],[['truck',.8,B]])
        self.assertEqual((s['car']['fn'],s['truck']['fp'],m['car','truck']),(1,1,1))
        self.assertEqual(len(e),2)
    def test_wrong_box(self):
        s,m,e=score_frame(CATS,[['car',B]],[],[['car',.95,[200,0,300,70]]])
        self.assertEqual(pr(s['car']),(0,0,0))
        self.assertEqual(pr(s['car'],'img_'),(1,1,1))
    def test_ignore(self):
        s,_,_=score_frame(CATS,[],[B],[['car',.9,B]])
        self.assertEqual(pr(s['car']),(None,None,None))
        self.assertEqual(s['car']['ignored'],1)
    def test_empty(self):
        s,_,_=score_frame(CATS,[],[],[['car',.9,B]])
        self.assertEqual(s['car']['empty_fp'],1)
    def test_missing(self):
        s,_,_=score_frame(CATS,[['car',B]],[],[])
        self.assertEqual(pr(s['car']),(None,0,0))
    def test_biker(self):
        a=predict('multi',[['person',.9,[20,20,40,70]],['motorcycle',.9,[15,55,60,90]]],[])
        self.assertEqual({x[0] for x in a},{'motorcycle','rider'})
    def test_stationary(self):
        self.assertFalse(predict('base',[['bicycle',.9,B]],[]))
    def test_validate(self):
        for q in [-1,2,float('nan')]:
            with self.assertRaises(ValueError):score_frame(CATS,[],[],[['car',q,B]])
    def test_feedback(self):
        with contextlib.closing(sqlite3.connect(':memory:')) as c,contextlib.closing(sqlite3.connect(':memory:')) as src:
            init(c)
            src.execute('create table decisions(revision,job,label,answer,sha,path)')
            for i,(answer,path,n) in enumerate([('no','/mnt/old/RO/a',0),('no','/mnt/logs_new/RO/a',1),('yes','/mnt/logs_new/RO/a',1),('','/mnt/logs_new/RO/a',0)]):
                src.execute("insert into decisions values(?,?,?,?,?,?)",(i+1,'1','行人',answer,'a'*64,path))
                for _ in range(2):delta(c,'manual',src)
                self.assertEqual(c.execute('select count(*) from current_feedback').fetchone()[0],n)
            self.assertEqual(c.execute('select count(*) from events').fetchone()[0],3)
    def test_zero_overlap(self):
        self.assertEqual(iou([1,1,5,5],[5,5,7,7]),0)
if __name__=='__main__':unittest.main()
