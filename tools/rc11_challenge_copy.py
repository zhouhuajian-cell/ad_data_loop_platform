"""Issue counterbalanced anonymized review folders only after checking the sample hashes."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import random
import re
import subprocess

from rc11_common import R, save, verified, digest, check
from rc11_images import store

BASE=R/'evaluation'
EXPECTED=set('AT BR CZ DE ID RO RU SK TH'.split())
SOURCE = """
from pathlib import Path
import hashlib,json,struct,sys,os
base=Path('/data/models/tsr_sign_global/runs/rc11_ro_20261229/evaluation/inputs')
info=(base/'screen.json').read_bytes()
if hashlib.sha256(info).hexdigest()!='__PIN__':
    raise ValueError('source drift')
for row in json.loads(info)['samples']:
    sha=row['sha']
    path=base/'challenge'/(sha+'.jpg')
    if path.resolve()!=path or path.parent!=base/'challenge':
        raise ValueError('path')
    data=path.read_bytes()
    if hashlib.sha256(data).hexdigest()!=sha:
        raise ValueError('input')
    sys.stdout.buffer.write(struct.pack('>I',len(data)))
    sys.stdout.buffer.write(data)
"""


def check_samples(items):
    check(len(items)==len({r['sha'] for r in items})==len({r['pixel'] for r in items}), 'duplicates')
    check(all(re.fullmatch('[a-f0-9]{64}',r['sha']) for r in items), 'file id')
    check(set(r['country'] for r in items)==EXPECTED,'country coverage')
    for cc in EXPECTED:
        records=sorted([r for r in items if r['country']==cc],key=lambda x:x['time'])
        check(len(records)<= (48 if cc=='RO' else 18),'country count')
        check(all(r['margin']>121 for r in records),'training overlap')
        check(all(b['time']-a['time']>120 for a,b in zip(records,records[1:])),'nearby')


def issue(private,host,pin):
    check(re.fullmatch('[a-f0-9]{64}',pin),'pin')
    check(private.resolve()==Path.home()/'ADLoop/rc11-private' and private.resolve().drive.upper()=='C:',
          'standalone C drive only')
    root=(private/'challenge').resolve()
    check(root.parent==private.resolve(),'destination')
    root.mkdir(exist_ok=True)
    screen=root/'screen.json'
    if not screen.exists():
        payload=subprocess.check_output(['ssh','-o','BatchMode=yes',host,'cat '+(BASE/'inputs/screen.json').as_posix()])
        check(hashlib.sha256(payload).hexdigest()==pin,'metadata digest')
        with screen.open('xb') as f:
            f.write(payload)
    manifest=json.loads(verified(screen,pin))
    rows=manifest['samples']
    check_samples(rows)
    cache=root/'raw'
    cache.mkdir(exist_ok=True)
    check(cache.resolve()==cache,'no links allowed')
    db={row['sha']:row for row in rows}
    if not all((cache/(sid+'.jpg')).is_file() and digest(cache/(sid+'.jpg'))==sid for sid in db):
        with subprocess.Popen(['ssh','-o','BatchMode=yes',host,'cd '+(BASE/'runtime').as_posix()+
                ' && /opt/ad_mining/venv/bin/python -B -'],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as child:
            child.stdin.write(SOURCE.replace('__PIN__',pin).encode())
            child.stdin.close()
            store(child.stdout,[dict(sha=sid,name=sid) for sid in db],cache)
            check(child.wait()==0,'read-only stream')
    mapping={}
    for reviewer,seed in [('a',551102),('b',381204),('c',177042)]:
        ids=sorted(db)
        random.Random(seed).shuffle(ids)
        dest=root/('blind-'+reviewer)
        files=dest/'frames'
        files.mkdir(exist_ok=True,parents=True)
        check(files.resolve()==files,'local only')
        entries={}
        for index,sid in enumerate(ids):
            name='F%03d'%(index+1)
            path=files/(name+'.jpg')
            if not path.exists():
                src=cache/(sid+'.jpg')
                with path.open('xb') as out:
                    out.write(verified(src,sid))
            check(digest(path)==sid,'bad copy')
            entries[name]=sid
        mapping[reviewer]=entries
    save(root/'order.json',dict(source=pin,orders=mapping))
    print('ready',len(rows),dict(Counter(r['country'] for r in rows)))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('private',type=Path)
    parser.add_argument('host')
    parser.add_argument('pin')
    args=parser.parse_args()
    issue(args.private,args.host,args.pin)
