"""Hot publish for new object searches without restarting queue holders."""
from pathlib import Path
import sys,subprocess,json,hashlib,os,shutil
base=Path(__file__).resolve().parent
tools=Path("/opt/ue5_synth/tools")
web=tools.parent/"dashboard/v2"
sys.path.insert(0,str(tools))
from check_review_views import verify_views

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(src,dest):
    tmp=dest.with_name("."+dest.name+".cache-release")
    assert not tmp.exists() and not tmp.is_symlink() and not dest.is_symlink()
    shutil.copy2(src,tmp)
    os.replace(tmp,dest)

def publish():
    queue=tools/"mining_queue.py"
    index=web/"index.html"
    for p in (base,tools,web,web/"assets",Path("/data/avsynth/state/frame_screen")):
        assert p.resolve()==p
        assert subprocess.check_output(["findmnt","-no","FSTYPE","-T",str(p)]).strip()==b"ext4"
    assert sha(index)=="e69076bae34c5d40ae4a7f79b7994f35d2126f094018ec45c7d6d1d2809c61ee"
    assert sha(queue)=="1698a0d72e8f2694a4a207a852cf63c6c7daff5a25b96577c53cb2bb8bb85401"
    assert (base/"smoke2.log").read_text().strip().endswith("PASS")
    files=["frame_cached_worker.py","frame_inference_cache.py","frame_review_compat.py","road_feedback.py"]
    for n in files+[queue.name]:
        compile((base/n).read_bytes(),n,"exec")
        if n in files:assert not (tools/n).exists()
    before=index.read_text()
    a=before.index('<script type="importmap">')+len('<script type="importmap">')
    b=before.index("</script>",a)
    mapping=json.loads(before[a:b])
    def asset(src,ext):
        dest=web/"assets"/("FrameCache-"+sha(src)[:16]+ext)
        if not dest.exists():put(src,dest)
        assert sha(dest)==sha(src)
        return "/v2/assets/"+dest.name
    key="/v2/assets/FrameScreen-CdhvJA46.js"
    assert mapping["imports"][key]=="/v2/assets/Project-75f536ff4a492d0f.js"
    mapping["imports"][key]=asset(base/"tsr-mode.mjs",".js")
    css=asset(base/"tsrMining.css",".css")
    html=(before[:a]+json.dumps(mapping)+before[b:]).replace("</head>",'<link rel="stylesheet" href="'+css+'">\n</head>')
    verify_views(index,html)
    archive=base/"backup"
    archive.mkdir()
    shutil.copy2(queue,archive/queue.name)
    shutil.copy2(index,archive/index.name)
    (base/"after.html").write_text(html)
    shutil.copymode(queue,base/queue.name)
    for n in files:put(base/n,tools/n)
    try:
        assert index.read_text()==before and sha(queue)==sha(archive/queue.name)
        put(base/queue.name,queue)
        assert os.access(queue,os.X_OK)
        put(base/"after.html",index)
        verify_views(index)
    except BaseException:
        if sha(queue)==sha(base/queue.name):put(archive/queue.name,queue)
        if index.read_text()==html:put(archive/index.name,index)
        raise
    print("ready",mapping["imports"][key],css)
if __name__=="__main__":publish()
