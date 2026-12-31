from pathlib import Path
import hashlib,json,shutil,os,sys
R=Path('/opt/ue5_releases/semantic35-rc2-1231')
E=Path('/data/avsynth/experiments/tsr-focus-1231')
T=Path('/opt/ue5_synth/tools')
JOB='3511ea6c2dee49b592447f3f630197f4'
RO=E/('RO-'+JOB)
D=Path('/data/avsynth/state/frame_screen')/JOB
DB='fine35-2.sqlite3'
runner=T/'run_fine35_rc16.py'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def patch(s):
    s=s.replace('    return result\n\n\n@contextmanager','''    if version == "semantic35-1.0.0-rc.2":
        import release_head
        return release_head.apply(im,boxes,eng,result)
    return result


@contextmanager''')
    assert 'release_head.apply(' in s
    s=s.replace('    names = load_35_classes()','    names = load_35_classes()')
    s=s.replace('    fingerprint = hashlib.sha256(json.dumps([rows, country, detector, version],','''    if engine == "rc16" and mode == "lite":
        location="/opt/ue5_releases/semantic35-rc2-1231"
        if location not in sys.path:sys.path.insert(0,location)
        import release_head
        release_head.weights()
        version=release_head.VERSION
    fingerprint = hashlib.sha256(json.dumps([rows, country, detector, version],''')
    assert 'version=release_head.VERSION' in s
    return s
if __name__=='__main__':
    assert R==Path.cwd()
    assert sha(runner)=='6a1bc37504b83650e9fea18517f4edc007ce7b8693ff1add0f49de0e93a8dd59'
    assert sha(D/DB)=='76610007aa19a2ecbef4d595fc7f248ed311e8bc3c9960a46797df005ae86a9d'
    assert sha(D/'rows.json')=='dec11ad2497415293f5f35499b874286168f0239042b6a034c5f0d051b50333e'
    for p,n in [(runner,'before.py'),(D/DB,'before.db'),(D/'approved.json','before-approved.json')]:
        if not Path(n).exists():shutil.copy2(p,n)
        assert sha(p)==sha(Path(n))
    for src in [E/'semantic35.npz',E/'direction.npz',E/'express.npz',E/'focus-v4.npz',RO/'rc2/review_head.npz',RO/'rc2/zone.npz',RO/'rc2/icon.npz']:
        shutil.copy2(src,R/src.name)
    s=Path('ro_tri2.py').read_text()
    Path('appearance.py').write_text('import cv2,numpy as np\nfrom focus import norm\n'+s[s.index('def appearance('):s.index('def train_tri(')])
    files=list(R.glob('*.npz'))+[R/p for p in ('appearance.py','focus.py','release_head.py','classify35.py','ro_predict2.py')]
    Path('manifest.json').write_text(json.dumps({f.name:sha(f) for f in files},indent=2))
    s=patch(runner.read_text());compile(s,'candidate.py','exec')
    Path('candidate.py').write_text(s)
    print('stage',sha(Path('candidate.py')))
