from pathlib import Path
import csv
def readcsv(p):
 with open(p,encoding='utf-8-sig') as f:return list(csv.reader(f))
def save(p,data):
 with open(p,'w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(data)
groups={'v11':'新留出11图','v10':'本轮调试18图','v9':'历史14图','v7':'历史23图','v6':'历史21图','v5':'历史78图','r2':'历史128图','real35':'历史实采51图'}
names={r[1]:r[0] for r in readcsv('pe-real.csv')[1:]}
rows=[]
for k,v in groups.items():
 h,*rs=readcsv('v12/'+k+'-report.csv')
 assert len(rs)==8
 rows.extend([[v,names[r[1]],*r[1:]] for r in rs])
save('v12/frames.csv',[['样本组','类别',*h[1:]]]+rows)
h,*rs=readcsv('v12/val-de.csv')
assert sum(int(r[1]) for r in rs)==192
save('v12/german.csv',[['类别','编码',*h[1:]]]+[[names[r[0]] if r[0]!='Other' else '干扰牌',*r] for r in rs])
