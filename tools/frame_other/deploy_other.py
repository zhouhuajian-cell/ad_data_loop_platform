import json,os,signal,subprocess,time,urllib.request,shutil,sys
from pathlib import Path
P=Path('/opt/ue5_synth/dashboard')
proc=Path('/proc')/str(int(sys.argv[1]))
env=dict(i.split('=',1) for i in (proc/'environ').read_text().split('\0') if '=' in i)
assert (proc/'cwd').resolve()==P and (proc/'fd/3').resolve()==P/'logs/.panel.lock'
assert (proc/'cmdline').read_bytes().split(b'\0')[2:4]==[b'server.py',b'8010']
for d in (P,Path.cwd(),Path('/data/avsynth/state')):
    assert subprocess.check_output(['findmnt','-T',str(d),'-no','FSTYPE']).strip()==b'ext4'
def idle():
    with urllib.request.urlopen('http://127.0.0.1:8010/api/tasks/summary',timeout=10) as r:
        tasks=json.load(r)['unified_tasks']
    busy={'queued','running','packing'}
    assert not any(t['state'] in busy for t in tasks)
    assert not any(json.loads(f.read_bytes())['state'] in busy for f in Path('/data/avsynth/state/frame_screen').glob('*/status.json'))
    for pid in (proc/'task'/proc.name/'children').read_text().split():
        assert (Path('/proc')/pid/'stat').read_text().split()[2]=='Z'
    assert not subprocess.check_output(['ss','-Hant','state','established','sport','=',':8010']).strip()
    return len(tasks)
def swap(src,dst):
    tmp=dst.with_name('.'+dst.name+'.other2')
    assert not tmp.exists() and not dst.is_symlink()
    shutil.copy2(src,tmp)
    tmp.replace(dst)
def start():
    with open('panel.log','ab') as log:
        p=subprocess.Popen(['/usr/bin/python3','-B','server.py','8010'],cwd=P,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
    for _ in range(90):
        time.sleep(.15)
        if p.poll()!=None:raise RuntimeError('panel exited')
        try:
            with urllib.request.urlopen('http://127.0.0.1:8010/v2/tasks',timeout=3) as r:
                if r.status==200:return p
        except OSError:pass
    p.terminate();p.wait(timeout=10)
    raise RuntimeError('timeout')
from stage_other import hashes,patch
rollback='rollback' in sys.argv
prev,curr=Path('before'),Path('.')
for name,digest in hashes.items():
    import hashlib
    assert hashlib.sha256((prev/name).read_bytes()).hexdigest()==digest
    assert (curr/name).read_text()==patch(name,(prev/name).read_text())
if rollback:prev,curr=curr,prev
for name in hashes:assert (P/name).read_bytes()==(prev/name).read_bytes()
n=idle()
stopped=False
new=None
try:
    for name in hashes:swap(curr/name,P/name)
    assert idle()==n
    os.kill(int(proc.name),signal.SIGTERM)
    stopped=True
    for _ in range(100):
        if not (proc/'cmdline').exists() or not (proc/'cmdline').read_bytes():break
        time.sleep(.05)
    new=start()
    if not rollback:
        subprocess.run(['/usr/bin/python3','-B','verify_other.py','live'],check=True)
    print('ok',new.pid,n)
except BaseException:
    for name in hashes:swap(prev/name,P/name)
    if stopped:
        if new:new.terminate();new.wait(timeout=10)
        print('restored',start().pid)
    raise
