"""Version the task-center asset and preserve all other production import mappings."""
from pathlib import Path
from hashlib import sha256
import sys,json,os
base=Path(__file__).resolve().parent


def patch_pager(js):
    for old,new in [
        (',ze=15,_o=sn(', ',_o=sn('),
        ('setup(wo){const ve=', 'setup(wo){const taskRows=k(15);let disconnectTaskFit;const ve='),
        ('xe.value.length/ze','xe.value.length/taskRows.value'),
        ('(I.value-1)*ze','(I.value-1)*taskRows.value'),
        ('xe.value.slice(n,n+ze)','xe.value.slice(n,n+taskRows.value)'),
        ('return an(()=>{me(),He(),', '''return an(()=>{disconnectTaskFit=fitTaskPage(rows=>{
            if(rows===taskRows.value)return;
            const first=(I.value-1)*taskRows.value;
            taskRows.value=rows;
            I.value=1+Math.floor(first/rows);
        });me(),He(),'''),
        ('un(()=>{window.removeEventListener("click",Y)', 'un(()=>{disconnectTaskFit?.();window.removeEventListener("click",Y)'),
        ('ws={class:"pager"}','ws={class:"pager",role:"navigation","aria-label":"任务翻页"}')
    ]:
        if js.count(old)!=1:raise ValueError(old)
        js=js.replace(old,new)
    return js


def build():
    raw=(base/"TaskCenterView-BfQQqxqH.js").read_bytes()
    assert sha256(raw).hexdigest()=="f5fe8608507c630f2106e12643c6813b853db0730c4fe1bcab800292b5b9d9d8"
    js=raw.decode()
    helper=(base/"taskPageFit.js").read_text(encoding="utf8").replace("export function fitTaskPage", "function fitTaskPage")
    js=patch_pager(js)
    (base/"pager.mjs").write_bytes((helper+"\n"+js).encode())


def deploy():
    web=Path("/opt/ue5_synth/dashboard/v2")
    index=web/"index.html"
    backup=base/"before.html"
    if not backup.exists():
        raw=index.read_bytes()
        assert sha256(raw).hexdigest()=="199589bbccccaf292500fac7678addaf164f00da00456e87a2db2621fa22f8a8"
        backup.write_bytes(raw)
    else:
        assert index.read_bytes()==(base/"published.html").read_bytes()
    def asset(name,ext):
        data=(base/name).read_bytes()
        filename="TaskPager-"+sha256(data).hexdigest()[:12]+ext
        (web/"assets"/filename).write_bytes(data)
        return "/v2/assets/"+filename
    text=backup.read_text()
    tag='<script type="importmap">'
    a=text.index(tag)+len(tag)
    b=text.index("</script>",a)
    imports=json.loads(text[a:b])
    imports["imports"]["/v2/assets/TaskCenterView-BfQQqxqH.js"]=asset("pager.mjs",".js")
    css=asset("taskPageFit.css",".css")
    text=(text[:a]+json.dumps(imports)+text[b:]).replace("</head>",'<link rel="stylesheet" href="'+css+'">\n</head>')
    (base/"next.html").write_text(text)
    os.replace(base/"next.html",index)
    (base/"published.html").write_bytes(index.read_bytes())
    print(imports["imports"],css)


if __name__=="__main__":
    {"build":build,"deploy":deploy}[sys.argv[1]]()
