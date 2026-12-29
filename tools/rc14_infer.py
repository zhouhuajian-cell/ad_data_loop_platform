"""Read verified originals once and score all candidate boxes. Run from sign/."""
import sys,json,gzip,math,hashlib,time
from collections import defaultdict
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from rc12_signnet import config,S,X,DATA,RAW,net,normalize,crop,read,sha,check

D=X/'joint14'
PIN='74460bfa62b33b0f571658751c90ae34253fc8813f7cfc713fb2a6fcdbe9a840'


def classifier(path):
    import torch
    state=torch.load(path,weights_only=True,map_location='cpu')
    check(state['codes']==read(S/'run/done.json')['codes'],'codes')
    model=net(len(state['codes']),len(state['speeds']))
    model.load_state_dict(state['weights'])
    return model.eval()


def main():
    config()
    import torch,cv2,numpy as np
    torch.set_num_threads(3);cv2.setNumThreads(1)
    check(D.resolve()==D and sha(S/'run/final.pt')==PIN,'model')
    model=classifier(S/'run/final.pt')
    check(sha(DATA/'val.jsonl')==read(S/'cache/ready.json')['sha']['val'],'annotations')
    data=defaultdict(list)
    for t in map(json.loads,(DATA/'val.jsonl').read_bytes().splitlines()):
        data[t['sha']].append(t)
    check(sha(D/'inputs.gz')==sys.argv[1],'inputs')
    rows=list(map(json.loads,gzip.open(D/'inputs.gz')))
    check(len(rows)==len({r[0] for r in rows})==6666,'frames')
    def one(row):
        sid,cc,m,j,e=row
        gt=data[sid]
        p=Path(gt[0]['path'])
        check(p.resolve()==p and RAW in p.parents and all(t['country']==cc for t in gt),'origin')
        blob=p.read_bytes()
        check(hashlib.sha256(blob).hexdigest()==sid,'sha')
        im=cv2.imdecode(np.frombuffer(blob,np.uint8),1)
        h,w=im.shape[:2]
        patches=[]
        for b in dict.fromkeys(tuple(v[0]) for v in m+j+e):
            x,y,u,v=b
            patches.append(crop(im,b))
            for factor in (.035,.22):
                dx=(u-x)*factor;dy=(v-y)*factor
                clip=im[max(0,int(y-dy)):min(h,math.ceil(v+dy)),max(0,int(x-dx)):min(w,math.ceil(u+dx))]
                patches.append(cv2.resize(clip,(64,64)))
        return patches,[[t['box'],t['code'],t['number']] for t in gt]
    then=time.monotonic()
    scores=[];truth={};first=[]
    with torch.inference_mode(),ThreadPoolExecutor(5) as workers:
        for k in range(0,len(rows),96):
            group=rows[k:k+96]
            a=[]
            for row,(imgs,gt) in zip(group,workers.map(one,group)):
                truth[row[0]]=gt
                a.extend(imgs);first.extend(imgs[::3])
            for i in range(0,len(a),192):
                z=model(normalize(torch.from_numpy(np.stack(a[i:i+192]))))
                scores.append(z[:,:36].softmax(1).numpy())
            if k%480==0:print(k,len(first),round(time.monotonic()-then,1))
    y=np.concatenate(scores).reshape(-1,3,36)
    check(len(y)==len(first) and np.isfinite(y).all(),'scores')
    np.save(D/'first.npy',np.stack(first))
    np.save(D/'views.npy',y)
    with gzip.open(D/'truth.gz','xt') as f:json.dump(truth,f,separators=(',',':'))
    print('done',len(y),len(truth),sha(D/'views.npy'))


if __name__=='__main__':main()
