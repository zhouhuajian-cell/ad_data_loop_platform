from paired5 import *
rows=list(csv.reader(open('v5/sim-review.csv',encoding='utf-8-sig')))[1:]
out=[]
for row in rows:
 if not row[-1]:continue
 base='.' if row[0]=='原79例' else 'real35'
 k=next(x for x in json.load(open(base+'/render.local')) if x['i']==int(row[1]))
 folder=Path('v5')/row[-1]
 src=cv2.imread(base+'/images/'+k['src']+'.jpg')
 img=cv2.imread(str(folder/(k['src']+'.jpg')))
 xml=folder/(k['src']+'.xml')
 b=bounds(ET.parse(xml).findall('./LabelInfo/TrafficSign/Object')[-1])
 assert metrics(b,k['gt'])[4]<.01
 a=qc_check(src,src,b,k['shape'])[1]
 ok,c=qc_check(src,img,b,k['shape'],edge_jump_max=101)
 assert ok
 reason=paired(src,img,b,k['shape'])
 assert reason==('strict' if row[-2]=='原门槛通过' else 'paired')
 out.append([row[0],row[1],row[-2],a.get('edge_jump'),c.get('edge_jump'),round(c['edge_jump']-a['edge_jump'],1),c.get('bright_diff'),row[8]])
with open('v5/paired-audit.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['组别','编号','门槛','原图边缘差','仿真边缘差','变化量','牌内亮度变化','框IoU']);w.writerows(out)
print(len(out))
