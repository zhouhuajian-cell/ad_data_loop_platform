"use strict";
const $=id=>document.getElementById(id);
const endpoint="/api/classification";
const root=new URL(location.href);
let task=root.searchParams.get("id")||"",page=1,label="",revision=0,active=null,editing=null,timer;
const labels=()=>$("categories").value.split(/[\n,，、;；]+/).map(s=>s.trim()).filter(Boolean);
function element(tag,content,cls=""){let el=document.createElement(tag);el.textContent=content;el.className=cls;return el}
function button(content,click,on=false){const b=element("button",content,on?"active":"");b.type="button";b.onclick=click;return b}
function error(e){$("error").textContent=e?.message||e||""}
async function api(params,body){
 const r=await fetch(endpoint+"?"+new URLSearchParams(params),{cache:"no-store",...(body?{method:"POST",headers:{"Content-Type":"application/json","X-Classification":"1"},body:JSON.stringify(body)}:{})});
 const result=await r.json();
 if(!result.ok)throw Error(result.error||"请求失败");
 return result
}
function policy(){
 const mode=$("strategy").value;
 const existing=new Map([...$("quota").querySelectorAll("input")].map(x=>[x.dataset.name,x.value]));
 $("quota").replaceChildren();
 $("policy").textContent=mode==="all"?"保留所有可读抽样帧，不按相似度丢图。":mode==="balanced"?"按最少类别数量，沿采集顺序均匀抽取。任一类别为零时均衡集为空。":"达到目标后仍继续全量分类。数量不足时只取实际可用数量。";
 if(mode==="quota")for(const name of labels().slice(0,24)){
 const l=element("label",name),n=document.createElement("input");n.type="number";n.required=true;n.min=1;n.max=1000000;n.value=existing.get(name)||100;n.dataset.name=name;l.append(n);$("quota").append(l)
 }
}
function preset(name,values){$("scheme").value=name;$("categories").value=values.join("\n");policy()}
function params(){return {id:task,label,page,subset:$("subset").value,uncertain:$("uncertain").checked?"1":"0"}}
function focus(on){document.body.classList.toggle("focus",on);$("fold").textContent=on?"新建分类":"收起配置"}
function choose(id){
 clearTimeout(timer);task=id;page=1;label="";active=null;revision++;$("uncertain").checked=false;$("subset").value="0";
 $("empty").hidden=!!task;$("result").hidden=true;error("");focus(!!id);
 if(id)root.searchParams.set("id",id);else root.searchParams.delete("id");
 history.replaceState(null,"",root);if(task)update()
}
async function jobs(){
 const data=await api({});
 $("presets").replaceChildren(...Object.entries(data.presets).map(([name,values])=>button(name,()=>preset(name,values))));
 $("jobs").replaceChildren(new Option("新建任务",""),...data.jobs.map(x=>new Option(x.name+" · "+x.id.slice(0,6),x.id)));
 $("jobs").value=task
}
function thumb(r,full=false){
 return "/api/frame-screen?"+new URLSearchParams({id:task,image:r.sha256,...full?{}:{thumb:"1"}})
}
function edit(r){
 editing=r;$("large").src=thumb(r,true);$("caption").textContent="第 "+(r.number+1)+" 张 · "+r.classes.join(" / ");
 $("path").textContent=r.path;
 const cfg=active.config;
 $("editor").replaceChildren(...cfg.labels.map(k=>{
 const l=element("label",""),n=document.createElement("input");n.type=cfg.multi?"checkbox":"radio";n.name="correction";n.value=k;n.checked=r.classes.includes(k);l.append(n,document.createTextNode(k));return l
 }));
 $("reason").textContent="初判 "+r.model_classes.join(" / ")+"　"+(r.review7b?"7B "+r.review7b:"")+(r.corrected?"　已纠正":"");
 $("save").disabled=!["review","stopped"].includes(active.state);
 $("viewer").showModal()
}
async function update(){
 clearTimeout(timer);const seq=++revision;
 if(!task)return;
 try{
 const result=await api(params());if(seq!==revision)return;
 const job=active=result.job,cfg=job.config,chosen=$("subset").value==="1",running=["running","queued"].includes(job.state);
 page=result.page;$("result").hidden=false;$("empty").hidden=true;
 $("title").textContent=cfg.task_name;
 $("info").textContent=cfg.scheme+" · "+(cfg.multi?"多标签":"单选")+" · 每 "+cfg.interval.value+" "+({frame:"帧",s:"秒",min:"分钟",h:"小时"}[cfg.interval.unit])+"取 1 帧 · "+({all:"全量分类",balanced:"均衡抽取",quota:"每类指定数量"}[cfg.strategy])+" · "+cfg.directories.length+" 个目录";
 $("status").textContent=job.state==="failed"?"失败":job.phase_name||job.state;
 $("summary").textContent="已扫 "+job.scanned+" / "+(job.planned||"—")+"　全量 "+job.matched+"　选出 "+(job.selected_count||0)+"　待复核 "+(job.review_count||0);
 $("progress").max=job.planned||1;$("progress").value=job.scanned;
 $("detail").textContent="不可读 "+job.unreadable+"　向量复用 "+(job.cache_hits||0)+"　7B 处理 "+(job.review_done||0)+" / "+(job.review_total||0)+"　人工纠正 "+(job.corrected||0)+"　任务 "+task;
 $("stop").hidden=!running;
 let counts=chosen?job.selected_counts:job.candidate_counts;
 const deficits=cfg.strategy==="quota"?cfg.labels.filter(x=>(job.candidate_counts[x]||0)<cfg.targets[x]).map(x=>x+" 缺 "+(cfg.targets[x]-(job.candidate_counts[x]||0))):[];
 $("warning").textContent=[job.error,job.review_warning,running?"":deficits.join("，"),!running&&cfg.strategy==="balanced"&&!job.selected_count?"均衡集为空，请查看全量结果。":""].filter(Boolean).join("　");
 const total=chosen?job.selected_count:job.matched;
 function filter(name){label=name;page=1;update()}
 $("counts").replaceChildren(button("全部 "+(chosen?job.selected_count:job.matched),()=>filter(""),!label),...cfg.labels.map(k=>button(k+" "+(counts[k]||0)+(total?" · "+((counts[k]||0)*100/total).toFixed(1)+"%":""),()=>filter(k),label===k)));
 $("grid").replaceChildren(...result.rows.map(r=>{
 const tile=element("article",""),image=new Image();image.loading="lazy";image.src=thumb(r);
 image.alt="图片不可用";const content=element("div","");
 content.append(element("b",r.export_classes.join(" / ")),element("small"," · #"+(r.number+1)));
 content.append(document.createElement("br"),element(r.ambiguous?"em":"small",r.corrected?"人工纠正":r.reused_correction?"复用纠正":r.ambiguous?"待复核 · "+(r.neighbor_suggestion?"相似帧建议 · ":"")+(r.review7b||"分数接近"):r.review7b?"7B "+r.review7b:"模型初判"));
 tile.append(image,content);tile.tabIndex=0;tile.onclick=()=>edit(r);tile.onkeydown=e=>{if(e.key==="Enter")edit(r)};return tile
 }));
 const pages=Math.max(1,Math.ceil(result.filtered/12));
 $("page").textContent=page+" / "+pages+" 页 · 当前 "+result.filtered+" 张";
 $("next").disabled=page>=pages;$("prev").disabled=page<=1;
 $("images").disabled=$("paths").disabled=!result.filtered||running;
 if(running)timer=setTimeout(update,4000)
 }catch(e){if(seq===revision)error(e)}
}
$("setup").onsubmit=async e=>{
 e.preventDefault();if($("start").disabled)return;
 const body={action:"start",scheme:$("scheme").value,name:$("name").value.trim(),directories:$("directories").value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean),
 labels:labels(),multi:$("multi").value==="multi",strategy:$("strategy").value,interval:{value:Number($("interval").value),unit:$("unit").value},
 targets:Object.fromEntries([...$("quota").querySelectorAll("input")].map(n=>[n.dataset.name,Number(n.value)])),review7b:$("judge").checked,feedback:$("learn").checked};
 if(body.labels.length<2||body.labels.length>24){error("请提供 2 到 24 个类别");return}
 $("start").disabled=true;error("");
 try{const result=await api({},body);choose(result.id);await jobs()}catch(e){error(e)}finally{$("start").disabled=false}
};
$("jobs").onchange=()=>choose($("jobs").value);
$("refresh").onclick=()=>{jobs().catch(error);update()};
$("fold").onclick=()=>focus(!document.body.classList.contains("focus"));
$("categories").oninput=$("strategy").onchange=policy;
$("prev").onclick=()=>{page--;update()};$("next").onclick=()=>{page++;update()};
$("uncertain").onchange=$("subset").onchange=()=>{label="";page=1;update()};
$("paths").onclick=$("images").onclick=e=>{
 const link=document.createElement("a");
 link.href=endpoint+"?"+new URLSearchParams({...params(),download:e.target.id});link.click()
};
$("stop").onclick=async()=>{if(confirm("停止当前分类任务并保留已经完成的批次？"))try{await api({},{action:"stop",id:task});update()}catch(e){error(e)}};
$("close").onclick=()=>$("viewer").close();
$("save").onclick=async()=>{
 const names=[...$("editor").querySelectorAll("input:checked")].map(n=>n.value);
 if(!names.length){$("reason").textContent="请至少选一类";return}
 $("save").disabled=true;
 try{await api({},{action:"correct",id:task,classes:names,number:editing.number,sha256:editing.sha256,revision:editing.corrected});
 $("viewer").close();update()}catch(e){$("reason").textContent=e.message}finally{$("save").disabled=false}
};
policy();jobs().then(()=>choose(task)).catch(error);
