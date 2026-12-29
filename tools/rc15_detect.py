"""Isolated frozen detector proposal extraction. Inputs never include annotations."""
import sys,os,time,io,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from rc15_freeze import ROOT,M,SIGN,check,local,sha,read,save

D=M/'rc10_1228'
WEIGHTS={'m':'4178ea42ca6b7bb0a6ccbf054671657936e05f974269181a368fe3f059c81bb7',
         'l':'a0b289e2cd73ab92d4b1008f995098bb056ef1d9b940f1ad64c8c0b570504b7c',
         'f':'40db907f17ba50562410433873c3f1e55a8f993d354b102cbdbda5b6d1e4f5c4'}
PATHS=('rc10_1228/src','tsr-recovery-rc8-20261227/pkg01','tsr-single-rc9-20261227/src',
       'v4-rc5-20261227','v4-rc3-20261226/rc4','v4-rc3-20261226','tsr-first-stage-20261227','v3-ro-20261226')


def setup():
    local()
    sys.path[:0]=[str(M/p) for p in PATHS]+[str(SIGN/'code'),str(SIGN/'atcz'),str(SIGN/'sign/code')]
    os.environ.update(XDG_CONFIG_HOME=str(ROOT/'runtime'),CUBLAS_WORKSPACE_CONFIG=':4096:8')
    os.chdir(ROOT/'runtime')


def views(model,im):
    from rc13_views import windows
    h,w=im.shape[:2]
    coords=list(dict.fromkeys(windows(w,h)))
    out=model.predict([im[y:b,x:r].copy() for x,y,r,b in coords],imgsz=704,device=0,half=True,
                       batch=len(coords),conf=.015,iou=.62,save=False,verbose=False)
    check(len(out)==len(coords),'tile count')
    hits=[]
    for k,((x,y,r,b),result) in enumerate(zip(coords,out)):
        for a,c,u,v,s,_ in result.boxes.data.float().cpu().tolist():
            if min(u-a,v-c)<14:continue
            if (x and a<3) or (y and c<3) or (r<w and u>r-x-3) or (b<h and v>b-y-3):continue
            hits.append([round(x+a),round(y+c),round(x+u),round(y+v),s,k])
    return hits


def decode(row):
    import numpy as np
    from PIL import Image
    p=Path(row['path'])
    check(p.resolve()==p and M in p.parents,'image location')
    blob=p.read_bytes()
    check(sha(blob)==row['sha'],'frame drift')
    with Image.open(io.BytesIO(blob)) as im:return np.asarray(im.convert('RGB'))[:,:,::-1].copy()


def predict(group,pool,model,arm,heads,enc):
    from tsr_rc8_forward import infer
    from tsr_rc8_eval import attach
    pending=[]
    out=[]
    for row,image in zip(group,pool.map(decode,group)):
        if arm=='f':out.append(dict(sha=row['sha'],hits=views(model,image)));continue
        records=infer(model,image,1536,0,'tiles')
        records.update(sha=row['sha'],single_front=True)
        pending.append((image,records))
        if len(pending)==8:
            out.extend(attach(pending,enc,heads));pending.clear()
    if pending:out.extend(attach(pending,enc,heads))
    check([r['sha'] for r in out]==[r['sha'] for r in group],'coverage')
    return out


def main(arm,*splits):
    setup()
    import torch
    from rc11_common import lease,guard,verified
    from ultralytics import YOLO
    from tsr_rc8_face import checked_heads
    from tsr_rc8_features import encoder
    from tsr_rc10_detector import Arm
    folder=D/'serial1'/('rc10'+arm)
    path=folder/'fit/fit/weights/best.pt' if arm!='f' else SIGN/'atcz/focus.pt'
    verified(path,WEIGHTS[arm])
    heads=checked_heads(D/'heads1','bce91f1a8e6a8fe34bf6c59b52e3dc0fbebca4714c6084ee6adde76937362b81')
    with lease(),torch.inference_mode(),ThreadPoolExecutor(3) as pool:
        model=YOLO(str(path))
        if arm!='f':Arm('rc10'+arm).check(model.model)
        enc=encoder('cuda') if arm!='f' else None
        for split in splits:
            start=time.monotonic()
            source=ROOT/'locked'/(split+'.inputs')
            raw=source.read_bytes()
            rows=json.loads(raw)
            check(len(rows)>0 and all(set(r)=={'sha','country','path'} for r in rows),'no labels')
            check(len({r['sha'] for r in rows})==len(rows),'duplicates')
            dest=ROOT/'pred'/split/arm
            dest.mkdir(exist_ok=True,parents=True)
            save(dest/'identity.json',dict(model=WEIGHTS[arm],src=sha(raw),code=sha(Path(__file__).resolve().read_bytes())))
            result=[]
            for pos in range(0,len(rows),64):
                f=dest/('%06d.json'%pos)
                if not f.exists():save(f,predict(rows[pos:pos+64],pool,model,arm,heads,enc))
                result.extend(read(f))
                print(arm,split,len(result),len(rows),round(time.monotonic()-start,1),guard())
            check([r['sha'] for r in rows]==[r['sha'] for r in result],'coverage')
            save(dest/'hits.json',result)
            save(dest/'done.json',dict(n=len(result),digest=sha((dest/'hits.json').read_bytes())))
            print('done',split,arm)


if __name__=='__main__':main(*sys.argv[1:])
