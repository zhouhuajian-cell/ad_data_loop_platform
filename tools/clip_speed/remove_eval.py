import hashlib,sys
from pathlib import Path
web=Path('/opt/ue5_synth/dashboard/v2')
entry=web/'index.html'
page=web/'scene-eval-1230'
archive=Path.cwd()/page.name
old='ClipFlow-Speedc18e8cfea77e.js'
src=(web/'assets'/old).read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(src)=='c18e8cfea77e01621d604e62eac6fec852d8bc461ac2b5a87c660bd8e05d12b4'
s=src.decode()
i=s.index('a("a",{href:"/v2/scene-eval-1230/index.html"')
j=s.index('ea(fa,{class:"controls",title:"场景挖掘"',i)
assert s[i:j].endswith('"场景评测 ↗"),') and j-i<400
data=(s[:i]+s[j:]).encode()
assert b'scene-eval' not in data and '场景评测'.encode() not in data
name='ClipFlow-'+sha(data)[:14]+'.js'
def switch(b):
    tmp=web/'.clip-entry.new'
    assert not tmp.exists() and not entry.is_symlink()
    tmp.write_bytes(b)
    tmp.chmod(0o644)
    tmp.replace(entry)
before=Path('before.html')
if not before.exists():before.write_bytes(entry.read_bytes())
original=before.read_bytes()
assert sha(original)=='117bb7b2d14317860cd23e878975774ff4216c7b68977285f81b9d909b6b8153' and original.count(old.encode())==1
after=original.replace(old.encode(),name.encode())
if 'rollback' in sys.argv:
    assert entry.read_bytes()==after and not page.exists()
    archive.rename(page)
    switch(original)
else:
    assert entry.read_bytes()==original and not archive.exists()
    assert not page.is_symlink() and {p.name for p in page.iterdir()}=={'samples.json','index.html','calibration.js'}
    Path('candidate.mjs').write_bytes(data)
    if 'publish' in sys.argv:
        assert sys.argv[-1]==sha(data)
        out=web/'assets'/name
        if not out.exists():out.write_bytes(data)
        assert out.read_bytes()==data
        switch(after)
        try:page.rename(archive)
        except Exception:
            switch(original)
            raise
print(name,sha(data))
