"""Copy only sealed RC11 evidence and verify its chain before scoring. No remote mutation."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from rc11_common import R, WEIGHTS_SHA, POLICY_SHA, PANEL_SHA, digest, check, key
from rc11_metrics import run
from rc11_schedule import SEEDS


def fetch(host, remote, filenames, output):
    output.mkdir(exist_ok=True,parents=True)
    new = [name for name in filenames if not (output/name).exists()]
    if not new:
        return
    with tempfile.TemporaryDirectory(dir=output) as tmp:
        paths = [host+':'+(remote/name).as_posix() for name in new]
        subprocess.run(['scp','-q','-o','BatchMode=yes','-o','ConnectTimeout=8',*paths,tmp], check=True)
        for name in new:
            src = Path(tmp)/name
            check(src.is_file() and src.stat().st_size>0,'incomplete transfer')
            os.link(src,output/name)


def load(p):
    return json.loads(p.read_bytes())


def verify(folder, seed, arm, panels, model):
    train = load(folder/'identity.json')
    done = load(folder/'done.json')
    stats = done['stats']
    check(train['parent']==WEIGHTS_SHA and train['seed']==seed and train['mode']=='fit' and
          train['arm']==arm and done['stamp']==key(train) and stats['samples']==stats['total']==104736
          and stats['updates']==3273 and stats['counts']['partial']==3180
          and stats['counts']['sim']==1923 and stats['counts']['restored']==1257 and
          train['weak_control'] and train['restored_per_pass']==419 and
          train['patches']=='5ceefa633e2db7d4d915919c91b588b4d076b751566c5200bdf6a62009dd405e' and
          stats['counts']['unassigned']==0,
          'fit mismatch')
    pred = folder/'predictions'
    identity = load(pred/'identity.json')
    check(identity['seed']==seed and identity['arm']==arm and not identity['smoke'] and
          identity['weight']==done['weight'] and identity['policy']==POLICY_SHA and
          identity['panel']==PANEL_SHA,'evaluation identity')
    if model:
        check(digest(folder/'final.pt')==done['weight'],'weight digest')
    for split in panels:
        receipt = load(pred/(split+'.done.json'))
        check(receipt['identity']==key(identity) and receipt['sha']==digest(pred/(split+'.jsonl')) and
              receipt['n']=={'native':572,'external':1468,'site':6666}[split], 'evaluation mismatch')
    return done['weight']


def score_one(private,seed,arm,scope,host=None,model=False):
    check(seed in SEEDS and arm in 'EF' and len(arm)==1 and scope in ('primary','all'),'invalid arguments')
    panels = ['native','external'] + (['site'] if scope=='all' else [])
    output = private/'counterfactual'/('seed%d'%seed)
    metrics = private/'metrics'
    dest = output/scope/arm
    if arm in ('E','F'):
        folder = output/'evidence'/arm
        if host:
            remote = R/('seed%d'%seed)/arm
            fetch(host,remote,['identity.json','done.json']+(['final.pt'] if model else []),folder)
            names = ['identity.json'] + [p+ext for p in panels for ext in ('.jsonl','.done.json')]
            fetch(host,remote/'predictions',names,folder/'predictions')
        weight = verify(folder,seed,arm,panels,model)
    if not dest.exists():
        dest.parent.mkdir(exist_ok=True,parents=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            tmp_out = Path(tmp)/'metrics'
            run(metrics/'panels1',metrics/'config/countries.json',folder/'predictions',tmp_out,
                selected_panels=panels)
            tmp_out.rename(dest)
    result = load(dest/'summary.json')
    check(set(result['panels'])==set(panels),'unexpected scoring split')
    for name in ('frames.jsonl','metrics.csv'):
        check(result['files'][name]==digest(dest/name),'metrics changed')
    for p in panels:
        info = result['panels'][p]
        check(info['predictions_sha256']==digest(folder/'predictions'/(p+'.jsonl')),'prediction hash')
        print(seed,arm,p,weight[:12],*[round(info['micro'][what][f]*100,3)
              for what in ('image','box') for f in ('p','r')],flush=True)
    return result


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('private',type=Path)
    parser.add_argument('seed',type=int,choices=SEEDS)
    parser.add_argument('scope',choices=['primary','all'])
    parser.add_argument('arms',nargs='?',default='EF')
    parser.add_argument('--host',help='existing SSH destination, only when fetching evidence')
    parser.add_argument('--model',action='store_true',help='verify the local candidate weights too')
    args = parser.parse_args()
    for a in args.arms:
        score_one(args.private,args.seed,a,args.scope,args.host,args.model)
