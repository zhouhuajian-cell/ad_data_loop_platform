"""Run the installed and candidate prescreen logic in an isolated, network-disabled namespace.

Reads genuine detector outputs from a staged cache. No inference, service or production state writes.
"""
from argparse import Namespace
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path('/data/models/tsr_sign_global/runs')
EVAL = ROOT/'rc11_ro_20261229/evaluation'
OLD = Path('/opt/ue5_synth/tools')
BASE = ROOT/'tsr-recovery-rc8-20261227'
RAW = '8bca5888c5fdf9e8d27421a742ece97d8345f6bd906a635bd4cc2d043c03ec71'
SCREEN = 'e196099a0bddf4dc3ea5b1a84c87f5b9fa6c1307de25086040b4317c70261e40'


def require(ok,message):
    if not ok:
        raise ValueError(message)


def data(p,expected):
    b=p.read_bytes()
    require(hashlib.sha256(b).hexdigest()==expected,str(p)+' changed')
    return b


def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    m=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def ensure_isolation():
    for p in ('/mnt/logs_new','/mnt/done_data_new','/opt/ue5_synth','/data/avsynth/state'):
        flags=subprocess.check_output(['findmnt','-T',p,'-no','VFS-OPTIONS']).decode()
        require(flags.startswith('ro,'),'missing read-only namespace')
    require(Path.cwd()==EVAL and EVAL.resolve()==EVAL and
            subprocess.check_output(['findmnt','-T',str(EVAL),'-no','SOURCE']).startswith(b'/dev/nvme'),
            'local disk required')
    os.umask(0o077)
    for k in ('HOME','TMPDIR','MPLCONFIGDIR','XDG_CACHE_HOME','YOLO_CONFIG_DIR','TORCH_HOME','HF_HOME'):
        os.environ[k]=str(EVAL/'runtime')
    os.environ.update(HF_HUB_OFFLINE='1',YOLO_OFFLINE='true',YOLO_AUTOINSTALL='false',
                      CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')


def prepare(out):
    manifest=json.loads(data(BASE/'panels1/panels.json',SCREEN))
    labels=[json.loads(v) for v in data(BASE/'panels1/native.jsonl',manifest['panels']['native']).splitlines()]
    scores={x['sha']:x['detections'] for x in map(json.loads,data(EVAL/'inputs/native.jsonl',RAW).splitlines())}
    require(len(scores)==len(labels)==572,'sample coverage')
    images=out/'photos'
    cache=out/'state'/'rc10m-front-v1-4178ea42ca6b-acb72cb22996'
    cache.mkdir(parents=True)
    for v in labels:
        sid=v['sha']
        folder=images/v['country']
        folder.mkdir(parents=True,exist_ok=True)
        src=Path(v['path'])
        require(src.resolve()==src and BASE in src.parents,'unapproved input')
        target=folder/(sid+'.jpg')
        target.write_bytes(data(src,sid))
        (cache/(sid+'.json')).write_text(json.dumps(
            [{'bbox':d['box'],'conf':d['score']} for d in scores[sid]],allow_nan=False))
    return Counter(x['country'] for x in labels)


def execute(out,loop,cc,task,tag,total):
    dest=out/tag
    dest.mkdir(exist_ok=True)
    loop.BASE=out/'state'
    base_infer=loop.Inference.infer
    def cached(self,path,sha):
        require((loop.BASE/loop.VERSION/(sha+'.json')).is_file(),'unexpected cache miss')
        payload=base_infer(self,path,sha)
        require(payload[1], 'inference was not expected')
        return payload
    loop.Inference.infer=cached
    args=Namespace(pin_class='RC10M:'+cc+':DEFAULT',dir=str(out/'photos'/cc),
                   conf=.89,min_px=24,limit=3000,out=str(dest/('prescreen_'+task+'.json')),
                   progress=str(dest/('prescreen_prog_'+task+'.json')))
    try:
        loop.screen(args)
    finally:
        loop.Inference.infer=base_infer
    result=json.loads(Path(args.out).read_bytes())
    status=json.loads(Path(args.progress).read_bytes())
    require(status.get('finished') and not status.get('error') and result.get('ok') and
            result['total']==result['cached']==result['done']==total and result['unreadable']==0,'screen error')
    return result,status


def run(label,rule='large16',mode='trial'):
    ensure_isolation()
    require(label.isalnum(),'invalid name')
    out=EVAL/'run'/label
    out.mkdir(exist_ok=False)
    sys.path[:0]=[str(EVAL/'code'),str(OLD),'/opt/ue5_synth']
    import cv2
    cv2.setNumThreads(1)
    counts=prepare(out)
    live=module(OLD/'rc10m_loop.py','installed_loop')
    require(mode in ('trial','package','installed'),'mode')
    if mode=='package':
        sys.path.insert(0,str(EVAL/'package/stage/tools'))
        trial=module(EVAL/'package/stage/tools/rc10m_loop.py','candidate_loop')
    elif mode=='installed':
        sys.path.insert(0,str(OLD))
        live=module(EVAL/'reference/rc10m_loop.py','reference_loop')
        trial=module(OLD/'rc10m_loop.py','candidate_loop')
    else:
        trial=module(EVAL/'staging/rc10m_loop.py','candidate_loop')
    import tsr_precision_index as api
    require(live.VERSION==trial.VERSION and trial.WEIGHT==live.WEIGHT,'unpinned change')
    default=api.load_profile
    test_rule=rule
    from rc11_priority import RULES
    require(test_rule in RULES,'unknown rule')
    if mode!='trial':
        profile=api.load_profile(trial.VERSION,trial.WEIGHT,trial.POLICY)
        require(profile and profile['rule']==test_rule,'not active')
    collected={}
    for i,(cc,n) in enumerate(sorted(counts.items())):
        task='c001d%05d'%i
        original,progress=execute(out,live,cc,task,'reference',n)
        snap={r['stem']:hashlib.sha256((out/'state/jobs'/(r['stem']+'.json')).read_bytes()).hexdigest()
              for r in original['results']}
        if mode=='trial':
            api.load_profile=lambda *a:dict(rule=test_rule,version=trial.VERSION,revision='isolated-check')
        try:
            candidate,status=execute(out,trial,cc,task,'candidate',n)
        finally:
            api.load_profile=default
        info=candidate.pop('priority_index')
        meta=candidate.pop('priority')
        require(status.pop('priority')==meta==info['meta'] and info['training_eligible'] is False,'metadata')
        require(original==candidate and progress==status,'pre-existing response changed')
        for k,pin in snap.items():
            data(out/'state/jobs'/(k+'.json'),pin)
        require(len(snap)==meta['simulatable']==candidate['usable'],'simulation drift')
        require(meta['primary']+meta['reserve_only']==candidate['hits'],'frame conservation')
        require(all(b['usable'] is True for row in info['rows'] for b in row['boxes'] if b['usable']),
                'simulation flag changed')
        if test_rule in ('large16','tiny98','tiny995','large24'):
            require(not any(b['usable'] and b['group']!='priority' for row in info['rows'] for b in row['boxes']),
                    'a simulation target was demoted')
        collected[cc]=dict(n=n,hits=candidate['hits'],eligible=candidate['usable'],priority=meta['primary'],
                           reserve=meta['reserve_only'],boxes=meta['primary_boxes'],rest=meta['reserve_boxes'])
        print(cc,collected[cc],flush=True)
    totals={k:sum(v[k] for v in collected.values()) for k in next(iter(collected.values()))}
    require(totals['n']==572,'coverage')
    (out/'summary.json').write_text(json.dumps(dict(basis=live.VERSION,scope='isolated-cache-only',
        provisional=test_rule,mode=mode,totals=totals,countries=collected),sort_keys=True))
    print('passed',totals)


if __name__=='__main__':
    run(*sys.argv[1:])
