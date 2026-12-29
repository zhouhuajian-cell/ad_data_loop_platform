import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import rc15_view as ui


def sample():
    cats=json.loads((ROOT/'configs/tsr/rc12_36.json').read_bytes())['classes']
    data={'taxonomy':cats,'modes':{'M':'RC10M + SignNet','P':'RC14-P','candidate':'RC15 联合方案'},
          'panels':{}}
    for name,title,groups,modes in [
        ('hold','奥捷留出批次',['AT','CZ','all'],['M','candidate','P']),
        ('road','道路抽查',['AT','CZ','AT2','CZ2','all'],['M','P']),
        ('extended','扩展验证',['AT-extra'],['M','candidate']),
    ]:
        panel={'title':title,'note':'离线测试数据，非真实评测结果','data':{},'counts':{}}
        data['panels'][name]=panel
        for mode in modes:
            panel['data'][mode]={}
            panel['counts'][mode]={}
            for cc in groups:
                panel['counts'][mode][cc]=dict(frames=50,empty24=7,empty24_hit=2 if mode=='M' else 1)
                bands=panel['data'][mode][cc]={}
                for band in ui.BANDS:
                    row=dict(gt=30,tp_gt=28 if mode!='M' else 24,pred=22,
                             tp_pred=21 if mode!='M' and cc=='AT' else 20,located=29)
                    bands[band]={'DETECT':row}
                    if name!='road':
                        cell=bands[band]
                        cell.update(BUSINESS=dict(row),WARN=dict(row),RARE=dict(row))
                        for t in cats:
                            cell[t['code']]=dict(row)
                        cell['Other']=dict(gt=4,pred=0,tp_pred=0,tp_gt=0,located=0)
                        cell['max_speed']=dict(gt=0,pred=2,tp_pred=0,tp_gt=0,located=0)
    return data


class TestReport(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=ROOT/'tests')
        self.addCleanup(tmp.cleanup)
        self.src=Path(tmp.name)/'input.json'
        self.dest=Path(tmp.name)/'review'

    def emit(self,data):
        self.src.write_text(json.dumps(data),encoding='utf8')
        return ui.build(self.src,self.dest).read_text('utf8')

    def rows(self,name):
        with (self.dest/name).open(encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))

    def test_metrics_and_states(self):
        self.emit(sample())
        items=self.rows('comparison.csv')
        hold={r['代码']:r for r in items if r['来源代码']=='hold' and r['区域']=='AT'
              and r['方案代码']=='candidate' and r['尺寸']==ui.BANDS['combined']}
        self.assertEqual(len(hold),40)
        self.assertEqual(hold['Hard_recog']['状态'],'未测')
        self.assertEqual(hold['Hard_recog']['P(%)'],'')
        self.assertEqual(hold['Other']['P(%)'],'')
        self.assertEqual(float(hold['Other']['R(%)']),0)
        self.assertEqual(float(hold['max_speed']['P(%)']),0)
        self.assertEqual(hold['max_speed']['R(%)'],'')
        self.assertAlmostEqual(float(hold['DETECT']['P(%)']),100*21/22,places=5)
        self.assertAlmostEqual(float(hold['DETECT']['ΔR(百分点)']),100*4/30,places=5)
        self.assertTrue(all(r['代码']=='DETECT' for r in items if r['来源代码']=='road'))
        empty=next(r for r in self.rows('empty.csv') if r['来源代码']=='road'
                   and r['区域']=='all' and r['方案代码']=='P')
        self.assertEqual([empty[k] for k in ('帧数','无中近景参考帧','其中有检出帧')],['200','28','4'])
        with self.assertRaises(FileExistsError):self.emit(sample())

    def test_invalid_references(self):
        with self.assertRaises(ValueError):ui.stats(dict(gt=True,pred=1,tp_pred=1,tp_gt=1))
        with self.assertRaises(ValueError):ui.stats(dict(gt=10,pred=12,tp_pred=11,tp_gt=10,located=9))
        with self.assertRaises(ValueError):ui.frame_counts({'AT':dict(frames=2,empty24=1,empty24_hit=3)},'AT')
        d=sample()
        d['panels']['hold']['data']['candidate']['AT']['combined']['DETECT']['gt']+=1
        with self.assertRaises(ValueError):self.emit(d)
        self.assertFalse(self.dest.exists())

    def test_untrusted_input(self):
        d=sample()
        d['panels']['hold']['note']='</script><iframe>'
        d['modes']['P']=' =X()'
        page=self.emit(d)
        self.assertNotIn('</script><iframe>',page)
        self.assertTrue(next(r for r in self.rows('empty.csv') if r['方案代码']=='P')['方案'].startswith("'"))

    @unittest.skipUnless(shutil.which('node'),'requires Node.js')
    def test_interactions(self):
        page=self.emit(sample())
        _,payload=page.split('id="data" type="application/json">',1)
        data,js=payload.split('</script>\n<script>\n',1)
        mock="""
const assert=require('node:assert/strict');
class E {
 constructor(){this.value='';this.textContent='';this.children=[];}
 append(n){this.children.push(n)}
 add(n){this.append(n)}
 replaceChildren(){this.children.length=0;this.value=''}
 scrollIntoView(){}
}
const nodes={},document={getElementById:id=>nodes[id]??=new E(),createElement:()=>new E()};
class Option{constructor(text,value){this.text=text;this.value=value}}
document.getElementById('filter').value='all';
document.getElementById('sort').value='normal';
document.getElementById('data').textContent="""+json.dumps(data)+';\n'
        checks="""
assert.equal(model(),'candidate');assert.equal(cc(),'AT');assert.equal(band(),'combined');
assert.equal($('focus').children.length,2);assert.equal($('classes').children.length,36);
$('filter').value='rare';details();assert.equal($('classes').children.length,3);
$('filter').value='warning';details();assert.equal($('classes').children.length,6);
$('clear').onclick();assert.equal($('classes').children.length,36);
$('focus').children[1].children[0].children[1].onclick();assert.equal(cc(),'CZ');
$('panel').value='road';choosePanel();assert.equal($('semantic').hidden,true);
assert.equal(model(),'P');assert.equal($('empty').children.length,5);
$('panel').value='extended';choosePanel();assert.equal(cc(),'AT-extra');
assert.equal($('semantic').hidden,false);assert.equal($('classes').children.length,36);
"""
        run=subprocess.run(['node','-'],input=(mock+js.split('</script>')[0]+checks).encode(),
                           stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25)
        self.assertEqual(run.returncode,0,run.stderr.decode('utf8','replace')[:800])
