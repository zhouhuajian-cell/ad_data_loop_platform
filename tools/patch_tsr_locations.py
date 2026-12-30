"""Preserve the pinned console module, add full-frame fit and per-target comparisons."""
from pathlib import Path
import hashlib,sys
def build(source,out):
    ui=Path(__file__).resolve().parents[1]/"frontend/src"
    raw=source.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="3f023370e0b6109a28b6db6abcdf801c1e7d0c32d31072cbc9d09ef6619be394"
    s=raw.decode()
    helper=(ui/"tsrLocations.js").read_text(encoding="utf8").replace("export function","function")
    s=helper+"\n"+s
    def replace(old,new,count=1):
        nonlocal s
        assert s.count(old)==count,(old,s.count(old))
        s=s.replace(old,new)
    replace('["viewer-grid play-fit-grid",{single:', '["viewer-grid play-fit-grid",{"tsr-locations":p.value==="TSR",single:')
    replace('Ye.value,{aspectRatio:', 'Ye.value,{"--frame-ratio":(r.value.width||1920)/(r.value.height||1080),aspectRatio:',2)
    replace('key:"ro"+n,class:"bbox real"','key:"ro"+n,"data-caption":signCaption(r.value,l,n,"原图").text,class:w(["bbox real",{"tag-left":signCaption(r.value,l,n,"原图").left}])')
    replace('key:"so"+n,class:w(["bbox",','key:"so"+n,"data-caption":signCaption(r.value,l,n,"仿真").text,class:w(["bbox",{"tag-left":signCaption(r.value,l,n,"仿真").left,flagged:l.display_mismatch},')
    replace('||"target"),1)],4)','||"target"),1)],6)')
    for key in ("ro","so"):
        i=s.index('key:"'+key+'"+n,"data-caption"')
        j=s.index('],6))),128)',i)
        s=s[:j]+'],14,["data-caption"]'+s[j+3:]
    out.write_bytes(s.encode())

if __name__=="__main__":build(*map(Path,sys.argv[1:]))
