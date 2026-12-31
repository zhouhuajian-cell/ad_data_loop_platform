from pathlib import Path
import csv,json,hashlib,zipfile,collections
inv=json.load(open('inventory.local'))
assert len(inv)==len(set(inv.values()))
source={v:k for k,v in inv.items()}
meta={key:json.load(open('crop/'+key+'.json')) for key in source}
count=collections.Counter()
labels=collections.Counter()
with open('candidates.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f)
 w.writerow(['相对路径','内容SHA256','候选序号','左','上','右','下','检测分数','原35类编码','语义细分编码','中文含义','建议复核','判定来源'])
 for line in open('classified.local'):
  v=json.loads(line);key=v['frame'];j=v['candidate']
  b=meta[key]['boxes'][j]
  count[key]+=1;labels[v['name']]+=1
  w.writerow([source[key],meta[key]['sha'],j,*map(round,b[:4]),round(b[4],5),v['code'],v['semantic'],v['name'],'是' if v['review'] else '否',v['source']])
with open('inventory.csv','w',encoding='utf-8-sig',newline='') as f:
 w=csv.writer(f);w.writerow(['相对路径','内容SHA256','候选数','入分类数'])
 for key in source:w.writerow([source[key],meta[key]['sha'],len(meta[key]['boxes']),count[key]])
with zipfile.ZipFile('semantic-results.zip','w',zipfile.ZIP_DEFLATED) as z:
 for f in ['taxonomy.csv','inventory.csv','candidates.csv']:z.write(f)
print('frame counts',len(count),len(source),sum(count.values()),sum(len(v['boxes']) for v in meta.values()))
print('labels',labels)
print('unique',len({m['sha'] for m in meta.values()}))
