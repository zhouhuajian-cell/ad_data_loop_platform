from validate_panel import *
import csv
def write():
 rows=read_raw()
 oracle=load('oracle-scores.json')
 names={r[1]:r[0] for r in list(csv.reader(open('../../metrics.csv',encoding='utf-8-sig')))[1:]}
 results=load('blind.json')
 weights=load('inference.local')
 data={}
 assert sum(len(valid(r)['gt']) for r in rows)==len(oracle)
 def counters(recs,key,z):
  c=Counter()
  for entry in recs:c.update(entry[key][z])
  return dict(c)
 def section(name,countries):
  sub={k:[] for k in ['all','small','combined']}
  for sz in sub:
   for c in [*names,'BUSINESS','DETECT','WEAK']:
    group=WEAK if c=='WEAK' else [c]
    vals=[]
    for v in ['before','after']:
     t=Counter()
     for cc in countries:
      for code in group:t.update(results[v][cc][sz][code])
     vals.append([int(t[k]) for k in ['gt','located','tp_gt','pred','tp_pred']])
    o=[x for x in oracle if x[1] in countries and (sz=='all' or (x[5]<24)==(sz=='small')) and (x[0] in group or c=='BUSINESS' and x[0]!='Other')]
    sub[sz].append([names.get(c,{'BUSINESS':'34 类合计','DETECT':'所有标牌定位','WEAK':'四个弱类'}.get(c)),c,*vals,[len(o),sum(x[0]==x[2] for x in o),sum(x[0]==x[3] for x in o)]])
  data[name]=sub
 for name,cc in [('全部新样本','IT FR SE MX ID DE'),('仿真预标注','IT FR SE MX'),('印尼实采预标注','ID'),('德国诊断补充','DE'),('意大利','IT'),('法国','FR'),('瑞典','SE'),('墨西哥','MX')]:
  section(name,cc.split())
  print(name,subsum(data[name]['all'][-3]),subsum(data[name]['small'][-3]))
 print('weak',[row for row in data['全部新样本']['all'] if row[1] in WEAK])
 print('loss',[(r[0],r[2][2],r[3][2]) for r in data['全部新样本']['all'][:35] if r[2][2]>r[3][2]])
 assert len(names)==35 and all(x[2][0] for x in data['全部新样本']['all'][:35])
 with open('detail.csv','w',encoding='utf-8-sig',newline='') as f:
  w=csv.writer(f)
  w.writerow('批次,尺寸,类别,编码,标注数,原漏检,候选漏检,原错分,候选错分,原正确,候选正确,正确增量,原精确率%,候选精确率%,原召回率%,候选召回率%,给定框数,给定框原分类正确,给定框候选正确'.split(','))
  for name,tab in data.items():
   for sz,rs in tab.items():
    for cn,c,b,a,t in rs:
     w.writerow([name,dict(all='所有尺寸',small='短边<24px',combined='短边≥24px')[sz],cn,c,a[0],b[0]-b[1],a[0]-a[1],b[1]-b[2],a[1]-a[2],b[2],a[2],a[2]-b[2],pct(b[4],b[3]),pct(a[4],a[3]),pct(b[2],b[0]),pct(a[2],a[0]),*t])
 Path('aggregate.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')))
def pct(a,b):return round(a*100/b,2) if b else ''
def subsum(row):return [row[2],row[3],row[4]]
if __name__=='__main__':write()
