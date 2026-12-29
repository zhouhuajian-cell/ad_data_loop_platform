import sys
import json
import csv
import unittest
import tempfile
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc16_view import traces, build, RARE


class RC16ReportTests(unittest.TestCase):
    def setUp(self):
        self.rows=[]
        for i in range(95):
            yes=[[0,0,30,30],'Other']
            self.rows.append(dict(cc='CZ' if i==94 else 'AT',sha=str(i),index=0,old=i>=93,
                box=yes[0],best=0.,truth='Other',
                match=dict(P=yes if i>=93 else None,candidate=yes if i in (0,1,94) else None)))
        self.data={}
        for k,n in [('P',1),('candidate',2)]:
            self.data[k]={cc:{'combined':{'DETECT':dict(gt=g,pred=h,tp_pred=h,tp_gt=h,located=h)}}
                          for cc,g,h in [('AT',94,n),('CZ',1,1),('all',95,n+1)]}

    def test_baseline_guard(self):
        self.assertEqual(len(traces(self.data,self.rows)),95)
        self.rows[-1]['old']=False
        with self.assertRaises(ValueError):traces(self.data,self.rows)

    def test_missing_mode(self):
        del self.rows[0]['match']['candidate']
        with self.assertRaises(ValueError):traces(self.data,self.rows)

    def test_zero_score_and_loss(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent.resolve()) as name:
            root=Path(name)
            src=root/'r.json';trace=root/'t.json';target=root/'out'
            trace.write_text(json.dumps(self.rows))
            codes=RARE+['Other','Hard_recog']+[str(i) for i in range(31)]
            src.write_text(json.dumps(dict(modes=dict(P='RC15',candidate='</script>'),
                taxonomy=[dict(code=k,cn_name=k)for k in codes],
                panels={'hold':dict(data=self.data)})))
            build(src,trace,target)
            with (target/'trace.csv').open(encoding='utf-8-sig')as f:
                entries=[r for r in list(csv.reader(f))[1:] if r[8]=='candidate']
            self.assertEqual(sum(int(x[6])for x in entries),93)
            self.assertEqual(sum(int(x[-1])for x in entries),1)
            self.assertNotIn('"</script>"',(target/'index.html').read_text('utf8'))
            with self.assertRaises(FileExistsError):build(src,trace,target)
