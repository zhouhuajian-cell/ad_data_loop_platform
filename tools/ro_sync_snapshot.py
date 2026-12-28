"""Collect one explicit read-only snapshot. Run again after the upstream task finishes."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from ro_read_snapshot import TASK


def save(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name,path)


def sync(root):
    root.mkdir(exist_ok=True,parents=True)
    images=root/'thumbs'
    images.mkdir(exist_ok=True)
    out=root/'snapshots'/str(time.time_ns())/TASK
    out.mkdir(parents=True)
    done={p.stem:hashlib.sha256(p.read_bytes()).hexdigest() for p in images.glob('*.jpg')
          if re.fullmatch('[0-9a-f]{64}',p.stem)}
    prior=root/'current.txt'
    if prior.is_file():
        known=json.loads((root/prior.read_text()/'verified.json').read_bytes())
        done={k:h for k,h in done.items() if known.get(k)==h}
    else:
        done={}
    script=Path(__file__).with_name('ro_read_snapshot.py').read_bytes()
    encoded=base64.b64encode(script).decode('ascii')
    remote="PYTHONDONTWRITEBYTECODE=1 /opt/ad_mining/venv/bin/python -B -c \"import base64;exec(base64.b64decode('"+encoded+"'))\""
    verified=dict(done)
    errors={}
    with subprocess.Popen(['ssh','-T','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes',
                           'root@10.2.248.34',remote],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        proc.stdin.write(json.dumps(list(done)).encode()+b'\n')
        proc.stdin.close()
        end=None
        received=0
        for line in proc.stdout:
            key,value=json.loads(line)
            if key=='image':
                sha=value['sha']
                if not re.fullmatch('[a-f0-9]{64}',sha):
                    raise ValueError('bad digest')
                if 'error' in value:
                    errors[sha]=value['error']
                else:
                    raw=base64.b64decode(value['jpeg'],validate=True)
                    if not raw.startswith(b'\xff\xd8') or not raw.endswith(b'\xff\xd9'):
                        raise ValueError('invalid jpeg')
                    save(images/(sha+'.jpg'),raw)
                    verified[sha]=hashlib.sha256(raw).hexdigest()
                received+=1
                if received%500==0:
                    print('received',received,'verified',len(verified),'excluded or failed',len(errors),flush=True)
            elif key in ('config','status','rows','sim','excluded'):
                save(out/(key+'.json'),json.dumps(value,ensure_ascii=False).encode())
                if key=='status':print(value['state'],value['scanned'],value['matched'],flush=True)
            elif key=='count':
                count=value
                print('to check',count,flush=True)
            elif key=='end':end=value
        if proc.wait()!=0 or end is None or received!=count:
            raise RuntimeError('partial stream')
    ids={x['sha256'] for x in json.loads((out/'rows.json').read_bytes())}
    excluded=set(json.loads((out/'excluded.json').read_bytes()))
    verified={k:v for k,v in verified.items() if k in ids and k not in excluded}
    if end!=len(ids) or ids-set(verified)-set(errors)-excluded:
        raise ValueError('incomplete snapshot')
    for key,data in [('verified',verified),('errors',errors)]:
        save(out/(key+'.json'),json.dumps(data).encode())
    save(prior,str(out.relative_to(root)).encode())
    print(out,len(verified),len(errors),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,required=True)
    sync(parser.parse_args().root)
