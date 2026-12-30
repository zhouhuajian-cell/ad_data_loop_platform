"""Expose reviewed Other and back-face boxes to the zero-copy simulation pool."""
from pathlib import Path
import sys

def build(source,out):
    s=source.read_text(encoding="utf8")
    def edit(old,new):
        nonlocal s
        if s.count(old)!=1:raise ValueError(old)
        s=s.replace(old,new)
    edit('function Za(){return kl.value=null,ke("export_sim_pool",{selected:T.value.size?[...T.value]:[]})}', '''async function Za(){
        if(d.value||!a.value)return;
        const id=a.value.id,selected=[...T.value];
        if(!window.confirm((selected.length?"从选中的 "+selected.length+" 帧":"从整个任务")+"按框提取 Other 和背面牌？34 类业务框、非标牌和待核实框不入池。"))return;
        d.value=true;V.value="";kl.value=null;
        try{
          const result=await se("",{action:"export_sim_pool",id,selected,scope:selected.length?"selected":"all_eligible"});
          if(a.value?.id===id)kl.value=result.job.sim_pool
        }catch(err){V.value=err.message}finally{d.value=false}
    }''')
    i=s.index('!a.value.fine35&&((ya=')
    j=s.index('9,ao))',i)
    s=s[:i]+'''(a.value.fine35||a.value.config.policy==="sk-tsr-v3")?(s(),u("button",{key:1,class:"btn secondary",disabled:d.value||!!U.value,onClick:Za,title:"按框提取非 34 类正面标牌和背面牌，混合帧保留业务标牌"},"Other + 背面转仿真池",'''+s[j:]
    edit('按框分流，背面仅用于仿真复核，非交通牌不入池','按框分流，Other 和背面标牌均可入仿真池，非交通牌不入池')
    edit('背面仿真池','已有背面池')
    edit('tsrStatus(a.value)+"　"', 'tsrStatus(a.value)+" · 非 34 类正面标牌及背面牌可转仿真池　"')
    edit('e[146]||(e[146]=k(" 张纯 OTHER 底图）：",-1)),n("span",mo,o(kl.value.path),1)', 'k(" 张，"+o(kl.value.boxes)+" 框）",1)')
    edit('nt.value?(s(),u("div",Wu,',"""!nt.value&&a.value.fine35&&["review","ready","delivered"].includes(a.value.state)?(s(),u("div",{key:"sim-candidates",class:"line"},[
        n("button",{type:"button",class:"btn secondary",disabled:d.value,onClick:Za},"Other + 背面转仿真池",8,["disabled"]),
        n("small",{class:"muted"},"仅仿真复核 · 非 34 类正面标牌和背面牌按框入池，不作交付"),
        kl.value&&kl.value.source_job===a.value.id?(s(),u("span",{key:"sim-created"},o(kl.value.count)+" 张 · "+o(kl.value.boxes)+" 框 · "+o(kl.value.pool_id),1)):r("",!0)
    ])):r("",!0),nt.value?(s(),u("div",Wu,""")
    edit('kl.value=result.job.sim_pool','kl.value={...result.job.sim_pool,source_job:id}')
    edit('kl.value?(s(),u("div",po,','kl.value&&kl.value.source_job===a.value.id?(s(),u("div",po,')
    edit('n("strong",Xs,o(a.value.config.task_name||(P.value?"以图搜图":a.value.config.labels.join(" / "))),1),','')
    out.write_bytes(s.encode())

if __name__=="__main__":build(*map(Path,sys.argv[1:]))
