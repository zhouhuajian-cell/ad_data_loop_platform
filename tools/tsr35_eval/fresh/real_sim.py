from boxcheck import *
import os
os.chdir('real35')
rows=load('test.json')
byid={r['sha']:r for r in rows}
Path('panel.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in rows))
Path('selected-inputs.json').write_text('{}')
Path('boxlab').mkdir(exist_ok=True)
test=[]
for row in rows:
 cc=row['country']
 detections=load('det/'+row['sha']+'.json')
 cut={'CZ':.9,'TH':.92,'BR':.85}.get(cc,.89)
 for b,t,cls in pairs(valid(row),[(z['box'],z['q']) for z in detections if z['q']>=cut]):
    test.append([row['sha'],cc,b,t,cls])
Path('geo.local').write_text(json.dumps(test))
import simcheck
simcheck.srcs={(r['group'],r['source']):Path('images')/(r['sha']+'.xml') for r in rows}
simcheck.run()
