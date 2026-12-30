from pathlib import Path
import os,sys,shutil,hashlib,subprocess,json,time
D=Path(__file__).resolve().parent
R=D.parents[1]
L=Path('/opt/ue5_synth')
B=D/'backup'
C=D/'code'
U='adloop-visual-country-v1.service'
panel=L/'dashboard/scene_panel.json'
tools=L/'tools'
approved=Path('/data/avsynth/experiments/obstacle-heads-20261230/approved.py')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def swap(source,target):
    assert target.resolve()==target and not target.is_symlink()
    assert subprocess.check_output(['findmnt','-T',str(target.parent),'-no','FSTYPE']).strip()==b'ext4'
    tmp=target.with_name('.'+target.name+'.sq8-v2')
    with tmp.open('xb') as f:
        f.write(source.read_bytes());f.flush();os.fsync(f.fileno())
    assert sha(source)==sha(tmp)
    os.chmod(tmp,0o644)
    os.replace(tmp,target)
def build():
    s=(B/'supervise.py').read_text()
    marker=" guard();lease=lock('supervisor')"
    hook="""
 request=ROOT/'switch-sq8'
 if request.is_file():
  action=request.read_text().strip()
  assert action in ('upgrade','revert')
  token=ROOT/('switch-sq8-'+action+'.claimed')
  assert not token.exists()
  request.replace(token)
  folder=ROOT/'versions/sq8-20261231-01'
  with (folder/'reports'/(action+'.log')).open('ab') as log:
   result=subprocess.run([sys.executable,'-Bu',str(folder/'cutover.py'),action],stdout=log,stderr=log)
   if result.returncode:msg('cutover aborted, keeping active database',result.returncode)
"""
    s=s.replace(marker,marker+hook)
    (C/'supervise.py').write_text(s)
    for p in C.glob('*.py'):compile(p.read_text(),p.name,'exec')
    scene=json.loads((D/'scene_panel.json').read_bytes())
    for f,h in scene['files'].items():assert sha(Path(scene['release'])/'tools'/f)==h
    specs=[(C/'visual_sq8.py',tools/'visual_sq8.py'),(C/'country_reuse.py',tools/'country_reuse.py'),(D/'scene_panel.json',panel)]
    for f in ('visual_sq8','retention','shared','gpu','audit','status','supervise'):
        specs.append((C/(f+'.py'),R/'code'/(f+'.py')))
    specs.append((C/'approved.py',approved))
    for src,dst in specs:
        if dst.exists():assert sha(B/dst.name)==sha(dst),dst
        else:assert dst.name in ('visual_sq8.py','retention.py')
    info={str(dst):dict(new=sha(src),prior=sha(dst) if dst.exists() else None) for src,dst in specs}
    with (D/'reports/release.json').open('x') as f:json.dump(info,f,sort_keys=True,indent=2)
    for src,dst in specs:swap(src,dst)
def switch(action):
    assert __debug__ and D==Path('/data/avsynth/state/visual-country-v1/versions/sq8-20261231-01') and subprocess.check_output(['systemctl','is-active',U]).strip()==b'active'
    if action=='upgrade':build()
    deployed=json.loads((D/'reports/release.json').read_bytes())
    for file,item in deployed.items():assert sha(Path(file))==item['new'],file
    assert not (R/('switch-sq8-'+action+'.claimed')).exists()
    with (R/'switch-sq8').open('x') as f:f.write(action)
    subprocess.run(['systemctl','restart',U],check=True)
    for _ in range(90):
        report=D/'reports'/(action+'.json')
        if report.exists():
            print(report.read_text());return
        if (D/'reports'/(action+'.log')).exists() and b'Traceback' in (D/'reports'/(action+'.log')).read_bytes():break
        time.sleep(1)
    raise RuntimeError('verify active database and log before continuing')
if __name__=='__main__':
    assert len(sys.argv)==2 and sys.argv[1] in ('upgrade','revert')
    switch(sys.argv[1])
