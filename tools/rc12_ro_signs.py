"""Blind to asset filenames and prior decisions. Operate on the two detector boxes only."""
from rc12_signnet import S,X,config,net,read,write,normalize,crop,sha,check
import cv2,numpy as np,torch
from pathlib import Path
config()
torch.set_num_threads(2)
cv2.setNumThreads(1)
src=Path('/data/tsr_p0_runs/ro-p1-890de4a3-20261229/RO-890de4a3-P1/delivery/truth/tasks')
root=X/'loop'
check(sha(root/'detection.json')=='57e5c33111d1a1d4f7bce7f5e20f9ecfc9ed956d70ee9eb9cb30065c6df99ed1','delivery binding')
rows=read(root/'detection.json')['rows']
d=read(S/'run/done.json')
weights=S/'run/final.pt'
check(sha(weights)==d['sha'],'model')
w=torch.load(weights,map_location='cpu',weights_only=True)
codes=w['codes'];speeds=w['speeds'];n=len(codes)
model=net(n,len(speeds));model.load_state_dict(w['weights']);model.eval()
answers=[]
with torch.inference_mode():
    for row in rows:
        sid=row['frame_id']
        item={'frame_id':sid,'render_sha256':row['render_sha256']}
        for role,file in [('source',src/(sid+'.image')),('render',root/(sid+'.jpg'))]:
            check(sha(file)==row[role+'_sha256'] and row[role+'_matched'],'source')
            im=cv2.imdecode(np.frombuffer(file.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
            patch=crop(im,row[role+'_box'])
            z=model(normalize(torch.from_numpy(patch[None])))[0]
            p=z[:n].softmax(0);q=z[n:].softmax(0)
            label=codes[int(p.argmax())]
            item[role]=dict(code=label,score=float(p.max()),number=speeds[int(q.argmax())] if label=='max_speed' else None,
                            number_score=float(q.max()) if label=='max_speed' else None)
        answers.append(item)
write(S/'run/ro30.json',dict(weight=d['sha'],country_seen=False,rows=answers))
print('done',len(answers))
