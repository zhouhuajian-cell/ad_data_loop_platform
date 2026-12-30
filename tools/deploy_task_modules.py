"""Publish a UI-only task filter refresh over the approved identity bundle."""
import hashlib,os,subprocess
from pathlib import Path

def publish():
    here=Path.cwd()
    base=Path("/opt/ue5_synth/dashboard/v2")
    entry=base/"index.html"
    for p in (here,entry,base/"assets"):
        assert subprocess.check_output(["findmnt","-T",str(p),"-no","FSTYPE"]).strip()==b"ext4"
    raw=entry.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="7883cb38b3a83d1b3dbe940ab911cc3c16b3d0ca9648afc57b2e17e4cb771880"
    with (here/"before-modules.html").open("xb") as f:f.write(raw)
    html=raw.decode()
    for old,src,ext in (("Identity-ab4f8256e482.js","module.mjs","js"),("Identity-0dca530dd5db.css","module.css","css")):
        buf=(here/src).read_bytes()
        new="Modules-"+hashlib.sha256(buf).hexdigest()[:12]+"."+ext
        assert html.count(old)==1
        with (base/"assets"/new).open("xb") as f:f.write(buf)
        html=html.replace(old,new)
        print(new)
    tmp=base/".index-modules.html"
    with tmp.open("x") as f:f.write(html)
    assert entry.read_bytes()==raw
    os.replace(tmp,entry)

if __name__=="__main__":publish()
