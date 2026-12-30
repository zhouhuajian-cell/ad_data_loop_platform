"""Update existing console presentation strings without rebuilding unrelated views."""
from pathlib import Path
import re,json,hashlib,os,sys,subprocess
root=Path("/opt/ue5_synth/dashboard/v2")
stage=Path(__file__).resolve().parent
sys.path.insert(0,str(root.parents[1]/"tools"))
from check_review_views import verify_views

def scan(html,mapping):
 found={}
 q=[re.search(r'src="(/v2/assets/index-[^"]+\.js)"',html)[1]]
 while q:
  url=q.pop()
  if url in found:continue
  f=root/'assets'/Path(mapping.get(url,url)).name
  if not f.exists():continue
  s=f.read_text()
  found[url]=(f,s)
  for name in set(re.findall(r'(?:assets/|\./)([\w.-]+\.js)["\x27]',s)):
   q.append('/v2/assets/'+name)
 return found

def publish():
    assert sys.flags.optimize==0
    for folder in (stage,root,root/"assets"):
        assert folder.resolve()==folder
        assert subprocess.check_output(["findmnt","-no","FSTYPE","-T",str(folder)]).strip()==b"ext4"
    index=root/"index.html"
    raw=index.read_bytes()
    assert hashlib.sha256(raw).hexdigest()=="8ff229963bd04b01cebbb8ac1b415cf351b1ee1c86ff6d3a9f0e48ceaf5c989a"
    html=raw.decode()
    marker='<script type="importmap">'
    a=html.index(marker)+len(marker)
    b=html.index("</script>",a)
    imports=json.loads(html[a:b])
    mapping=imports['imports']
    files=scan(html,mapping)
    updated={}
    for url,(path,text) in files.items():
        if "清洗" not in text:continue
        data=text.replace("清洗","挖掘").encode()
        assert "挖掘挖掘".encode() not in data and not path.is_symlink()
        name=Path(url).name.rsplit("-",1)[0]+"-Mining"+hashlib.sha256(data).hexdigest()[:12]+".js"
        asset=root/"assets"/name
        if not asset.exists():
            with asset.open("xb") as f:f.write(data)
        assert asset.read_bytes()==data
        mapping[url]="/v2/assets/"+name
        updated[url]=text.count("清洗")
    assert len(updated)==9 and sum(updated.values())==49
    main=next(k for k in updated if k.startswith("/v2/assets/index-"))
    html=(html[:a]+json.dumps(imports)+html[b:]).replace('src="'+main+'"','src="'+mapping[main]+'"')
    after=scan(html,mapping)
    assert len({p for p,_ in after.values()})==len(files) and all("清洗" not in s for _,s in after.values())
    verify_views(index,html)
    (stage/"before.html").write_bytes(raw)
    (stage/"after.html").write_text(html)
    tmp=root/".mining-labels.html"
    with tmp.open("x") as f:f.write(html)
    assert index.read_bytes()==raw
    os.replace(tmp,index)
    print(len(files),len(updated),sum(updated.values()),mapping[main])

if __name__=="__main__":publish()
