import csv,json
from collections import Counter
def read(name):
 with open(name,encoding='utf-8-sig') as f:return list(csv.reader(f))
def save(name,rows):
 with open(name,'w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(rows)
alt={i:(asset,q) for i,asset,q in json.load(open('alternate.json'))}
votes={i:(a,b) for src,i,a,b in json.load(open('alt-sem.local')) if src=='.'}
assert alt.keys()==votes.keys()
rows=read('checks.csv')
out=[rows[0][:-1]+['首次结论','备选素材','备选框IoU','备选预期','备选识别','最终结论']]
names={'Warning_Child':'注意儿童','max_speed':'最高限速','Other':'其他标牌'}
for r in rows[1:]:
 i=int(r[1])
 if r[0]=='原79例' and i in alt:
  a,b=votes[i]
  assert alt[i][0].startswith(r[4]+'_v')
  out.append(r+list(alt[i])+[names[a],names[b], '基础检查及给定框类别一致' if a==b else '拦截：类别不一致'])
 else:out.append(r+['']*4+[r[-1]])
for group,name,n in [('原79例','review-final.csv',79),('实采复验','review-real.csv',6)]:
 rs=[r for r in out if r[0]==group]
 assert len(set(r[1] for r in rs))==len(rs)==n
 print(group,Counter(r[-1] for r in rs),Counter(r[7].split('_')[0] for r in rs if '边缘' in r[-1]))
 save(name,[out[0]]+rs)
raw,prior,new=[x['all']['all'] for x in json.load(open('real35/pe-eval.json'))]
labels={r[1]:r[0] for r in read('../../metrics.csv')[1:]}
tab=[['类别','编码','真值','定位','原版正确','上版正确','本版正确','本版预测','本版误报','本版召回%','本版精确%']]
for k in list(raw)[1:list(raw).index('Hard_recog')]:
 v=new[k];g,t,p,b=[v[i] for i in ('gt','tp_gt','pred','tp_pred')]
 tab.append([labels[k],k,g,v['located'],raw[k]['tp_gt'],prior[k]['tp_gt'],t,p,p-b,round(100*t/g,2) if g else '—',round(100*b/p,2) if p else '—'])
print(len(tab)-1,sum(r[2]>0 for r in tab[1:]))
assert len(tab)==36
save('pe-real.csv',tab)
