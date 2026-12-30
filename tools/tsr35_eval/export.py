import json,csv,sqlite3
from pathlib import Path
labels={r[1]:r[0] for r in list(csv.reader(open('../../metrics.csv',encoding='utf-8-sig')))[1:]}
assert len(labels)==35
values={}
names={'cross':'跨国 1000 图','unseen':'去重奥捷 90 图','site':'历史 6666 图','stratified':'分层 449 图','extended':'弱类补充 90 图','cal':'开发 800 图'}
def pack(d):
 return [d['gt'],d['located'],d['tp_gt'],d['pred'],d['tp_pred']]
def num(x,y):return round(100*x/y,3) if y else ''
with open('results.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow('样本集,国家,短边范围,类别,编码,标注数,原定位漏检,候选定位漏检,原定位后错分,候选定位后错分,原正确数,候选正确数,净增,原精确率%,候选精确率%,原召回率%,候选召回率%,候选预测数'.split(','))
 for key,name in names.items():
  d=json.load(open(key+'-final.json'))
  sub=values[name]={}
  for region in ['all']+sorted(k for k in d['after'] if k!='all'):
   for sz in ['all','combined']:
    rows=[]
    for k,cn in list(labels.items())+[('BUSINESS','34类合计')]:
     a,b=[pack(d[tag][region][sz][k]) for tag in ['before','after']]
     assert a[0]==b[0]
     rows.append([cn,a,b])
     w.writerow([name,region,'全部' if sz=='all' else '≥24px',cn,k,a[0],a[0]-a[1],b[0]-b[1],a[1]-a[2],b[1]-b[2],a[2],b[2],b[2]-a[2],num(a[4],a[3]),num(b[4],b[3]),num(a[2],a[0]),num(b[2],b[0]),b[3]])
    sub[region+'-'+sz]=rows
print({k:sum(z[1][0]>0 for z in v['all-all'][:-1]) for k,v in values.items()})
Path('public.json').write_text(json.dumps(values,ensure_ascii=False,separators=(',',':')))
