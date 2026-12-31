import {a as el,r as ref,k as mount,w as watch} from "./index-DP8Zmg3b.js"
export const groups=[
 ["overview","数据总览"],["assets","数据资产","links"],["real","数据分布","tags"],
 ["jobs","挖掘与仿真","sim"],["versions","版本管理"],["storage","存储与运维"]
]
export const subs={assets:"国家与日期",links:"跨业务关联",real:"真实数据分布",tags:"帧级标签",jobs:"任务与反馈",sim:"仿真产出"}
export const valid=t=>typeof t==="string"&&groups.some(([a,,b])=>t===a||t===b)
const fmt=x=>typeof x==="number"?x.toLocaleString("zh-CN"):String(x??"—")
const gb=b=>b==null?"—":(b/1e9).toFixed(2)
const sum=(rows,k)=>rows.reduce((a,r)=>a+r[k],0)
const node=(tag,cls,children)=>el(tag,{class:cls},children)
const note=t=>node("p","dc-note",t)
const title=t=>node("h3","dc-title",t)
const button=(name,click)=>el("button",{type:"button",class:"btn secondary",onClick:click},name)
function cards(items){return node("div","dc-cards",items.map(([label,value,hint])=>node("div","dc-card",[
 node("span","",label),node("strong","",fmt(value)),node("small","",hint)])))}
function table(headers,rows){
 if(!rows.length)return note("暂无对应记录")
 return node("div","dc-scroll",[el("table",null,[el("thead",null,[el("tr",null,headers.split("|").map(h=>el("th",null,h)))]),
 el("tbody",null,rows.map(row=>el("tr",null,row.map(v=>el("td",null,fmt(v))))))])])
}
let cache,flight
function load(force=false){
 if(flight)return flight
 if(!force&&cache&&Date.now()-cache.time<60000)return Promise.resolve(cache.data)
 flight=fetch("/v2/data-management/catalog.json",{cache:"no-store"}).then(r=>{if(!r.ok)throw Error(r.status);return r.json()})
 .then(data=>{if(!data.asof||!data.days?.length)throw Error("快照缺失");cache={time:Date.now(),data};return data})
 .finally(()=>flight=null)
 return flight
}
export const Catalog={
 props:["tab","revision","go"],
 setup(p){
 const data=ref(cache?.data),err=ref(""),country=ref(""),vehicle=ref(""),date=ref(""),busy=ref(false)
 async function refresh(force){busy.value=true;try{data.value=await load(force);err.value=""}catch{err.value="目录同步失败，请刷新重试。"}finally{busy.value=false}}
 mount(()=>refresh(false));watch(()=>p.revision,()=>refresh(true));watch(()=>p.tab,()=>refresh(false))
 function select(label,values,r,change){
 return el("select",{"aria-label":label,value:r.value,onChange:e=>{r.value=e.target.value;change?.()}},
 [el("option",{value:""},"全部"+label),...[...new Set(values.filter(Boolean))].sort().map(x=>el("option",{value:x},x))])
 }
 return ()=>{
 const d=data.value
 if(!d)return note(err.value||"正在加载数据目录…")
 const all=d.days,countries=[...new Set(all.map(r=>r.cc))].sort()
 const free=d.sizes.find(r=>r.business==="free")?.bytes
 const content=[note((err.value||"")+"统一目录  ·  "+d.asof+"  ·  每 15 分钟同步"+(busy.value?"  ·  正在刷新":""))]
 const add=(...parts)=>content.push(...parts)
 const metrics=rows=>cards([["登记位置",sum(rows,"n"),"logs_new · 按位置去重"],["可检索帧",sum(rows,"ready"),"已生成视觉向量"],["向量待处理",sum(rows,"pending"),"不含异常和仅业务引用"],["精选 FP16",sum(rows,"kept"),"保留原始特征的样本"]])
 if(p.tab==="overview"){
 const n=sum(all,"n"),indexed=sum(all,"ready"),external=sum(all,"external_only")
 const rows=countries.map(cc=>{const a=all.filter(r=>r.cc===cc);return [cc,...["n","ready","pending","errors","external_only","kept"].map(k=>sum(a,k))]}).sort((a,b)=>b[2]-a[2])
 add(metrics(all),node("div","dc-strip",[
 node("strong","",countries.length+" 个国家或地区"),node("span","","登记位置可检索率 "+(n?(100*indexed/n).toFixed(1)+"%":"—")),node("span","","仅业务引用 "+fmt(external)),
 node("span","","索引异常 "+fmt(sum(all,"errors"))),node("span","","本地可用 "+gb(free)+" GB"),button("查看资产明细",()=>p.go("assets"))]),
 title("各国视觉索引"),note("登记位置 = 可检索 + 待处理 + 异常 + 仅业务引用。各国按可检索帧数排序，精选样本不重复计入总量。"),
 table("国家|登记位置|可检索|待处理|异常|仅业务引用|精选 FP16",rows),
 title("每日变化"),note("按当日最新目录快照统计净变化。相邻两天都有记录时显示增量，采集日期单独在数据资产中查看。"),
 table("日期|登记位置|可检索帧|可检索净增",d.trend.map((r,i,a)=>[r.date,r.registered,r.ready,i&&Date.parse(r.date)-Date.parse(a[i-1].date)===86400000?r.ready-a[i-1].ready:null]).reverse()))
 }else if(p.tab==="assets"){
 const a=all.filter(r=>!country.value||r.cc===country.value),b=a.filter(r=>!vehicle.value||r.vehicle===vehicle.value),rows=b.filter(r=>!date.value||r.day===date.value)
 add(node("div","dc-strip",[select("国家",countries,country,()=>vehicle.value=date.value=""),select("车辆目录",a.map(r=>r.vehicle),vehicle,()=>date.value=""),select("日期",b.map(r=>r.day),date),button("重置",()=>country.value=vehicle.value=date.value="")]),
 metrics(rows),note("按采集日期和车辆目录统计。无日期或零帧的条目表示清单尚未提供日期或帧记录。"),
 table("国家|车辆目录|采集日期|登记|可检索|待处理|异常|仅业务引用|精选 FP16",rows.map(r=>[r.cc,r.vehicle||"—",r.day||"—",r.n,r.ready,r.pending,r.errors,r.external_only,r.kept])))
 }else if(p.tab==="links"){
 add(note("同一位置 ID 可以被多个任务引用。下表按引用计数，内容摘要用于识别重复画面。"),table("业务|核对状态|引用",d.links.map(r=>[r.family,r.status,r.n])),title("跨业务共用样例 · 最多 30 条"),table("国家|日期|业务|内容摘要前缀|位置 ID",d.samples.map(r=>[r.cc,r.day,r.roles,r.content,r.id])))
 }else if(p.tab==="jobs"){
 add(node("div","dc-strip",[node("strong","","纳管任务 "+d.jobs.length),button("任务中心",()=>p.go("/tasks")),button("挖掘池",()=>p.go("/workbench/prepare?pools=1"))]),
 note("仅列入统一目录中的 logs_new 任务。不同任务可能重复命中同一帧，扫描量和命中量不合并为资产总数。"),
 table("类型|名称|状态|扫描|命中|模型或策略|任务 ID",d.jobs.map(r=>[r.kind,r.name,r.state,r.scanned,r.hits,r.version,r.job])),title("障碍物复核记录"),table("来源|国家|类别|类型|数量",d.feedback.map(r=>[r.source,r.country,r.category,r.kind,r.n])))
 }else if(p.tab==="versions"){
 add(title("模型与版本"),table("业务|版本|关联版本或权重|清单摘要|报告摘要",d.versions.map(r=>[r.family,r.version,r.depends||"—",r.manifest,r.report||"—"])))
 }else if(p.tab==="storage"){
 const h=d.history,days=h.length>1?(Date.parse(h[0].day)-Date.parse(h.at(-1).day))/86400000:0,rate=days>=7?(h.at(-1).bytes-free)/days:0
 add(cards([["本地可用",gb(free)+" GB","服务器整盘"],["预计耗尽",rate>0?Math.floor(free/rate)+" 天":"—","需至少 7 天且净占用增长"],["重复内容组",d.duplicates[0].groups,"按内容摘要"],["额外位置",d.duplicates[0].extra||0,"时间和轨迹可能不同"]]),
 title("存储占用"),note("业务占用仅含纳管目录，按十进制 GB 统计。"),table("业务目录|已占用 GB|较昨日变化 GB",d.sizes.filter(r=>!["free","total"].includes(r.business)).map(r=>[r.business,gb(r.bytes),gb(r.growth)])),title("生命周期候选 · 仅提示，不自动删除"),table("业务|检查结果|大小 GB|相对路径",d.files.map(r=>[r.business,r.action,gb(r.bytes),r.path])))
 }
 return node("section","dc-content",content)
 }
 }
}
