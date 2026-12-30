"""Build JS and CSS from the immutable TaskPager release. No installation step."""
import argparse
import hashlib
from pathlib import Path

PIN = "bfa57f65d7bbc6fa637c39d9b8093c48216a774db5f03d2b401f5eb5267f2555"
UI = Path(__file__).resolve().parents[1] / "frontend" / "src"


def build(source, script, css):
    raw = source.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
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

    edit(cols((20,10,11,11,9,15,9,15)),cols((30,8,8,10,8,13,8,15)))
    edit('s("th",null,"任务名称")','s("th",null,"任务名称 / 任务号")')
    edit('搜索任务名称 / ID / 路径…','搜索名称 / 任务号 / 版本 / 路径…')
    edit('${i.displayName} ${i.job}', '${registryTerms(i)} ${i.displayName} ${i.job}')
    edit('screenJob:n.job','screenJob:registryId(n)')
    edit('copyText(t.job,"任务 ID")','copyText(registryId(t),"任务 ID")')
    edit('copyText(r.value.job,"任务 ID")','copyText(registryId(r.value),"任务 ID")')
    edit('o(r.value.job)','o(registryId(r.value))')
    edit('e[74]||(e[74]=s("dt",null,"模块",-1))',
         's("dt",null,"运行版本"),s("dd",null,o(registryVersion(r.value)),1),e[74]||(e[74]=s("dt",null,"模块",-1))')
    edit('s("button",{type:"button",class:"task-link",title:H(t),onClick:R(c=>_e(t),["stop"])},o(H(t)),9,zn)',
         '''s("div",{class:"task-identity"},[
            s("button",{type:"button",class:"task-link",title:H(t),
                onClick:R(c=>t.screen?ue(t):_e(t),["stop"])},o(H(t)),9,zn),
            s("button",{type:"button",class:"task-no",title:"复制完整任务号 "+registryId(t),
                "aria-label":"复制完整任务号 "+registryId(t),onClick:R(c=>h(m).copyText(registryId(t),"任务号"),["stop"])},
                "#"+o(shortRegistryId(t))+" 复制",9,["title","aria-label","onClick"]),
            s("span",{class:S(["task-version",{unknown:registryVersion(t)==="未记录"}]),title:registryVersion(t)},
                "版本 · "+o(registryVersion(t)),11,["title"])
          ])''')
    script.write_bytes(text.encode("utf8"))
    css.write_bytes((UI / "taskIdentity.css").read_bytes())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "script", "css"):
        parser.add_argument(arg, type=Path)
    build(**vars(parser.parse_args()))
