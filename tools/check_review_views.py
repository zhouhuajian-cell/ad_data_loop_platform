"""Check the actual task/result bundles selected by the web entry, including import maps."""
import json,re
from pathlib import Path

def verify_views(index,html=None):
    base=Path(index).parent
    if html is None:html=Path(index).read_text(encoding="utf8")
    mapping={}
    for block in re.findall(r'<script[^>]*type="importmap"[^>]*>(.*?)</script>',html,re.S):
        mapping.update(json.loads(block).get("imports",{}))
    def asset(path):
        name=Path(path).name
        return (base/"assets"/name).read_text(encoding="utf8")
    entry=re.search(r'<script[^>]*src="(/v2/assets/index-[^"]+\.js)"',html)
    if not entry:raise ValueError("missing Vite entry")
    root=asset(entry[1])
    def page(name):
        key=re.search(name+r'-[\w-]+\.js',root)
        if not key:raise ValueError("no route chunk for "+name)
        url="/v2/assets/"+key[0]
        return asset(mapping.get(url,url))
    task=page("TaskCenterView")
    result=page("ResultView")
    frame_key=next((key for key in mapping if "/FrameScreen-" in key),None)
    if frame_key:
        frames=asset(mapping[frame_key])
    else:
        cleaning=page("DataCleaningView")
        key=re.search(r'FrameScreen-[\w-]+\.js',root+cleaning)
        frames=asset(key[0]) if key else cleaning
    for token in ("preview_delete_project","cache_hits","TSR 挖掘"):
        if token not in frames:raise ValueError("cleaning UI regression: missing "+token)
    css="\n".join(asset(x) for x in set(re.findall(r'/v2/assets/[\w-]+\.css',html)+
        re.findall(r'(?:TaskCenterView|ResultView)-[\w-]+\.css',root)))
    for code,markers in [(task,("task-version","strategy_version","--tasks-row","OBJ_min")),
                         (result,("tsr-locations","data-caption","requestFullscreen")),
                         (css,("--tasks-center","--tasks-row","task-version","tsr-locations"))]:
        for token in markers:
            if token not in code:raise ValueError("review UI regression: missing "+token)

if __name__=="__main__":
    import sys
    verify_views(sys.argv[1])
    print("PASS")
