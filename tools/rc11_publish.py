"""Commit or roll back an approved priority overlay. Pre-existing detector and QC files are pinned."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import urllib.request

import rc11_live_inventory as inventory

APP=inventory.APP
ENTRY='tools/rc10m_loop.py'
UI=inventory.UI+'index.html'
JS=inventory.UI+'priority.js'
GATE='tools/rc11_priority.py'
PROFILE='tools/tsr_precision_profile.json'
RECEIPT='tools/tsr_priority_receipt.json'
DEPENDENCIES=[GATE,'tools/tsr_precision_index.py',JS,RECEIPT]
ORDER=DEPENDENCIES+[ENTRY,PROFILE,UI]
REPLACE=[ENTRY,UI]
RENDER='tools/render_selected.py'
NOTICE='tools/tsr_ro_notice.py'
GUARD='tools/rc11_render_guard.py'


def select_paths(with_notice):
    global ORDER, REPLACE, DEPENDENCIES
    DEPENDENCIES=[GATE,'tools/tsr_precision_index.py',JS,RECEIPT]
    if with_notice:
        DEPENDENCIES.extend([GUARD,NOTICE])
    REPLACE=[ENTRY,UI]+([RENDER] if with_notice else [])
    ORDER=DEPENDENCIES+[ENTRY]+([RENDER] if with_notice else [])+[PROFILE,UI]


def require(ok,what):
    if not ok:
        raise ValueError(what)


def sha(path):
    require(path.resolve()==path and path.is_file() and not path.is_symlink(),'ordinary file expected')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_file(p):
    return json.loads(p.read_bytes())


def storage(path):
    require(path.is_absolute() and path.resolve(strict=True)==path,'unexpected link')
    dev,fs,opts=subprocess.check_output(['findmnt','-T',str(path),'-n','-o','SOURCE,FSTYPE,VFS-OPTIONS'],
                                        text=True).strip().split()
    require(dev.startswith('/dev/nvme') and fs=='ext4' and 'rw' in opts.split(','),'confirmed local ext4 required')


def sync_dir(path):
    fd=os.open(str(path),os.O_RDONLY|os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def atomic_copy(source,destination,pin,replace,mode=None):
    require(sha(source)==pin,'input changed')
    require(destination.parent.resolve()==destination.parent and not destination.is_symlink(),'link at destination')
    if replace is not None:
        require(sha(destination)==replace,'unexpected live edit')
        old=destination.stat()
        mode=mode if mode is not None else stat.S_IMODE(old.st_mode)
    else:
        require(not destination.exists(),'existing dependency')
        old=None
        mode=mode if mode is not None else 0o644
    with tempfile.NamedTemporaryFile(dir=str(destination.parent),prefix='.tsr-stage-',delete=False) as out:
        temp=Path(out.name)
        with source.open('rb') as inp:
            shutil.copyfileobj(inp,out)
        if old is not None and (old.st_uid!=os.getuid() or old.st_gid!=os.getgid()):
            os.fchown(out.fileno(),old.st_uid,old.st_gid)
        os.fchmod(out.fileno(),mode)
        out.flush()
        os.fsync(out.fileno())
    require(sha(temp)==pin,'copy checksum')
    if replace is None:
        os.link(str(temp),str(destination))
        temp.unlink()
    else:
        require(sha(destination)==replace,'concurrent update')
        os.replace(str(temp),str(destination))
    sync_dir(destination.parent)
    require(sha(destination)==pin,'readback')


def write_record(root,action,report):
    dest=root/('%d-%s.json'%(time.time_ns(),action))
    with dest.open('x') as stream:
        json.dump(report,stream,sort_keys=True,allow_nan=False)
        stream.flush()
        os.fsync(stream.fileno())
    sync_dir(root)


def verify_manifest(root,expected):
    require(sha(root/'manifest.json')==expected,'candidate changed')
    spec=json_file(root/'manifest.json')
    select_paths(spec.get('notice') is True)
    require(spec['format']=='tsr-priority-release-1' and set(spec['after'])==set(ORDER)
            and spec['before']=={path:inventory.LIVE[path] for path in REPLACE},'target scope')
    require(spec.get('publication')=={n:sha(root/n) for n in ('rc11_publish.py','rc11_live_inventory.py')},
            'unexpected installer or baseline')
    source=root/'stage'
    for path,pin in spec['after'].items():
        require(sha(source/path)==pin,'bad staging digest '+path)
        if path.endswith('.py'):
            compile((source/path).read_bytes(),path,'exec')
    decision=json_file(source/PROFILE)
    proof=json_file(source/RECEIPT)
    require(decision.get('schema')=='tsr-priority-1' and decision.get('validation')=='accepted'
            and decision['receipt']==spec['after'][RECEIPT] and proof['accepted'] is True
            and proof['schema']=='tsr-approval-1' and proof['rule']==decision['rule']
            and decision['rule']!='preserve' and proof['gate_sha']==decision['gate_sha']==spec['after'][GATE]
            and proof['weight']==decision['weight']==inventory.WEIGHT
            and proof['policy']==decision['policy']==inventory.POLICY
            and proof['version']==decision['version']==inventory.VERSION,'missing validated candidate')
    if RENDER in REPLACE:
        require(proof['notice_sha']==spec['after'][GUARD] and proof['adapter_sha']==spec['after'][NOTICE]
                and proof['notice_mode']=='advisory_only' and proof['checks']['separate_targets']==1449,
                'notice validation mismatch')
    else:
        require(not proof.get('notice_sha'),'notice layer not installed')
    require(proof['challenge']['paired']>0 and proof['challenge']['priority_p']>=proof['challenge']['base_p']
            and proof['native']['priority_p']>=.95 and proof['native']['priority_p']>proof['native']['base_p']
            and proof['full_preserved'] is True,'primary or independent check')
    return spec


def validate_local(root):
    require(sys.platform=='linux' and root.parent==inventory.RELEASES and
            root.name.startswith('tsr-priority-') and root.resolve()==root,'unexpected release location')
    for folder in (root,root/'stage',APP,APP/'tools',APP/inventory.UI):
        storage(folder)


def http(path,pin):
    url='http://127.0.0.1:8010/static/tsr-loop/'+Path(path).name+'?pr_check='+pin[:12]
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url,timeout=12) as response:
        require(response.status==200 and response.geturl()==url
                and hashlib.sha256(response.read()).hexdigest()==pin,'unexpected served file '+path)


def check_inventory(pins):
    original=inventory.PINS
    try:
        inventory.PINS=dict(original)
        inventory.PINS.update({APP/k:v for k,v in pins.items()})
        snap,rc=inventory.snapshot()
    finally:
        inventory.PINS=original
    require(rc==0,'baseline, history, or active worker conflict '+str(rc))
    return snap['history']


def idle():
    summary,ids=inventory.frame_status(inventory.STATE/'frame_screen')
    running=inventory.processes(Path('/proc'),ids)
    require(not summary['active'] and not any(running.values()),'TSR worker started')


def dependencies_clear(spec):
    for name in set(ORDER)-set(REPLACE):
        dest=APP/name
        if dest.exists() and name in DEPENDENCIES:
            require(sha(dest)==spec['after'][name],'unexpected existing module '+name)
        else:
            require(not dest.exists() and not dest.is_symlink(),'dependency already installed '+name)


def stage_backup(root,spec):
    for name,pin in spec['before'].items():
        dest=root/'before'/name
        dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.exists():
            atomic_copy(APP/name,dest,pin,None,0o600)
        require(sha(dest)==pin,'backup readback')
    dependencies_clear(spec)


def restore(root,spec,steps):
    # Deactivate the new path first. Extra modules remain available for cached static pages.
    if PROFILE in steps:
        config=APP/PROFILE
        gate=root/'disabled'/('profile-%d.json'%time.time_ns())
        gate.parent.mkdir(exist_ok=True)
        require(sha(config)==spec['after'][PROFILE] and gate.parent.resolve()==gate.parent
                and not gate.exists(),'profile drift')
        os.replace(str(config),str(gate))
        sync_dir(config.parent)
        sync_dir(gate.parent)
    for name in [UI,RENDER,ENTRY]:
        if name in steps:
            atomic_copy(root/'before'/name,APP/name,spec['before'][name],spec['after'][name])
    http(UI,spec['before'][UI])


def inspect_gate(root,expected):
    spec=verify_manifest(root,expected)
    for name in ORDER:
        require(sha(APP/name)==spec['after'][name],'installed data drift')
    for name in REPLACE:
        require(sha(root/'before'/name)==spec['before'][name],'invalid rollback backup')
    http(UI,spec['after'][UI])
    http(JS,spec['after'][JS])
    return spec


def publish(root,expected):
    spec=verify_manifest(root,expected)
    before=check_inventory({})
    http(UI,spec['before'][UI])
    stage_backup(root,spec)
    write_record(root,'before',dict(history=before,manifest=expected))
    changed=[]
    try:
        for name in ORDER:
            if name in (ENTRY,RENDER,PROFILE,UI):
                idle()
            if name in DEPENDENCIES and (APP/name).exists():
                require(sha(APP/name)==spec['after'][name],'dependency drift during apply')
                continue
            atomic_copy(root/'stage'/name,APP/name,spec['after'][name],spec['before'].get(name))
            changed.append(name)
        inspect_gate(root,expected)
        after=check_inventory(spec['after'])
        require(before==after,'history changed during installation')
        write_record(root,'applied',dict(history=after,manifest=expected,steps=changed))
    except Exception:
        # Also detect a completed swap if interruption happened immediately after os.replace.
        for name in REPLACE+[PROFILE]:
            if name not in changed and (APP/name).is_file() and sha(APP/name)==spec['after'][name]:
                changed.append(name)
        if changed:
            restore(root,spec,changed)
            write_record(root,'reverted',dict(manifest=expected,steps=changed))
        raise
    return {'action':'applied','manifest':expected,'preserved_jobs':before['valid_jobs'],
            'preserved_cache':before['cache_files'],'rule':json_file(APP/PROFILE)['rule']}


def rollback(root,expected):
    spec=verify_manifest(root,expected)
    check_inventory(spec['after'])
    for name in REPLACE:
        require(sha(root/'before'/name)==spec['before'][name],'invalid restoration backup')
    idle()
    restore(root,spec,ORDER)
    check_inventory({})
    write_record(root,'rollback',dict(manifest=expected))
    return dict(action='rollback',manifest=expected)


def main():
    import fcntl
    root=Path(__file__).resolve().parent
    validate_local(root)
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['preflight','apply','verify','rollback'])
    p.add_argument('manifest')
    args=p.parse_args()
    os.umask(0o077)
    with (root/'manifest.json').open('rb') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if args.action=='apply':
            result=publish(root,args.manifest)
        elif args.action=='rollback':
            result=rollback(root,args.manifest)
        elif args.action=='verify':
            spec=inspect_gate(root,args.manifest)
            check_inventory(spec['after'])
            result=dict(action='verified',manifest=args.manifest)
        else:
            spec=verify_manifest(root,args.manifest)
            check_inventory({})
            dependencies_clear(spec)
            http(UI,spec['before'][UI])
            result=dict(action='checked',manifest=args.manifest)
    print(json.dumps(result,sort_keys=True))


if __name__=='__main__':
    main()
