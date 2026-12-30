import csv,json
from pathlib import Path
def rows(p):
 with open(p,encoding='utf-8-sig') as f:return list(csv.reader(f))
def save(file,data):
 with open(file,'w',encoding='utf-8-sig',newline='') as f:csv.writer(f).writerows(data)
names={r[1]:r[0] for r in rows('pe-real.csv')[1:]}
groups={'v5':'原78图·训练','r2':'旧128图·训练','real35':'旧实采51图·回归','v6':'首批21图·调试','v7':'次批23图·调试','v9':'冻结后14图·留出'}
keys=[1,2,3,4,7]
def report():
 data=[];brief=[]
 for key,desc in groups.items():
  header,*rs=rows('v9/'+key+'-report.csv')
  assert len(rs)==8
  for i,r in enumerate(rs):data.append([desc,names[r[1]],'是' if i in keys else '否',*r[1:]])
  for label,take in [('五个重点类别',[rs[i] for i in keys]),('四对起终点',rs)]:
   total=[sum(int(r[j]) for r in take) for j in range(2,len(header))]
   brief.append([desc,label,*total])
   print(desc,label,total)
 save('v9/paired.csv',[['样本组','类别','重点类别',*header[1:]]]+data)
 save('v9/summary.csv',[['样本组','范围',*header[2:]]]+brief)
 ext=rows('v8/external.csv')
 save('v9/german.csv',[['类别',*ext[0]]]+[[names.get(r[0],r[0]) if r[0]!='Other' else '非目标对照',*r] for r in ext[1:]])
if __name__=='__main__':report()
