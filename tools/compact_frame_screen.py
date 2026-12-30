"""Rebuild the deployed FrameScreen chunk without changing its review or polling logic."""
import hashlib
from pathlib import Path
import sys

src, output = map(Path, sys.argv[1:])
raw = src.read_bytes()
if hashlib.sha256(raw).hexdigest() != "7c03b300fde50b4ef7379210b6013cc7bdfe529c86b4125d0ffd357d0560e1f9":
    raise ValueError("invalid base chunk")
text = raw.decode()


def edit(old, new):
    global text
    if text.count(old) != 1:
        raise ValueError(old)
    text = text.replace(old, new)


summary = """
const compactTask = {
  props: ["job","jobs","locked","stateLabel","change"],
  setup(props) {
    const expanded=f(false);
    return ()=>{
      const job=props.job, cfg=job.config, fine=job.fine35;
      const goal=Object.values(cfg.goals||{});
      const title = item=>item.config.task_name || item.config.target || item.config.labels?.join(" / ") || "未命名任务";
      const items=props.jobs.some(x=>x.id===job.id)?props.jobs:[job,...props.jobs];
      const stat=(key,value)=>u("span",{class:"rc-stat"},[key,u("b",null,String(value))]);
      const name=title(job);
      return u("div",{class:"rc-summary"},[
        u("select",{"aria-label":"项目任务",title:name,disabled:props.locked,value:job.id,
          onChange:event=>{expanded.value=false;props.change(event.target.value)}},
          items.map(x=>u("option",{value:x.id,key:x.id},title(x)+(items.filter(y=>title(y)===title(x)).length>1?" · "+new Date(x.created*1000).toLocaleString():"")))),
        u("span",{class:"rc-state", "data-state":job.state},props.stateLabel),
        stat("已扫描",job.scanned||0),
        stat("候选",(job.matched||0)+(goal.length===1?" / "+goal[0]:"")),
        fine?.completed?stat("已细分",fine.classified+" 框"):null,
        job.confirmed?stat("已确认",job.confirmed):null,
        job.excluded?stat("已排除",job.excluded):null,
        job.unreadable?u("b",{class:"rc-warn"},"不可读 "+job.unreadable):null,
        u("button",{class:"rc-toggle",type:"button","aria-expanded":expanded.value,
          onClick:()=>expanded.value=!expanded.value},expanded.value?"收起详情 ▴":"任务详情 ▾")
      ])
    }
  }
};
"""
edit('const semStatus=f(null);',summary+'const semStatus=f(null);')
edit('As={class:"line"}','As={class:"line rc-main"}')
edit('u("div",As,[u("strong",null,','''u("div",As,[!P.value&&!a.value.faces?(n(),El(compactTask,{
key:a.value.id,job:a.value,jobs:Se.value,locked:c.value,change:ue,
stateLabel:a.value.stopping?"正在保存":a.value.state==="review"?"待复核":Jt[a.value.state]
},null,8,["job","jobs","locked","stateLabel"])):r("",!0),u("strong",null,''')
edit('!oe.value&&Se.value.length?(n(),s("div",Ms,',
     '!oe.value&&Se.value.length&&(P.value||!a.value||a.value.faces||rl.value||L.reviewBatch)?(n(),s("div",Ms,')
edit('Ve.length&&(il.value="已提交 "+Ve.length+" 个项目 · "+Ve.join("、"))',
     'Ve.length&&(il.value=Ve.length>1?"已提交 "+Ve.length+" 个项目":"",Jl.length||(m.value=!1))')
edit('ut($.job),t==="export_sim_pool"', 'ut($.job),t==="search"&&(m.value=!1),t==="export_sim_pool"')
edit('nl.value!==""||Bl.value?(n(),s("small",os,','(m.value||P.value)&&(nl.value!==""||Bl.value)?(n(),s("small",os,')
edit('u("small",ks,o(Ua.value)+"。"+', 'u("details",{class:"rc-project"},[u("summary",null,"项目管理与路径"+(Ue.value.length?" · 另选 "+Ue.value.length+" 个项目":""),1),u("small",ks,o(Ua.value).replace(/。+$/,"")+"。"+')
edit('Ve.project)),1))])):r("",!0),!oe.value&&Se.value.length','Ve.project)),1))])])):r("",!0),!oe.value&&Se.value.length')
edit('xt=f(!1),ul=S(', 'xt=f(h.mode==="object"),ul=S(')
edit('vu={key:3,class:"line"}','vu={key:3,class:"line rc-fine"}')
edit('mu={key:5,class:"muted"},yu={key:6,class:"line"}','mu={key:5,class:"muted rc-meta"},yu={key:6,class:"line rc-meta"}')
edit('ku={key:7,class:"line muted"}','ku={key:7,class:"line muted rc-meta"}')
edit('Xs={key:6}', 'Xs={key:6,class:"rc-checkpoint"}')
edit('iu={key:1,class:"path muted"}','iu={key:1,class:"path muted rc-meta"}')
edit('a.value.fps||a.value.reused||a.value.rejected_repeat?(n(),s("details",tu,',
     'a.value.config.tsr_route||a.value.fps||a.value.reused||a.value.rejected_repeat?(n(),s("details",tu,')
edit('u("summary",null,"检测详情",-1)),a.value.fps?', '''u("summary",null,"检测详情",-1)),a.value.config.tsr_route?(n(),s("small",{key:"route",class:"rc-route"},o(a.value.config.tsr_route.policy)+(a.value.tsr_stats?" · QC3 复检 "+o(a.value.tsr_stats.checked)+" 框，匹配 "+o(a.value.tsr_stats.matched)+" 框（去重前）":""),1)):r("",!0),a.value.fps?''')
edit('u("summary",null,"任务来源 · "+o(cl(a.value.config).length)+" 个目录 · "+o(a.value.config.group_name||"历史任务"),1)', 'u("summary",null,"来源目录（"+o(cl(a.value.config).length)+"）",1)')
edit('o(l.name),9,qn)', 'o(l.name.replace(/^路径 · (.{12}).{10,}(.{10}) · ([a-f0-9]{8})$/,"$1…$2 · $3")),9,qn)')
edit('key:1,class:"source-project","aria-label":"清洗项目"', 'key:1,class:"source-project",title:Ae.value?.name,"aria-label":"清洗项目"')
edit('!Yl.value&&!st.value?(n(),s("label",bs,', '!Yl.value&&!st.value&&!(Ne.value.length===1&&/^(交通标牌|交通标志牌?|道路标牌|tsr|traffic signs?)$/i.test(Ne.value[0].trim()))?(n(),s("label",bs,')
edit('class:"btn secondary",disabled:c.value||!z.value.size||!!U.value,onClick:e[61]', 'class:"btn secondary rc-output",disabled:c.value||!z.value.size||!!U.value,onClick:e[61]')
edit('key:2,class:"btn",disabled:c.value||!z.value.size||!!U.value,onClick:e[62]', 'key:2,class:"btn rc-output",disabled:c.value||!z.value.size||!!U.value,onClick:e[62]')
output.write_bytes(text.encode())
