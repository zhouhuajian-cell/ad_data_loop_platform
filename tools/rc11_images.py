"""Fetch only the sealed 572-image native evaluation panel via a verified read-only stream."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess

from rc11_common import check, verified, PANEL_SHA, digest

READONLY = """
from pathlib import Path
import hashlib,json,struct,sys
base=Path('/data/models/tsr_sign_global/runs/tsr-recovery-rc8-20261227')
def checked(p,pin):
    data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=pin:
        raise ValueError('snapshot drift')
    return data
panels=base/'panels1'
meta=json.loads(checked(panels/'panels.json','e196099a0bddf4dc3ea5b1a84c87f5b9fa6c1307de25086040b4317c70261e40'))
rows=list(map(json.loads,checked(panels/'native.jsonl',meta['panels']['native']).splitlines()))
blocked=set(json.loads(checked(Path('/data/tsr_p0_runs/ro-p1-890de4a3-20261229/suppress-samples.json'),'5091b7685622df87f08e2e339be80fa2dd23a1071a0a0ca01095f6314178f864')))
if len(rows)!=572 or len(blocked)!=600 or {r.get(k) for r in rows for k in ('sha','source_sha','pixel_sha')}&blocked:
    raise ValueError('panel identity')
for row in rows:
    path=Path(row['path'])
    country=row['country']
    subset='roads02' if country=='TH' else 'roads01'
    if path.resolve()!=base/subset/'test'/country/(str(row['index'])+'.jpg'):
        raise ValueError('location')
    raw=checked(path,row['sha'])
    sys.stdout.buffer.write(struct.pack('>I',len(raw)))
    sys.stdout.buffer.write(raw)
"""


def manifest(panels):
    stamp = json.loads(verified(panels/'panels.json',PANEL_SHA))
    rows = [json.loads(x) for x in verified(panels/'native.jsonl',stamp['panels']['native']).splitlines()]
    check(len(rows)==len(set(x['name'] for x in rows))==len(set(x['sha'] for x in rows))==572, 'panel size')
    check(all(re.fullmatch('[A-Z]{2}[0-9]+',r['name']) for r in rows),'sample name')
    return rows


def store(stream, rows, out):
    for i,row in enumerate(rows):
        size, = struct.unpack('>I',stream.read(4))
        check(0<size<=25*1024*1024, 'invalid size')
        raw = stream.read(size)
        check(len(raw)==size and hashlib.sha256(raw).hexdigest()==row['sha'], 'image mismatch')
        file = out/(row['name']+'.jpg')
        if not file.exists():
            pending = file.with_suffix('.'+str(os.getpid())+'.part')
            pending.write_bytes(raw)
            os.link(pending,file)
            pending.unlink()
        check(digest(file)==row['sha'],'target mismatch')
        if i%100==0:
            print(i+1,flush=True)
    check(stream.read(1)==b'', 'unexpected stream data')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('private',type=Path)
    parser.add_argument('--host',required=True)
    args = parser.parse_args()
    private = args.private.resolve()
    out = (private/'metrics/native-inputs').resolve()
    check(private==Path.home()/'ADLoop/rc11-private' and
          out.is_relative_to(private) and private.drive.upper()=='C:', 'local workspace only')
    out.mkdir(exist_ok=True)
    rows = manifest(private/'metrics/panels1')
    if all((out/(x['name']+'.jpg')).is_file() and digest(out/(x['name']+'.jpg'))==x['sha'] for x in rows):
        print('Already verified',len(rows))
        return
    with subprocess.Popen(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=8',args.host,
            'cd /data/models/tsr_sign_global/runs/rc11_ro_20261229/runtime && /opt/ad_mining/venv/bin/python -B -'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE) as proc:
        proc.stdin.write(READONLY.encode('utf8'))
        proc.stdin.close()
        store(proc.stdout,rows,out)
        check(proc.wait()==0,'SSH transfer failed')
    print('Verified',len(rows))


if __name__=='__main__':
    main()
