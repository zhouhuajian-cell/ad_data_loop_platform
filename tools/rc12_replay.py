"""Recreate the original 30 selected full-frame renders and re-detect both sides. Evaluation only."""
import json
import os
from pathlib import Path
import sys
import hashlib
from collections import Counter

import cv2
import numpy as np
X=Path('/data/models/tsr_sign_global/runs/rc12_small_20261229')
P1=Path('/data/tsr_p0_runs/ro-p1-890de4a3-20261229')
PACKAGE='0866cb0d860d716a1f91b35f4b423ec2a2cf431ee7bfdda1d5a96745f6489604'
SRC=Path('/data/tsr_p0_runs/ro-p2-890de4a3-20261229-v2/review/packages')/PACKAGE
sys.path[:0]=[str(X/'code'),str(P1/'code'),'/opt/ue5_synth/tools']
from rc11_common import check,verified,save,sha,WEIGHTS_SHA,BASE,D,POLICY,POLICY_SHA
from tsr_p1_project import project


def iou(a,b):
    l,t,r,d=a
    x,y,u,v=b
    cross=max(0,min(r,u)-max(l,x))*max(0,min(d,v)-max(t,y))
    return cross/((r-l)*(d-t)+(u-x)*(v-y)-cross)


def main():
    check(Path.cwd()==X and X.resolve()==X,'local only')
    dst=X/'loop'
    dst.mkdir(exist_ok=True)
    for k in ('HOME','MPLCONFIGDIR','TMPDIR','HF_HOME','YOLO_CONFIG_DIR','TORCH_HOME','XDG_CACHE_HOME'):
        os.environ[k]=str(X/'runtime')
    os.environ.update(CUDA_VISIBLE_DEVICES='',HF_HUB_OFFLINE='1',YOLO_OFFLINE='true',
                      OMP_NUM_THREADS='3',OPENBLAS_NUM_THREADS='1',YOLO_AUTOINSTALL='false')
    from tsr_sign_render import render_sign
    from rc10m_infer import VERSION
    manifest=json.loads(verified(SRC/'manifest.json',PACKAGE))
    locations=json.loads((P1/'relocated.json').read_bytes())
    screen=json.loads((P1/'screen.json').read_bytes())
    inputs=[]
    cv2.setNumThreads(1)
    for meta in manifest['frames']:
        sid=meta['frame_id']
        r=json.loads(verified(SRC/(sid+'.json'),meta['json_sha256']))['record']
        frame=r['frame']
        obj,=r['objects']
        src=P1/'RO-890de4a3-P1/delivery/truth/tasks'/(sid+'.image')
        im=cv2.imdecode(np.frombuffer(verified(src,sid),np.uint8),1)
        asset=Path('/data/tsr_library_v2/RO')/obj['material']
        check(asset.resolve().parent==Path('/data/tsr_library_v2/RO'),'bad asset')
        art=cv2.imdecode(np.frombuffer(verified(asset,obj['material_sha256']),np.uint8),-1)
        tid=obj['target_id']
        t=next(b for b in frame['targets'] if b['target_id']==tid)
        check(t['box']==obj['source_bbox'],'source bbox')
        stage=r['stage']
        cv2.setRNGSeed(1229)
        np.random.seed(1229)
        if stage in ('outer','refit','relight'):
            g=locations[tid] if stage=='outer' else screen[tid]['geometry']
            target=dict(t,box=g['box']) if stage=='outer' else t
            out,info=project(im.copy(),target,g,art,None,variant=int(stage=='relight'))
        else:
            out,info=render_sign(im.copy(),t['box'],art,t['shape'],neighbors=[b['box']for b in frame['targets']if b['target_id']!=tid])
        check(info.get('ok') and list(info['bbox'])==obj['bbox'],'render drift '+stage+' '+sid)
        from tsr_shape_guard import protect_neighbors
        l,top,u,v=map(int,info.get('blend_bbox',info['bbox']))
        patch=out[top:v,l:u]
        changed=np.any(patch!=im[top:v,l:u],axis=2)
        safe=protect_neighbors(changed,[l,top,u,v],t['box'],[b['box'] for b in frame['targets'] if b['target_id']!=tid])
        check(safe is not None and safe.any(),'empty mask')
        out=im.copy()
        out[top:v,l:u][safe]=patch[safe]
        ok,blob=cv2.imencode('.jpg',out,[cv2.IMWRITE_JPEG_QUALITY,95])
        raw=blob.tobytes()
        check(ok and sha(raw)==r['image_sha256']==meta['image_sha256'],'render SHA drift '+sid)
        final=dst/(sid+'.jpg')
        if not final.exists():
            with final.open('xb')as f:f.write(raw)
        verified(final,r['image_sha256'])
        inputs.append((src,final,dict(frame_id=sid,source_sha256=sid,target_id=tid,model=VERSION,
                                      render_sha256=r['image_sha256'],renderer=obj['renderer'],
                                      original_expected=t['box'],render_expected=obj['bbox'])))
    check(len(inputs)==30,'cohort')
    print('verified fresh renders',len(inputs),flush=True)
    if 'render-only' in sys.argv:
        return
    m=D.parent
    sys.path[:0]=[str(m/p) for p in ('rc10_1228/src','tsr-recovery-rc8-20261227/pkg01',
        'tsr-single-rc9-20261227/src','v4-rc5-20261227','v4-rc3-20261226/rc4',
        'v4-rc3-20261226','tsr-first-stage-20261227','v3-ro-20261226')]
    import torch
    from ultralytics import YOLO
    from tsr_rc8_forward import infer
    from tsr_rc8_eval import attach,select
    from tsr_rc8_features import encoder
    from tsr_rc8_face import checked_heads
    from rc11_forward import decode
    torch.set_num_threads(3)
    verified(BASE,WEIGHTS_SHA)
    state=json.loads(verified(POLICY,POLICY_SHA))
    params=dict(state['choice']['params'],cut=.001)
    heads=checked_heads(D/'heads1',state['face'])
    results=[]
    with torch.inference_mode():
        net=YOLO(str(BASE))
        enc=encoder('cpu')
        for src,final,row in inputs:
            for tag,path,h,box in [('source',src,row['frame_id'],row['original_expected']),
                                   ('render',final,row['render_sha256'],row['render_expected'])]:
                picture=decode((h,path))
                raw=infer(net,picture,1536,'cpu','tiles')
                raw.update(sha=h,single_front=True)
                hits=select(attach([(picture,raw)],enc,heads)[0]['hits'],params,WEIGHTS_SHA)
                best=max(hits,key=lambda d:(d['score']>=.89 and iou(d['box'],box)>=.5,
                                            iou(d['box'],box),d['score']),default=None)
                score=float(best['score']) if best else 0.
                b=list(map(int,best['box'])) if best else None
                overlap=iou(b,box) if best else 0.
                row.update({tag+'_matched':score>=.89 and overlap>=.5,tag+'_box':b,
                            tag+'_score':score,tag+'_iou':overlap})
            results.append(row)
            print('pairs',len(results),row['source_matched'],row['render_matched'],flush=True)
    save(dst/'detection.json',dict(rows=results,weight=WEIGHTS_SHA,policy=POLICY_SHA,cut=.89,
                                  device='cpu',replayed=True,training_eligible=False))


if __name__=='__main__':
    main()
