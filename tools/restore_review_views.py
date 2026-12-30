"""Install compatible route modules without replacing the current shell or other views."""
import hashlib,json,os,subprocess
from pathlib import Path
from check_review_views import verify_views

def publish(stage,web):
    for p in [stage,web,web/"assets"]:
        assert subprocess.check_output(["findmnt","-T",str(p),"-no","FSTYPE"]).strip()==b"ext4"
    index=web/"index.html"
    raw=index.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="7ffc40f3d47336975e01c125b2c1f39083f250d58bc6dd55390d286c505ea558"
    text=raw.decode()
    def install(data,suffix):
        name="Review-"+hashlib.sha256(data).hexdigest()[:16]+suffix
        target=web/"assets"/name
        if not target.exists():
            with target.open("xb") as f:f.write(data)
        assert target.read_bytes()==data
        return "/v2/assets/"+name
    mapping={}
    for name,file in (("TaskCenterView-BORrlagj","recover-tasks"),("ResultView-DaP7lNc6","recover-result")):
        data=(stage/(file+".mjs")).read_bytes()
        assert b"index-DP8Zmg3b.js" in data
        mapping["/v2/assets/"+name+".js"]=install(data,".js")
    css=install(b"\n".join((stage/name).read_bytes() for name in
        ("taskPageFit.css","recover-tasks.css","tsrLocations.css")),".css")
    assert 'type="importmap"' not in text
    marker='<script type="module"'
    assert text.count(marker)==1
    text=text.replace(marker,'<script type="importmap">'+json.dumps({"imports":mapping})+'</script>\n    '+marker)
    text=text.replace("</head>",'<link rel="stylesheet" href="'+css+'">\n  </head>')
    verify_views(index,text)
    (stage/"before.html").write_bytes(raw)
    (stage/"after.html").write_text(text)
    tmp=web/".review-entry.tmp"
    with tmp.open("x") as f:f.write(text)
    assert index.read_bytes()==raw
    os.replace(tmp,index)
    print(mapping,css)

if __name__=="__main__":
    publish(Path(__file__).resolve().parent,Path("/opt/ue5_synth/dashboard/v2"))
