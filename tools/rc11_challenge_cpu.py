"""Mirror live per-image inference on a locked anonymous challenge, with no service calls."""
from pathlib import Path
import argparse
import json
import os
import sys
import time

ROOT = Path('/data/models/tsr_sign_global/runs/rc11_ro_20261229')
EVAL = ROOT/'evaluation'
SCRIPT = Path(__file__).resolve()
sys.path.insert(0,str(ROOT/'code'))

from rc11_common import (D, POLICY, POLICY_SHA, check, digest, guard,
                         isolate, key, lease, save, verified)
from rc11_forward import decode, convert, detector, write_jsonl

PIN = 'dffdeceea60412a9cd6ace0e78946761faba85de2401bd8a02a65bcc3b7e7dd2'


def inputs():
    meta = json.loads(verified(EVAL/'inputs/screen.json',PIN))
    check(meta['role']=='evaluation_only' and not meta['training'],'challenge changed')
    items = [(r['sha'], EVAL/'inputs/challenge'/(r['sha']+'.jpg')) for r in meta['samples']]
    check(len(items)==len(set(i[0] for i in items))==192 and
          all(path.resolve()==path and path.parent==EVAL/'inputs/challenge' for _,path in items),
          'invalid incoming photo set')
    return items


def run(seed,arm,part):
    check(arm in 'MABCD' and len(arm)==1 and seed in (20261229,20261230,20261231),
          'not a primary candidate')
    check(SCRIPT.parent==EVAL/'code' and EVAL.resolve()==EVAL,'wrong execution folder')
    isolate()
    for k in ('HOME','TMPDIR','MPLCONFIGDIR','XDG_CACHE_HOME','HF_HOME','TORCH_HOME','YOLO_CONFIG_DIR','XDG_CONFIG_HOME'):
        os.environ[k]=str(EVAL/'runtime')
    os.environ['CUDA_VISIBLE_DEVICES']=''
    os.chdir(EVAL/'runtime')
    from tsr_rc8_forward import infer
    from tsr_rc8_eval import attach, select
    from tsr_rc8_features import encoder
    from tsr_rc8_face import checked_heads
    from tsr_rc10_detector import Arm
    from ultralytics import YOLO
    import torch
    _,path,pin = detector(seed,arm,False)
    verified(path,pin)
    rule = json.loads(verified(POLICY,POLICY_SHA))
    heads = checked_heads(D/'heads1',rule['face'])
    params = dict(rule['choice']['params'],cut=.001)
    out = EVAL/'run'/('cpu-%d-%s-%s'%(seed,arm,part))
    out.mkdir(exist_ok=True)
    stamp = dict(seed=seed,arm=arm,weights=pin,policy=POLICY_SHA,head=rule['face'],
                 data=PIN,code=digest(SCRIPT),loader=digest(ROOT/'code/rc11_forward.py'),
                 calibration=False,unit='individual',device='cpu',precheck_only=True)
    save(out/'identity.json',stamp)
    samples = inputs()
    if part=='reference':
        check(arm=='M','reference should be M')
        from rc11_common import read_panel
        samples = [(r['sha'],Path(r['path'])) for r in read_panel('native')]
    target = out/'output.jsonl'
    if (out/'done.json').exists():
        record = json.loads((out/'done.json').read_bytes())
        check(digest(target)==record['sha'] and record['identity']==key(stamp),'stored result mismatch')
        return
    start = time.monotonic()
    torch.set_num_threads(5)
    torch.set_num_interop_threads(1)
    import cv2
    cv2.setNumThreads(1)
    with torch.inference_mode():
        net = YOLO(str(path))
        Arm('rc10m').check(net.model)
        enc = encoder('cpu')
        items = []
        for i,(sid,src) in enumerate(samples):
            im = decode((sid,src))
            raw = infer(net,im,1536,'cpu','tiles')
            raw.update(single_front=True,sha=sid)
            evidence = attach([(im,raw)],enc,heads)[0]['hits']
            scores = select(evidence,params,pin)
            dets = convert(scores)
            items.append(dict(sha=sid,detections=dets))
            if i%8==7:
                print(seed,arm,part,i+1,'of',len(samples),round(time.monotonic()-start,1),flush=True)
        write_jsonl(target,items)
    result = dict(n=len(items),sha=digest(target),identity=key(stamp),seconds=time.monotonic()-start)
    save(out/'done.json',result)
    print('sealed',seed,arm,part,result,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('seed',type=int)
    p.add_argument('arm',choices=list('MABCD'))
    p.add_argument('part',choices=('reference','challenge'))
    cmd = p.parse_args()
    run(cmd.seed,cmd.arm,cmd.part)
