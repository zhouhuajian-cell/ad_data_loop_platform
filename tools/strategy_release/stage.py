from pathlib import Path
import json,re,hashlib,sys
base=Path(__file__).resolve().parent
records=json.loads((base/'strategies.json').read_text())
assert len({(p,r) for p,r,_,_ in records})==len(records)
assert all(re.fullmatch(r'v\d+\.\d+\.\d+',v) for p,r,n,v in records)
def patch(source):
    code='''# Published contracts only. Task parameters and post-run classifiers are separate.
_STRATEGY_RELEASES = {
'''+''.join('    '+repr((p,r))+': '+repr((n,v))+',\n' for p,r,n,v in records)+'''}


def _strategy_release(config):
    route = config.get("tsr_route") or {}
    policy = route.get("policy") or config.get("policy") or ""
    router = config.get("bump_router") or ""
    if not isinstance(policy, str) or not isinstance(router, str):
        return {}
    item = _STRATEGY_RELEASES.get((policy, router))
    if not item:
        return {}
    return dict(strategy_name=item[0], strategy_version=item[1])


'''
    source=source[:source.index('def _assign_strategy_versions(')]+code+source[source.index('def _tsr_request('):]
    start=source.index('    registry=ROOT/"strategy-versions.json"')
    source=source[:start]+source[source.index('    return rows',start):]
    return once(source,'strategy_key=_strategy_key(c,runtime),','strategy_key=_strategy_key(c,runtime),**_strategy_release(c),')
def once(s,a,b):
    assert s.count(a)==1,a
    return s.replace(a,b)
def digest(data):return hashlib.sha256(data).hexdigest()
def checked(path,expected):
    assert digest(path.read_bytes()).startswith(expected),path
    return path.read_text()
if __name__=='__main__':
    if 'local' in sys.argv:
        path=base.parent/'frame_screen.py'
        path.write_text(patch(path.read_text(encoding='utf8')),encoding='utf8')
        sys.exit()
    root=Path('/opt/ue5_synth')
    web=root/'dashboard/v2'
    assets=web/'assets'
    code=patch(checked(root/'tools/frame_screen.py','96f694a880ff9c1d3ca6ecf04b8bfcaf77d5eca21b352b6d5c9f469ef235af7c'))
    compile(code,'frame_screen.py','exec')
    Path('frame_screen.py').write_text(code)
    entry=checked(web/'index.html','cbfb4fe54d5f253ee488ec7c69289539fe0311df2c5a6d150d0021c01af35414')
    def emit(name,s):
        p=name+'-'+digest(s.encode())[:14]+'.js'
        Path(p).write_text(s)
        return p
    t=checked(assets/'TaskCenterView-Parallel1.js','9a0bb95ad45128901b591fad98965aae15879995dd47221b3ab8a89cad508625')
    t=once(t,'if(task.screen)return task.screen.strategy_version || "未记录";','''if(task.screen){
    const r=task.screen;
    if(!r.strategy_name||!/^v\\d+\\.\\d+\\.\\d+$/.test(r.strategy_version))return "未记录";
    return r.strategy_name+" · "+r.strategy_version;
  }''')
    t=once(t,'s("th",null,"版本")','s("th",null,"策略 / 版本")')
    t=once(t,'s("dt",null,"运行版本")','s("dt",null,"策略 / 版本")')
    t=once(t,'title:registryPolicy(t)||registryVersion(t)','title:[registryVersion(t),registryPolicy(t)].filter(Boolean).join(" · "),style:{whiteSpace:"normal",lineHeight:"17px",overflowWrap:"anywhere"}')
    t=once(t,'o(registryVersion(t)),11','o(registryVersion(t).replace(" · ","\\n")),11')
    t=once(t,'whiteSpace:"normal",lineHeight:"17px"','whiteSpace:"pre-line",lineHeight:"17px"')
    task=emit('TaskCenter-SemVer',t)
    c=checked(assets/'Catalog-81291a59a93b11.js','81291a59a93b11b5')
    data=json.dumps([[name,v,p,r or '—'] for p,r,name,v in records],ensure_ascii=False)
    c=once(c,'add(title("模型与版本"),','add(title("挖掘策略发布版本"),note("每套策略独立编号。任务参数、地区和后续模型复核不改变策略版本。"),table("策略|版本|策略标识|附加路由",'+data+'),title("模型与版本"),')
    cat=emit('Catalog-SemVer',c)
    w=checked(assets/'Warehouse-Center-f506b56992bd37.js','f506b56992bd378b')
    warehouse=emit('Warehouse-SemVer',once(w,'Catalog-81291a59a93b11.js',cat))
    entry=once(once(entry,'TaskCenterView-Parallel1.js',task),'Warehouse-Center-f506b56992bd37.js',warehouse)
    Path('entry.html').write_text(entry)
    Path('files.json').write_text(json.dumps([task,cat,warehouse]))
    print(task,cat,warehouse)
