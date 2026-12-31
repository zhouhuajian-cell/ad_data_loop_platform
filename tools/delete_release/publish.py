import os, sys, hashlib, signal, subprocess, json, time, urllib.request, shutil
from pathlib import Path
panel=Path('/opt/ue5_synth/dashboard')
dest=panel.parent/'tools/task_delete.py'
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
src=Path('task_delete.py')
backup=Path('before.py')
if 'rollback' in sys.argv:
    assert dest.read_bytes()==src.read_bytes()
    src,backup=backup,src
else:
    assert hashlib.sha256(dest.read_bytes()).hexdigest()=='fb3454eacaedb1497cc09f8a24b97be1b7e852835ab79b7e924052be0e3ae6e1'
    if not backup.exists():shutil.copy2(dest,backup)
    assert backup.read_bytes()==dest.read_bytes()
compile(src.read_bytes(),str(src),'exec')
before=tasks()
for job,state in before.items():
    if state in ('running','queued','packing'):
        assert job=='3511ea6c2dee49b592447f3f630197f4' and os.getsid(2417728)==2417728
        assert job.encode() in Path('/proc/2417728/cmdline').read_bytes()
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
