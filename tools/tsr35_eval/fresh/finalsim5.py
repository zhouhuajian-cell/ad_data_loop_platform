import csv,json,hashlib
from pathlib import Path
out=Path('childsim5');(out/'images').mkdir(parents=True,exist_ok=True)
rows=[]
for r in list(csv.reader(open('v5/sim-review.csv',encoding='utf-8-sig')))[1:]:
 if '类别不一致' not in r[5]:continue
 p=next((Path('v5')/r[-1]).glob('*.jpg'))
 raw=p.read_bytes();sha=hashlib.sha256(raw).hexdigest()
 (out/'images'/(sha+'.jpg')).write_bytes(raw)
 z=next(x for x in json.load(open('render.local')) if x['i']==int(r[1]))
 rows.append(dict(sha=sha,country=r[2],box=z['gt'],case=r[1]))
assert len(rows)==5
(out/'inputs.json').write_text(json.dumps(rows))
(out/'de-inputs.json').write_text('[]')
