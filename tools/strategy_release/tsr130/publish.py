import os, sys, hashlib, signal, subprocess, json, time, urllib.request, shutil
from pathlib import Path
panel=Path('/opt/ue5_synth/dashboard')
dest=panel.parent/'tools/frame_screen.py'
proc=Path('/proc')/str(int(sys.argv[1]))
assert (proc/'cwd').resolve()==panel and (proc/'fd/3').resolve()==panel/'logs/.panel.lock'
assert (proc/'cmdline').read_bytes().split(b'\0')[2:4]==[b'server.py',b'8010']
env=dict(i.split('=',1) for i in (proc/'environ').read_text().split('\0') if '=' in i)
for d in (panel,dest,Path.cwd()):
    assert subprocess.check_output(['findmnt','-T',str(d),'-no','FSTYPE']).strip()==b'ext4'
def tasks():
    with urllib.request.urlopen('http://localhost:8010/api/tasks/summary',timeout=6) as r:
        return {t['job']:t['state'] for t in json.load(r)['unified_tasks']}
def switch(src):
    tmp=dest.with_suffix('.swap')
    assert not tmp.exists() and not dest.is_symlink()
    shutil.copy2(src,tmp)
    tmp.replace(dest)
def start():
    with open('panel.log','ab') as log:
        p=subprocess.Popen(['/usr/bin/python3','-B','server.py','8010'],cwd=panel,env=env,stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
    try:
        for _ in range(90):
            time.sleep(.15)
            if p.poll()!=None:raise RuntimeError('panel exited')
            try:
                now=tasks()
                assert before.keys()==now.keys()
                print('panel',p.pid,len(now))
                return
            except OSError:pass
        raise RuntimeError('panel timeout')
    except BaseException:
        if p.poll() is None:p.terminate();p.wait(timeout=10)
        raise
src=Path('frame_screen.py')
backup=Path('before.py')
if 'rollback' in sys.argv:
    assert dest.read_bytes()==src.read_bytes()
    src,backup=backup,src
else:
    assert hashlib.sha256(dest.read_bytes()).hexdigest()=='068d6cb7212cec26ab212193fc236b2a42d7d711f17c78bbb61198c8a873b257'
    if not backup.exists():shutil.copy2(dest,backup)
    assert backup.read_bytes()==dest.read_bytes()
compile(src.read_bytes(),str(src),'exec')
entry=panel/'v2/index.html'
new=Path('entry.html')
old=Path('before-entry.html')
if not old.exists():shutil.copy2(entry,old)
assert hashlib.sha256(old.read_bytes()).hexdigest()=='6063ded7838527b0b008d87828c37773b92ff741619ab6e1f333bf67cdcb79d5'
if 'rollback' in sys.argv:new,old=old,new
assert old.read_bytes()==entry.read_bytes()
for f in json.loads(Path('files.json').read_text()):
    assert hashlib.sha256(Path(f).read_bytes()).hexdigest()[:14] in f
    dst=panel/'v2/assets'/f
    if not dst.exists():shutil.copy2(f,dst)
    assert dst.read_bytes()==Path(f).read_bytes()
before=tasks()
for job,state in before.items():
    if state in ('running','queued','packing'):
        assert job=='fc0334475bcb454ca4f60e2aa29555aa' and os.getsid(2678091)==2678091
        assert job.encode() in Path('/proc/2678091/cmdline').read_bytes()
for pid in (proc/'task'/proc.name/'children').read_text().split():
    assert (Path('/proc')/pid/'stat').read_text().split()[2]=='Z'
assert not subprocess.check_output(['ss','-Hant','state','established','sport','=',':8010']).strip()
switch(src)
os.kill(int(proc.name),signal.SIGTERM)
for _ in range(100):
    if not (proc/'cmdline').exists() or not (proc/'cmdline').read_bytes():break
    time.sleep(.05)
try:start()
except Exception:
    switch(backup)
    start()
    raise

tmp=entry.with_suffix('.semver')
assert not tmp.exists() and old.read_bytes()==entry.read_bytes()
shutil.copy2(new,tmp)
tmp.replace(entry)
