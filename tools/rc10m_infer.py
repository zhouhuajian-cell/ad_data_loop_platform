"""RC10M review inference. Run in an isolated process with frozen experiment imports."""
import sys, os, json, hashlib, io
from pathlib import Path
from contextlib import redirect_stdout

ROOT=Path('/data/models/tsr_sign_global/runs')
HOME=ROOT/'rc10_1228'
ARM=HOME/'serial1/rc10m'
WEIGHT='4178ea42ca6b7bb0a6ccbf054671657936e05f974269181a368fe3f059c81bb7'
POLICY='acb72cb2299682801dd7c2bb4cdca99b7327ed579dd32b878277e33c0cd7ff2e'
VERSION='rc10m-front-v1-'+WEIGHT[:12]+'-'+POLICY[:12]


def main():
    os.environ.update(HF_HUB_OFFLINE='1',YOLO_OFFLINE='true',YOLO_AUTOINSTALL='false',
                      YOLO_CONFIG_DIR='/data/avsynth/state/rc10m-loop/runtime',OMP_NUM_THREADS='2')
    sys.path[:0]=[str(ROOT/p) for p in ('rc10_1228/src','tsr-recovery-rc8-20261227/pkg01',
        'tsr-single-rc9-20261227/src','v4-rc5-20261227','v4-rc3-20261226/rc4',
        'v4-rc3-20261226','tsr-first-stage-20261227','v3-ro-20261226')]
    from tsr_rc8_forward import infer
    from tsr_rc8_eval import attach,select
    from tsr_rc8_features import encoder
    from tsr_rc8_face import checked_heads
    from tsr_rc10_detector import Arm
    from tsr_training_guard import training_lease
    from tsr_country import digest
    from ultralytics import YOLO
    import torch,cv2,numpy as np
    from PIL import Image
    cv2.setNumThreads(1)
    torch.set_num_threads(2)
    weights=ARM/'fit/fit/weights/best.pt'
    policy=ARM/'policy/policy.json'
    if digest(weights)!=WEIGHT or digest(policy)!=POLICY:
        raise ValueError('RC10M 模型或策略已变化，需要复核版本')
    state=json.loads(policy.read_bytes())
    params=dict(state['choice']['params'],cut=.001)
    heads=checked_heads(HOME/'heads1',state['face'])
    if not torch.cuda.is_available():raise RuntimeError('GPU unavailable')
    with training_lease(),torch.inference_mode():
        torch.cuda.set_per_process_memory_fraction(.64)
        net=YOLO(str(weights))
        Arm('rc10m').check(net.model)
        enc=encoder('cuda')
        print('READY',file=sys.__stdout__,flush=True)
        for line in sys.stdin:
            req=json.loads(line)
            raw=Path(req['path']).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=req['sha']:raise ValueError('源图已变化')
            with Image.open(io.BytesIO(raw)) as im:
                image=np.asarray(im.convert('RGB'))[:,:,::-1].copy()
            prediction=infer(net,image,1536,0,'tiles')
            prediction.update(single_front=True,sha=req['sha'])
            hits=attach([(image,prediction)],enc,heads)[0]['hits']
            dets=[{'bbox':list(map(int,h['box'])),'conf':float(h['score'])}
                  for h in select(hits,params,WEIGHT)]
            print(json.dumps(dets,allow_nan=False),file=sys.__stdout__,flush=True)


if __name__=='__main__':
    with redirect_stdout(sys.stderr):
        main()
