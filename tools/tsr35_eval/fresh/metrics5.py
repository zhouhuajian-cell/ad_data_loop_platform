from pathlib import Path
import csv,json
base=Path('v5')
def load(name):return json.loads((base/name).read_bytes())
labels={r['编码']:r['类别'] for r in csv.DictReader(open('pe-real.csv',encoding='utf-8-sig')) if r['真值']=='0'}
raw,old,new=[a['all']['all'] for a in load('full-eval.json')]
print('all business',old['BUSINESS'],new['BUSINESS'])
with (base/'fourteen.csv').open('w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow(['中文类别','编码','真值','定位','定位漏检','定位后错分','上版正确','本次正确','预测数','误报','召回%','精确%'])
 for k,cn in labels.items():
  v=new[k];g,h,t,p,pt=[v[i] for i in ['gt','located','tp_gt','pred','tp_pred']]
  w.writerow([cn,k,g,h,g-h,h-t,old[k]['tp_gt'],t,p,p-pt,round(100*t/g,1),round(100*pt/p,1) if p else '—'])
print('14', {s:sum(new[k][s] for k in labels) for s in new['Warning_Child']})
assert len(labels)==14 and len(load('test.json'))==78
assert len({r['sha'] for r in load('test.json')})==78
