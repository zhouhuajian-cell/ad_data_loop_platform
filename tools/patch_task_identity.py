"""Build JS and CSS from the immutable TaskPager release. No installation step."""
import argparse
import hashlib
from pathlib import Path

PIN = "bfa57f65d7bbc6fa637c39d9b8093c48216a774db5f03d2b401f5eb5267f2555"
UI = Path(__file__).resolve().parents[1] / "frontend" / "src"


def build(source, script, css):
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest()=="2e1a709615ee582e2b06ded7dd78baf73b04169353b1e33608b80c351b8eae6e":
        from task_pager_release import patch_pager
        raw=patch_pager(raw.decode()).encode()
    if hashlib.sha256(raw).hexdigest() not in {PIN,"79e888419b511b0615e12641d8b512546cd442624171fe2a5628428e83885ad1"}:
        raise ValueError("unexpected TaskPager release")
    if script.exists() or css.exists() or css.resolve()==script.resolve():
        raise FileExistsError("new output paths required")
    text = raw.decode("utf8")
    helpers = [(UI / name).read_text(encoding="utf8").replace("export function ", "function ")
               for name in ("taskPageFit.js", "taskIdentity.js")]
    text = "\n".join(helpers) + "\n" + text[text.index("import{"):]

    def edit(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise ValueError("unexpected bundle shape: " + old)
        text = text.replace(old, new)

    def cols(widths):
        return ",".join('s("col",{style:{width:"%s%%"}})' % width for width in widths)

    start=text.index("function We(n){")
    stop=text.index("function _e(n){",start)
    edit(text[start:stop],"function We(n){return registryModule(n)}")
    view=(UI/"views/TaskCenterView.vue").read_text(encoding="utf8")
    start=view.index('<option value="ALL">模块：全部')
    options="".join(line.strip() for line in view[start:view.index("</select>",start)].splitlines())
    assert options.count("<optgroup")==3 and options.count("<option")==9
    start=text.index("dn('<option value=\"ALL\" data-v-dbb08485>模块：全部")
    stop=text.index("',9)",start)+4
    edit(text[start:stop],"dn('"+options+"',4)")
    detail='s("button",{type:"button",onClick:c=>ue(t)},"五维状态与路径详情",8,ps)'
    edit(detail,'s("button",{type:"button",onClick:c=>{h(m).copyText(registryId(t),"任务号");Y()}},"复制任务号 #"+o(shortRegistryId(t)),9,ps),'+detail)
    edit(cols((20,10,11,11,9,15,9,15)),cols((21,9,8,8,10,8,13,8,15)))
    edit('},"复制任务 ID",8,ls)', '},"复制任务号 #"+o(shortRegistryId(t)),9,ls)')
    edit('搜索任务名称 / ID / 路径…','搜索名称 / 任务号 / 版本 / 路径…')
    edit('${i.displayName} ${i.job}', '${registryTerms(i)} ${i.displayName} ${i.job}')
    edit('screenJob:n.job','screenJob:registryId(n)')
    edit('copyText(t.job,"任务 ID")','copyText(registryId(t),"任务 ID")')
    edit('copyText(r.value.job,"任务 ID")','copyText(registryId(r.value),"任务 ID")')
    edit('o(r.value.screen.policy)+" "+o(r.value.screen.router)','o(registryPolicy(r.value))')
    edit('o(r.value.job)','o(registryId(r.value))')
    edit('e[74]||(e[74]=s("dt",null,"模块",-1))',
         's("dt",null,"运行版本"),s("dd",null,o(registryVersion(r.value)),1),e[74]||(e[74]=s("dt",null,"模块",-1))')
    edit('s("button",{type:"button",class:"task-link",title:H(t),onClick:R(c=>_e(t),["stop"])},o(H(t)),9,zn)',
         '''s("div",{class:"task-identity"},[
            s("button",{type:"button",class:"task-link",title:H(t),
                onClick:R(c=>t.screen?ue(t):_e(t),["stop"])},o(H(t)),9,zn)
          ])''')
    edit('s("th",null,"任务名称")','s("th",null,"任务名称"),s("th",null,"版本")')
    edit('colspan:"7",class:"empty"','colspan:"10",class:"empty"')
    edit('s("td",null,o(We(t)),1)','''s("td",{class:S(["task-version",{unknown:registryVersion(t)==="未记录"}]),title:registryPolicy(t)||registryVersion(t)},o(registryVersion(t)),11,["title"]),s("td",null,o(We(t)),1)''')
    marker='e[68]||(e[68]=s("dt",null,"检测策略",-1))'
    edit(marker,'...(r.value.screen.mode==="object"?[s("dt",null,"TSR 挖掘"),s("dd",null,o(tsrModeText(r.value)),1)]:[]),'+marker)
    script.write_bytes(text.encode("utf8"))
    css.write_bytes((UI / "taskIdentity.css").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "script", "css"):
        parser.add_argument(arg, type=Path)
    build(**vars(parser.parse_args()))
