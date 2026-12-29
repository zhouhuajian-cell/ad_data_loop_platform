"""Aggregate report unit tests. Use no frame or path from user data."""
from pathlib import Path
import json
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from rc11_report import calc, score_rows, TEMPLATE, ARMS, CC, PANELS


def mock_result(p=.95):
    cell = dict(tp=19,fp=1,fn=3,p=p,r=19/22)
    row = dict(n=25,positive=22,empty=3,threshold=.89,empty_fp=1,ad_fp=1,rear_fp=0,
               image=cell,box=cell,small24=dict(n=8,r=.625),p95=dict(image=None,box=None))
    return dict(countries={'RO':row},micro=row,macro=row)


def trial(only_base=False):
    arms = ['M'] if only_base else list(ARMS)
    values = {a:{p:mock_result(.94 if a=='B' else .95) for p in PANELS} for a in arms}
    metrics = {k:{m:{'pp':0.0,'lo':-.2,'hi':.2} for m in ('image_p','image_r','box_p','box_r')}
               for k in ('C-A','D-B','simulation','hard','interaction','A-M','D-M')}
    effects = {p:{k:dict(frames=25,units=2,effects=metrics) for k in ['RO','micro','macro']} for p in PANELS}
    return dict(seed=0 if only_base else 111,scope='all',data=values,models={a:'test-only' for a in arms},
                effects={} if only_base else effects,draws=500)


class Summary(unittest.TestCase):
    def test_deltas(self):
        self.assertIsNone(calc(None,.45))
        self.assertIsNone(calc(.82,None))
        self.assertEqual(calc(0.,.02),-2.)
        self.assertEqual(calc(.88,.88),0.)

    def test_csv_layers(self):
        records = list(score_rows([trial()]))
        self.assertEqual(len(records),1+5*3*3*2)
        self.assertTrue(all(len(row)==len(records[0]) for row in records))
        self.assertEqual({row[15] for row in records[1:] if str(row[8]).startswith('B ')},{-1.})
        self.assertTrue(all(row[17] is None for row in records[1:]))

    @unittest.skipUnless(shutil.which('node'),'requires Node.js')
    def test_dashboard_routes(self):
        template = TEMPLATE.read_text('utf8')
        source = template.split('<script>')[-1].split('</script>')[0]
        init = """
        const nodes = {};
        global.document = {getElementById(id){
          if(!nodes[id]) nodes[id] = {value:'',innerHTML:'',textContent:'',querySelectorAll:()=>[],
            replaceChildren(...items){this.value=items[0]?.value||''}};
          return nodes[id];
        }};
        global.Option = function(label,value){this.value=value};
        document.getElementById('level').value='image';
        document.getElementById('measure').value='p';
        """
        end = """
        for(const split of ['native','external','site']){
          active=split;
          updateFilters();
          for(const lv of ['image','box']){
            $('level').value=lv;
            for(const a of arms()){
              $('arm').value=a;
              draw();
              if(!$('countrytable').innerHTML.includes('罗马尼亚')) throw Error('country');
              const advice=$('evidenceNote').textContent;
              if(!advice.includes('25 张') || !advice.includes('小样本')) throw Error('country evidence');
              if(split==='native' && !advice.includes('AI')) throw Error('reference type');
              if(split==='external' && !advice.includes('外部')) throw Error('external scope');
              if(split==='site' && !advice.includes('旧验证')) throw Error('site scope');
              if(final && a==='B' && !advice.includes('召回率提高，精确率下降')) throw Error('trade-off');
              if(a==='M' && advice.includes('相对原版')) throw Error('stale comparison');
              if(!$('diag').innerHTML.includes('误检')) throw Error('diagnostics');
              if(final && !$('effecttable').innerHTML.includes('仿真平均贡献')) throw Error('effect');
              if(final && !$('repeatTable').innerHTML.includes('正向次数')) throw Error('repeats');
              if(final && split!=='site' && !$('appearanceTable').innerHTML.includes('D−F')) throw Error('pair');
            }
          }
        }
        """
        for only_base in (True,False):
            data = dict(asof='test',cc=CC,arms=ARMS,panels=PANELS,links={},runs=[trial(only_base)])
            if not only_base:
                for pane in data['runs'][0]['data']['B'].values():
                    for field in ('image','box'):
                        pane['countries']['RO'][field]['r']=.99
                metrics = {k:{'pp':0.,'lo':0.,'hi':0.,'wins':0} for k in ('image_p','image_r','box_p','box_r')}
                extra = {name:metrics for name in ('C−E','D−F','局部替换平均贡献')}
                panel = {k:dict(contrasts=extra) for k in ('micro','macro','RO')}
                data['repeats'] = dict(seeds=[1,2],panels=data['runs'][0]['effects'])
                data['appearance'] = dict(panels={k:panel for k in ('native','external')})
            script = init+"document.getElementById('data').textContent="+json.dumps(json.dumps(data))+";\n"+source+end
            result = subprocess.run(['node','-'],input=script.encode('utf-8'),capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr.decode('utf-8')[:800])


if __name__=='__main__':
    unittest.main()
