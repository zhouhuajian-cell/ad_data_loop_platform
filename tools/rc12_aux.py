"""Auxiliary visual support from an independent seven-class detector. No labels consumed."""
from pathlib import Path
import os,sys,time,json
from rc12_signnet import S,X,config,write,check,sha
from rc11_metrics import checked,pinned,PANEL_SHA

def run():
    config()
    os.environ.update(HF_HUB_OFFLINE='1',YOLO_OFFLINE='true',YOLO_AUTOINSTALL='false')
    sys.path.insert(0,str(X.parent/'v3-ro-20261226'))
    import torch,cv2,numpy as np
    from tsr_training_guard import training_lease
    from ultralytics import YOLO
    cv2.setNumThreads(1);torch.set_num_threads(3)
    weights=Path('/opt/ad_mining/tsr_sign.pt')
    check(sha(weights)=='4fe725a134cbfd4812912fc4a788a4b803527b4b8c245c0d1ef728e5b25258cd','wrong auxiliary')
    folder=X.parent/'tsr-recovery-rc8-20261227/panels1'
    pins=pinned(folder/'panels.json',PANEL_SHA)['panels']
    with training_lease(),torch.inference_mode():
        check(torch.cuda.is_available() and torch.cuda.mem_get_info()[0]>>20>9000,'gpu reserve')
        torch.cuda.set_per_process_memory_fraction(.4)
        net=YOLO(str(weights))
        print(net.names,flush=True)
        for panel in ('native','external','site'):
            output=S/'run'/('aux-'+panel+'.json')
            if output.exists():continue
            begin=time.monotonic()
            result={}
            for r in map(json.loads,checked(folder/(panel+'.jsonl'),pins[panel])[0].splitlines()):
                sid=r['sha'];src=Path(r['path'])
                check(src.resolve()==src and X.parent in src.parents,'path')
                im=cv2.imdecode(np.frombuffer(checked(src,sid)[0],np.uint8),cv2.IMREAD_COLOR)
                pred,=net.predict(im,imgsz=1280,device=0,conf=.20,iou=.7,verbose=False,save=False)
                result[sid]=[box for box in pred.boxes.data.cpu().tolist() if int(box[5])!=5]
                if len(result)%200==0:
                    print(panel,len(result),round(time.monotonic()-begin,1),flush=True)
                    check(torch.cuda.mem_get_info()[0]>>20>=3200,'reserve')
            write(output,result)
            print(panel,len(result),sha(output),flush=True)

if __name__=='__main__':run()
