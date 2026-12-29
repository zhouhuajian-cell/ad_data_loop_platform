"""One-shot sequential RC11 experiment runner. No system service or recurring job."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from rc11_common import R, check, digest, isolate, key, save
from rc11_schedule import SEEDS
from rc11_pair import ARMS

CODE = Path(__file__).resolve().parent
STAGES = ('primary', 'site', 'all')


@contextmanager
def serial():
    import fcntl
    with (R/'experiment.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def invoke(path, label, *args):
    command = [sys.executable, '-B','-u', str(CODE/path), *map(str,args)]
    log = R/'logs'/(label+'-'+str(time.time_ns())+'.txt')
    print('starting',label,log.name,flush=True)
    save(R/'running.json',dict(step=label,pid=os.getpid(),started=time.time(),log=log.name),True)
    with log.open('xb') as stream:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.STDOUT)
    if result.returncode:
        print(log.read_bytes()[-1600:].decode('utf8',errors='replace'),flush=True)
        raise RuntimeError('check '+log.name)
    print('complete',label,flush=True)


def validate_weight(root, seed, arm):
    identity = json.loads((root/'identity.json').read_bytes())
    result = json.loads((root/'done.json').read_bytes())
    check((identity['arm'],identity['seed'],identity['mode'])==(arm,seed,'fit') and
          key(identity)==result['stamp'] and digest(root/'final.pt')==result['weight'] and
          result['stats']['samples']==104736 and result['stats']['updates']==3273,'incomplete fit')


def evaluate(seed,arm,mode):
    root = R/('seed%d'%seed)/arm
    validate_weight(root,seed,arm)
    invoke('rc11_forward.py','%d-%s-%s'%(seed,arm,mode),seed,arm,mode)
    for split in (['site'] if mode=='site' else ['native','external']):
        pred = root/'predictions'
        info = json.loads((pred/(split+'.done.json')).read_bytes())
        check(info['n']==dict(native=572,external=1468,site=6666)[split] and
              digest(pred/(split+'.jsonl'))==info['sha'], 'incomplete predictions')


def run(seed,stage,arms):
    check(seed in SEEDS and stage in STAGES and len(set(arms))==len(arms)
          and arms and set(arms)<=set(ARMS), 'unknown run')
    isolate()
    root = R/('seed%d'%seed)
    with serial():
        if stage in ('primary','all'):
            invoke('rc11_pair.py',str(seed)+'-schedule',seed)
            for arm in arms:
                if not (root/arm/'done.json').is_file():
                    invoke('rc11_train.py','%d-%s-fit'%(seed,arm),seed,arm,'fit')
                evaluate(seed,arm,'primary')
        if stage in ('site','all'):
            for arm in arms:
                evaluate(seed,arm,'site')
        save(R/'running.json',dict(step='complete',seed=seed,stage=stage,arms=arms,finished=time.time()),True)


if __name__=='__main__':
    run(int(sys.argv[1]),sys.argv[2],sys.argv[3] if len(sys.argv)>3 else 'EF')
