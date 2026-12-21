<script setup lang="ts">
import {ref, computed, onMounted, onUnmounted} from "vue";
const emit = defineEmits(["pool","project"]);
const labels: Record<string,string> = {PENDING:"待判定",REVIEW:"待复核",APPROVED:"人工通过",AUTO_PASS:"自动通过",REJECTED:"已驳回",failed:"判定失败",running:"判定中",queued:"排队中",qc_passed:"质检通过",rendered:"已渲染",no_output:"未产出",unverified:"待核验",done:"已完成",verify_dimension:"维度复核"};
const dims: Record<string,string> = {time:"时段",weather:"天气",scene:"场景",objects:"交通参与者",static_obstacles:"静态障碍物",events:"事件",traffic_sign:"交通标志",road_shape:"道路形态",road_surface:"路面",junction:"路口"};
import {useRoute,useRouter} from "vue-router";
const route=useRoute();
const quality=ref(String(route.query.quality||""));
const qualityNames:Record<string,string>={verified:"已验证",confident:"校准高置信",pending:"待确认",conflict:"互斥冲突",unknown:"未知"};
const router=useRouter();
const job=ref(String(route.query.job||""));
const project=ref(String(route.query.project||"")), dim=ref(String(route.query.dim||"time")), status=ref(""), q=ref("");
const tagFilters=ref<{dim:string,val:string}[]>([]);
const scope=ref("verified"), verifyDim=ref("scene"), verifyValues=ref(""), verifyFrames=ref(""), verifyNote=ref("");
const page=ref(1), data=ref<any>(null), selected=ref<Record<string,any>>({});
const detail=ref<any>(null), frame=ref(0), note=ref(""), error=ref(""), busy=ref(false), loading=ref(false);
function dimensionValue(k:string) {
  const ev=detail.value?.evidence;
  const confirmed=ev?.confirmed?.[k]||[];
  if(confirmed.length) return confirmed.join(" · ");
  if(ev?.manual?.[k]) return "无（已人工核验）";
  if(!ev?.context && ["weather","scene","road_shape","road_surface","junction"].includes(k)) return "待判定";
  return "尚无确认标签";
}
function dimensionCandidates(k:string) {
  const q=detail.value?.evidence?.quality?.[k];
  return (q?.pending||[]).join(" · ");
}
const playing=ref(false), playSpeed=ref(6), buffering=ref(false), bufferDone=ref(0), playMode=ref(false);
const showBoxes=ref(true), clipBoxes=ref<Record<string,any>>({});
const currentFrameMeta=computed(()=>clipBoxes.value[String(frame.value)]||{width:0,height:0,boxes:[]});
const currentFrameBoxes=computed(()=>currentFrameMeta.value.boxes||[]);
const currentFrameSummary=computed(()=>{
  const m:Record<string,number>={};
  for(const b of currentFrameBoxes.value){const k=String(b.label||"obj");m[k]=(m[k]||0)+1;}
  return Object.entries(m).sort((a,b)=>b[1]-a[1]);
});
function boxColor(lbl:string){
  const l=String(lbl||"").toLowerCase();
  if(l.includes("sign")||l.includes("tsr")||l.includes("标")) return "#f59e0b";
  if(l.includes("light")||l.includes("灯")) return "#ef4444";
  if(l.includes("person")||l.includes("ped")||l.includes("人")) return "#ec4899";
  if(l.includes("car")||l.includes("truck")||l.includes("bus")||l.includes("车")) return "#38bdf8";
  return "#22c55e";
}
const SOURCE_BADGES: Record<string,{label:string;title:string;style:string}> = {
  GT: { label:"GT", title:"GT：有标注数据（XML 等）", style:"background:#166534;color:#dcfce7" },
  Lidar: { label:"Lidar", title:"Lidar：有雷达点云，无标注数据", style:"background:#0e7490;color:#e0f2fe" },
  Image: { label:"Image", title:"Image：纯图片数据", style:"background:#475569;color:#e2e8f0" },
};
function sourceBadge(kind?:string){
  return SOURCE_BADGES[kind||""] || SOURCE_BADGES.Image;
}
let playTimer=0;
let playToken=0;
const ids=computed(()=>Object.keys(selected.value));
const ready=computed(()=>scope.value==="verified" && ids.value.length>0 && Object.values(selected.value).every(x=>x.evidence_checked&&!["queued","running","failed"].includes(x.state)&&["AUTO_PASS","APPROVED"].includes(x.status)));
let controller: AbortController|undefined, record: AbortController|undefined;
let timer=0, debounce=0;
const pageCursors: Record<number,string> = {};
let cursorFilters="";
function image(id:string,i=-1,play=false) { return "/api/clip-flow/frame?id="+id+"&frame="+i+(play?"&play=1":""); }
async function load(n=1) {
  controller?.abort();
  const current=controller=new AbortController();
  void loadIntake();
  loading.value=true;
  window.clearTimeout(timer);
  try {
    const query=new URLSearchParams({quality:quality.value,scope:scope.value,job:job.value,project:project.value,dim:dim.value,tag_filters:JSON.stringify(tagFilters.value),status:status.value,q:q.value.trim(),page:String(n)});
    const filters=JSON.stringify([quality.value,scope.value,job.value,project.value,dim.value,tagFilters.value,status.value,q.value.trim()]);
    if(filters!==cursorFilters){ for(const key of Object.keys(pageCursors)) delete pageCursors[Number(key)]; cursorFilters=filters; }
    if(pageCursors[n]) query.set("after",pageCursors[n]);
    const r=await fetch("/api/clip-flow?"+query,{signal:current.signal});
    const x=await r.json();
    if(current.signal.aborted)return;
    if(!x.ok) throw new Error(x.error);
    data.value=x; project.value=x.project; emit("project",x.project); page.value=x.page; error.value="";
    if(x.items?.length) pageCursors[x.page+1]=x.items[x.items.length-1].id;
    if(!document.hidden && (x.syncing||x.jobs.running||x.jobs.queued||intakeJobs.value.some(j=>["queued","running"].includes(j.state)))) timer=window.setTimeout(()=>load(page.value),10000);
  }catch(e:any){if(!current.signal.aborted)error.value=e.message;}
  finally{if(!current.signal.aborted) loading.value=false;}
}
const intakeOpen=ref(route.query.intake==="1"), intakePath=ref(""), intakeProject=ref(""), intakeStep=ref(10), intakeJobs=ref<any[]>([]);
const intakeEvent=ref(true), intakeSampleEvery=ref(10), intakeWindowSeconds=ref(15), intakeStrideSeconds=ref(7.5);
const registerOpen=ref(false), nativePath=ref(""), nativeModule=ref("gnd"), nativeProject=ref("原始多传感器片段"), nativeStep=ref(1);
const lidarOpen=ref(false), lidarPath=ref(""), lidarProject=ref("Lidar原始数据"), lidarStep=ref(1);
function toggleEntry(kind:string){
  if(kind==="gt"){registerOpen.value=!registerOpen.value;intakeOpen.value=false;lidarOpen.value=false;}
  else{intakeOpen.value=!intakeOpen.value;registerOpen.value=false;lidarOpen.value=false;}
}
async function loadIntake(){
  try{const d=await (await fetch("/api/clip-flow/intake")).json();if(d.ok)intakeJobs.value=d.jobs;}
  catch{}
}
async function submitIntake(){
  if(!intakePath.value.trim()||!intakeProject.value.trim()||busy.value)return;
  busy.value=true;
  try{
    const d=await (await fetch("/api/raw/register_project",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({path:intakePath.value.trim(),project:intakeProject.value.trim(),step:Math.max(1,Math.min(100,Number(intakeStep.value)||1)),event_window:intakeEvent.value,sample_every:Math.max(1,Number(intakeSampleEvery.value)||10),window_seconds:Number(intakeWindowSeconds.value)||15,stride_seconds:Number(intakeStrideSeconds.value)||7.5})})).json();
    if(!d.ok)throw new Error(d.error);
    intakePath.value="";await loadIntake();
  }catch(e:any){error.value=e.message;}finally{busy.value=false;}
}
async function submitFull(){
  if(!intakePath.value.trim()||!intakeProject.value.trim()||busy.value)return;
  busy.value=true;
  try{
    const d=await (await fetch("/api/clip-flow/register_full",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({path:intakePath.value.trim(),project:intakeProject.value.trim(),step:Math.max(1,Math.min(100,Number(intakeStep.value)||1)),event_window:intakeEvent.value,sample_every:Math.max(1,Number(intakeSampleEvery.value)||10),window_seconds:Number(intakeWindowSeconds.value)||15,stride_seconds:Number(intakeStrideSeconds.value)||7.5})})).json();
    if(!d.ok)throw new Error(d.error);
    project.value=d.project;tagFilters.value=[];status.value="";q.value="";selected.value={};
    intakePath.value="";
    if(d.frames){
      intakeOpen.value=false;
      await load();await inspect({id:d.id,n:d.frames,tags:{},name:"全量数据片段"});
    }else{
      await loadIntake();await load();
    }
  }catch(e:any){error.value=e.message;}finally{busy.value=false;}
}
async function registerSensor() {
  if (!nativePath.value.trim() || busy.value) return;
  busy.value=true;
  try {
    const r=await fetch("/api/clip-flow/register_sensor",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({path:nativePath.value.trim(),module:nativeModule.value,project:nativeProject.value.trim(),step:Math.max(1,Math.min(100,Number(nativeStep.value)||1))})});
    const d=await r.json();
    if(!d.ok) throw new Error(d.error);
    registerOpen.value=false;project.value=d.project;tagFilters.value=[];status.value="";q.value="";selected.value={};
    await load();await inspect({id:d.id,n:d.frames,tags:{},name:"原始片段"});
  }catch(e:any){error.value=e.message;}finally{busy.value=false;}
}
async function registerLidar() {
  if (!lidarPath.value.trim() || busy.value) return;
  busy.value=true;
  try {
    const r=await fetch("/api/clip-flow/register_sensor",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({kind:"lidar",path:lidarPath.value.trim(),project:lidarProject.value.trim(),step:Math.max(1,Math.min(100,Number(lidarStep.value)||1))})});
    const d=await r.json();
    if(!d.ok) throw new Error(d.error);
    lidarOpen.value=false;project.value=d.project;tagFilters.value=[];status.value="";q.value="";selected.value={};
    await load();await inspect({id:d.id,n:d.frames,tags:{},name:"Lidar 原始片段"});
  }catch(e:any){error.value=e.message;}finally{busy.value=false;}
}
async function sensor(module: string) {
  if (!detail.value?.id || busy.value) return;
  busy.value = true;
  try {
    const result = await (await fetch("/api/clip-flow/sensor?" + new URLSearchParams({id:detail.value.id,module}))).json();
    if (!result.ok) throw new Error(result.error);
    router.push({path:"/workbench",query:{module,source:result.path,clip_uid:detail.value.id}});
  } catch (e:any) { error.value=e.message; close(); }
  finally { busy.value=false; }
}
function search(){window.clearTimeout(debounce); debounce=window.setTimeout(()=>load(),300);}
function reset(){job.value="";selected.value={};tagFilters.value=[];status.value="";q.value="";data.value=null;load();}
function hasTag(d:string,v:string){return tagFilters.value.some(f=>f.dim===d&&f.val===v);}
function toggleTag(v:string){
  const d=dim.value, i=tagFilters.value.findIndex(f=>f.dim===d&&f.val===v);
  if(i>=0)tagFilters.value.splice(i,1);else tagFilters.value.push({dim:d,val:v});
  selected.value={};load();
}
function removeTag(i:number){tagFilters.value.splice(i,1);selected.value={};load();}
function clearTagFilters(){tagFilters.value=[];selected.value={};load();}
function pick(x:any){
  if(selected.value[x.id])delete selected.value[x.id];
  else if(ids.value.length<100)selected.value[x.id]=x;
  else error.value="每批最多 100 段";
}
async function inspect(x:any,initial=0){
  stopPlay();
  playMode.value=false;
  record?.abort();
  const current=record=new AbortController();
  note.value="";frame.value=initial;
  detail.value={...x};
  clipBoxes.value={};
  try{
    const [d, b] = await Promise.all([
      fetch("/api/clip-flow?id="+x.id,{signal:current.signal}).then(r=>r.json()),
      fetch("/api/clip-flow/boxes?id="+x.id,{signal:current.signal}).then(r=>r.json()).catch(()=>({ok:false,frames:{}})),
    ]);
    if(!d.ok)throw new Error(d.error);
    if(!current.signal.aborted){
      detail.value={...x,...d};
      if(b?.ok && b.frames){clipBoxes.value=b.frames;}
    }
  }catch(e:any){if(!current.signal.aborted){error.value=e.message;detail.value=null;}}
}
function stopPlay(){
  playToken++;
  playing.value=false;
  buffering.value=false;
  if(playTimer){window.clearInterval(playTimer);playTimer=0;}
}
async function togglePlay(){
  if(!detail.value)return;
  if(playing.value||buffering.value){stopPlay();return;}
  const n=Math.max(1,Number(detail.value.n)||1);
  if(n<=1)return;
  if(frame.value>=n-1)frame.value=0;
  const token=++playToken, id=detail.value.id;
  playMode.value=true;
  buffering.value=true;
  bufferDone.value=0;
  const start=frame.value, ready=new Set<number>();
  let next=0;
  const preload=async()=>{
    while(token===playToken && next<n){
      const i=(start+next++)%n;
      try{const im=new Image();im.decoding="async";im.src=image(id,i,true);await im.decode();}catch{}
      if(token!==playToken)return;
      ready.add(i);bufferDone.value=ready.size;
    }
  };
  const workers=Promise.all([preload(),preload(),preload()]);
  while(token===playToken && !ready.has(start)){
    await new Promise(resolve=>window.setTimeout(resolve,30));
  }
  if(token!==playToken)return;
  buffering.value=false;
  playing.value=true;
  playTimer=window.setInterval(()=>{
    if(!detail.value){stopPlay();return;}
    const total=Math.max(1,Number(detail.value.n)||1);
    const following=(frame.value+1)%total;
    if(ready.has(following))frame.value=following;
  }, Math.max(60,Math.round(1000/playSpeed.value)));
  void workers;
}
async function verifyDimension(){
  if(!detail.value)return; busy.value=true;
  try{const x=await (await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:"verify_dimension",ids:[detail.value.id],dim:verifyDim.value,values:verifyValues.value.split("、").map(v=>v.trim()).filter(Boolean),frames:verifyFrames.value.split(/[,，]/).map(v=>Number(v.trim())-1),note:verifyNote.value})})).json();if(!x.ok)throw new Error(x.error);await inspect(detail.value);await load(page.value);verifyNote.value="";}catch(e:any){error.value=e.message;}finally{busy.value=false;}
}
function close(){stopPlay();playMode.value=false;record?.abort();detail.value=null;}
async function act(action:string,keys:string[]){
  if(busy.value)return;
  busy.value=true;
  try{
    const d=await (await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action,ids:keys,note:note.value})})).json();
    if(!d.ok)throw new Error(d.error);
    close(); selected.value={};await load(page.value);
  }catch(e:any){error.value=e.message;close();}
  finally{busy.value=false;}
}
function isTypingTarget(el:EventTarget|null){
  const node=el as HTMLElement|null;
  if(!node)return false;
  return node.tagName==="INPUT"||node.tagName==="TEXTAREA"||node.tagName==="SELECT"||!!node.isContentEditable;
}
function keydown(e:KeyboardEvent){
  if(e.key==="Escape"){close();return;}
  if(!detail.value||isTypingTarget(e.target))return;
  const n=Math.max(1,Number(detail.value.n)||1);
  if(e.code==="Space"||e.key===" "){
    e.preventDefault();
    if(n<=1)return;
    if(buffering.value)stopPlay(); else void togglePlay();
  }else if(e.key==="ArrowLeft"){
    e.preventDefault(); stopPlay(); frame.value=Math.max(0,frame.value-1);
  }else if(e.key==="ArrowRight"){
    e.preventDefault(); stopPlay(); frame.value=Math.min(n-1,frame.value+1);
  }
}
function onVisibilityChange(){
  if(document.hidden) window.clearTimeout(timer);
  else void load(page.value);
}
onMounted(async()=>{
  window.addEventListener("keydown",keydown);
  document.addEventListener("visibilitychange",onVisibilityChange);
  await load();
  if(route.query.id){
    const uid=String(route.query.id);
    const index=Math.max(0,Number(route.query.frame)||0);
    await inspect({id:uid,n:index+1,name:"来源片段",tags:{}},index);
  }
});
onUnmounted(()=>{stopPlay();document.removeEventListener("visibilitychange",onVisibilityChange);window.removeEventListener("keydown",keydown);controller?.abort();record?.abort();window.clearTimeout(timer);window.clearTimeout(debounce);});
</script>
<template>
<div class="flow">
  <div class="panel">
    <div class="bar">
      <select v-model="project" aria-label="项目" @change="reset"><option v-for="p in data?.projects" :key="p.project" :value="p.project">{{p.project}}</option></select>
      <input v-model="q" placeholder="搜索视频路径或 Clip ID" @input="search" />
      <button class="btn secondary" :class="{chosen:registerOpen}" title="有标注的 XML / 标定源数据" @click="toggleEntry('gt')">GT 入口</button>
      <button class="btn secondary" :class="{chosen:intakeOpen}" title="图片 / 视频 / Lidar 无标注源数据" @click="toggleEntry('full')">全量数据</button>
    </div>
    <div v-if="intakeOpen" style="display:grid;gap:8px">
      <div class="bar"><strong>全量数据</strong><span class="muted">图片/视频或 Lidar 片段，自动识别</span><label class="muted" style="display:inline-flex;align-items:center;gap:4px"><input type="checkbox" v-model="intakeEvent" /> 事件窗口</label><input v-model="intakePath" style="flex:1" placeholder="图片/视频目录，或含相机帧与 Lidar/雷达目录的片段目录" />
        <input v-model="intakeProject" placeholder="项目名称" />
        <label class="muted" style="display:inline-flex;align-items:center;gap:4px" title="每 N 帧取 1 帧；1 = 全收/default 0.5s sampling"><template v-if="!intakeEvent">抽帧 <input v-model.number="intakeStep" type="number" min="1" max="100" style="width:64px" /> 帧取 1</template><template v-else>事件窗口</template></label>
        <button class="btn" :disabled="busy||!intakePath||!intakeProject" @click="submitFull">入库</button>
        <button class="btn secondary" @click="loadIntake">刷新任务</button></div>
      <div v-if="intakeEvent" class="bar" style="margin-top:-2px">
        <label class="muted">每 <input v-model.number="intakeSampleEvery" type="number" min="1" max="100" style="width:56px" /> 帧取 1</label>
        <label class="muted">窗口 <input v-model.number="intakeWindowSeconds" type="number" min="1" step="0.5" style="width:64px" /> 秒</label>
        <label class="muted">步长 <input v-model.number="intakeStrideSeconds" type="number" min="0.2" step="0.5" style="width:64px" /> 秒</label>
        <small class="muted">事件窗口：10抽1 + 15秒窗口 + 7.5秒步长 = 50%重叠</small>
      </div>
      <div v-for="j in intakeJobs" :key="j.id" class="bar"><strong>{{j.project}}</strong><span>{{labels[j.state]||j.state}}</span><small>{{j.files||0}} 个源文件 · {{j.frames||0}} 帧</small><small :title="j.current">{{j.error}}</small></div>
    </div>
    <div v-if="registerOpen" class="bar" style="margin-top:10px">
      <strong>GT入口</strong>
      <input v-model="nativePath" placeholder="原始片段完整目录" style="flex:1" />
      <input v-model="nativeProject" placeholder="项目名称" />
      <select v-model="nativeModule"><option value="gnd">GND</option><option value="obj">OBJ</option></select>
      <label class="muted" style="display:inline-flex;align-items:center;gap:4px" title="每 N 帧取 1 帧；1 = 全帧">抽帧 <input v-model.number="nativeStep" type="number" min="1" max="100" style="width:64px" /> 帧取 1（1=全帧）</label>
      <button class="btn" :disabled="busy||!nativePath.trim()" @click="registerSensor">校验并登记</button>
    </div>
    <details style="margin-top:8px">
      <summary style="cursor:pointer;color:var(--muted)">筛选、标签分布与判定进度</summary>
      <div class="bar">
        <select v-model="dim" aria-label="分布维度" @change="load()"><option v-for="(label,k) in dims" :key="k" :value="k">{{label}}</option></select>
        <select v-model="status" aria-label="判定状态" @change="load()"><option value="">全部状态</option><option v-for="(count,key) in data?.statuses" :key="key" :value="key">{{labels[key] || key}} · {{count}}</option></select>
        <select v-if="job||Object.keys(data?.jobs||{}).length" v-model="job" @change="load()" aria-label="模型任务">
          <option value="">全部判定任务</option>
          <option v-for="state in ['queued','running','failed','done']" :key="state" :value="state">{{labels[state]||'已判定'}} {{data?.jobs?.[state]||0}}</option>
        </select>
      </div>
      <div v-if="data" class="bar"><strong>新标签</strong><small>扫描完成 {{data.evidence_status?.detection?.done||0}} 段 · 排队 {{data.evidence_status?.detection?.queued||0}} · 失败 {{data.evidence_status?.detection?.failed||0}} · 上下文候选 {{data.evidence_status?.context?.done||0}} 段 <template v-if="data.evidence_status?.recovered">· 已恢复源帧 {{data.evidence_status.recovered}} 段</template></small></div>
      <div v-if="data?.quality" class="facets">
        <button :class="{chosen:!quality}" @click="quality='';load()">全部状态</button>
        <button v-for="(name,key) in qualityNames" :key="key" :class="{chosen:quality===key}" @click="quality=String(key);tagFilters=[];selected={};load()">{{name}} {{data.quality[key]}}</button>
      </div>
      <div v-if="tagFilters.length" class="facets">
        <span class="muted">已选条件：</span>
        <button v-for="(f,i) in tagFilters" :key="f.dim+'|'+f.val" class="chosen" @click="removeTag(i)">{{dims[f.dim]||f.dim}} · {{f.val}} ×</button>
        <button @click="clearTagFilters()">清除全部</button>
      </div>
      <div v-if="data" class="facets">
        <button :class="{chosen:!tagFilters.length}" @click="clearTagFilters()">全部标签</button>
        <button v-for="f in data.facets" :key="f.val" :class="{chosen:hasTag(dim,f.val)}" @click="toggleTag(f.val)">{{f.val}} <b>{{f.n.toLocaleString()}}</b></button>
        <small v-if="!data.facets.length">当前维度尚无标签</small>
      </div>
      <small class="muted">新标签分布 · 同一片段可有多个标签</small>
    </details>
  </div>
  <div v-if="error||data?.sync_error" role="alert">{{error || '索引更新失败，仍使用上次快照'}} <button class="btn secondary" @click="load(page)">刷新</button></div>
  <div class="bar">
    <strong>{{loading?'加载中…':(data?.total||0).toLocaleString()+' 段'}}</strong>
    <button class="btn secondary" @click="data.items.forEach((x:any)=>{if(!selected[x.id])pick(x)})" :disabled="!data||loading">选本页</button>
    <button v-if="ids.length" class="btn secondary" @click="selected={}">清空已选 {{ids.length}}</button>
    <button v-if="ids.length" class="btn secondary" :disabled="busy||!ids.length" @click="act('judge',ids)">逐帧核验</button>
    <button v-if="ids.length" class="btn" :disabled="!ready" title="仅通过的片段可建池" @click="emit('pool',project,ids)">按选段建池</button>
    <span v-if="ids.length&&!ready" class="muted">需逐帧核验并通过复核</span>
    <button class="btn secondary prev" :disabled="page<=1||loading" @click="load(page-1)">上一页</button>
    <span>{{page}} / {{Math.max(1,Math.ceil((data?.total||0)/12))}}</span>
    <button class="btn secondary" :disabled="!data||page*12>=data.total||loading" @click="load(page+1)">下一页</button>
  </div>
  <div v-if="data && !data.total && !loading" class="panel">当前条件没有匹配片段 <button class="btn secondary" @click="reset">清除筛选</button></div>
  <div class="cards">
    <article v-for="x in data?.items" :key="x.id" class="panel" :class="{chosen:selected[x.id]}" style="cursor:pointer" @click="inspect(x)">
      <div class="bar"><input type="checkbox" :aria-label="x.name" :checked="!!selected[x.id]" @click.stop @change="pick(x)" />
        <span>{{labels[x.state]||labels[x.status]||x.status}} · {{dims[dim]}} {{qualityNames[x.quality]||"未知"}}</span><small class="muted">{{x.n}} 帧</small>
        <span v-if="x.data_kind" :title="sourceBadge(x.data_kind).title" :style="'font-size:11px;line-height:16px;padding:1px 7px;border-radius:4px;'+sourceBadge(x.data_kind).style">{{sourceBadge(x.data_kind).label}}</span>
      </div>
      <img loading="lazy" decoding="async" :src="image(x.id)" alt="预览不可用" />
      <div :title="x.video">{{x.name}}</div>
      <small class="muted">{{[...(x.tags.time||[]),...(x.tags.weather||[]),...(x.tags[dim]||[])].filter((v,i,a)=>a.indexOf(v)===i).join(' · ')||'暂无标签'}}</small>
      <router-link v-if="x.sim?.length" class="btn secondary" :to="{path:'/results/'+x.sim[0].job}" @click.stop>仿真结果 · {{labels[x.sim[0].status]||x.sim[0].status}}</router-link>
    </article>
  </div>
  <div v-if="detail" class="shade" @click.self="close">
    <section class="panel review" role="dialog" aria-label="片段复核">
      <div class="bar"><strong>{{detail.name}}</strong><span v-if="detail.data_kind" :title="sourceBadge(detail.data_kind).title" :style="'font-size:11px;line-height:16px;padding:1px 7px;border-radius:4px;'+sourceBadge(detail.data_kind).style">{{sourceBadge(detail.data_kind).label}}</span><button v-if="detail.native_sensor&&detail.evidence&&['APPROVED','AUTO_PASS'].includes(detail.status)" class="btn secondary" :disabled="busy" @click="sensor('obj')">OBJ 仿真</button>
        <button v-if="detail.native_sensor&&detail.evidence&&['APPROVED','AUTO_PASS'].includes(detail.status)" class="btn secondary" :disabled="busy" @click="sensor('gnd')">GND 仿真</button>
        <button class="btn secondary prev" @click="close">关闭</button></div>
      <small>{{detail.source_mapping?.resolved_video||detail.video}} · {{detail.start||detail.end?`${detail.start} – ${detail.end} 秒`:'时间未记录'}}</small>
      <div class="player-stage">
        <img :src="image(detail.id,frame,playMode)" alt="源帧不可用" />
        <svg
          v-if="showBoxes && currentFrameMeta.width && currentFrameMeta.height && currentFrameBoxes.length"
          class="box-overlay"
          :viewBox="`0 0 ${currentFrameMeta.width} ${currentFrameMeta.height}`"
          preserveAspectRatio="xMidYMid meet"
        >
          <g v-for="(b,bi) in currentFrameBoxes" :key="bi">
            <rect
              :x="b.box[0]"
              :y="b.box[1]"
              :width="Math.max(2, b.box[2] - b.box[0])"
              :height="Math.max(2, b.box[3] - b.box[1])"
              fill="none"
              :stroke="boxColor(b.label)"
              :stroke-width="Math.max(2, Math.round(currentFrameMeta.width / 520))"
            />
            <rect
              :x="b.box[0]"
              :y="Math.max(0, b.box[1] - Math.round(currentFrameMeta.width / 58))"
              :width="Math.max(60, (String(b.label).length + 5) * Math.round(currentFrameMeta.width / 115))"
              :height="Math.round(currentFrameMeta.width / 58)"
              :fill="boxColor(b.label)"
              fill-opacity="0.88"
            />
            <text
              :x="b.box[0] + 4"
              :y="Math.max(Math.round(currentFrameMeta.width / 72), b.box[1] - 4)"
              fill="#0b1220"
              :font-size="Math.max(12, Math.round(currentFrameMeta.width / 80))"
              font-weight="700"
            >{{ b.label }} {{ Math.round((b.confidence || 0) * 100) }}%</text>
          </g>
        </svg>
      </div>
      <div class="bar">
        <button class="btn" :disabled="(detail.n||1)<=1" @click="togglePlay">{{ buffering ? `缓冲中 ${bufferDone}/${detail.n}` : playing ? "暂停" : "播放" }}</button>
        <select v-model.number="playSpeed" aria-label="播放帧率">
          <option :value="2">2 fps</option><option :value="6">6 fps</option><option :value="10">10 fps</option>
        </select>
        <label style="display:inline-flex;align-items:center;gap:5px;font-size:12px;cursor:pointer">
          <input type="checkbox" v-model="showBoxes" /> 已核验轨迹框 ({{currentFrameMeta.boxes?.length||0}})
        </label>
        <input type="range" min="0" :max="Math.max(0,detail.n-1)" v-model.lazy.number="frame" style="flex:1" @input="stopPlay" /> {{frame+1}} / {{detail.n}}
      </div>
      <div class="bar" style="font-size:11px;margin-top:-2px"><span class="muted">快捷键：空格 播放/暂停 · ← / → 上一帧 / 下一帧</span></div>
      <div v-if="showBoxes" class="bar" style="font-size:12px;margin-top:4px">
        <span class="muted">当前帧检出：</span>
        <span v-for="[lbl,cnt] in currentFrameSummary" :key="lbl" :style="{background:'rgba(255,255,255,0.06)',borderLeft:`3px solid ${boxColor(lbl)}`,padding:'2px 7px',borderRadius:'4px'}">{{lbl}} ×{{cnt}}</span>
        <span v-if="!currentFrameSummary.length" class="muted">当前帧无检测框</span>
      </div>
      <p v-if="detail.error||error" role="alert">{{error||detail.error}}</p>
      <div class="bar"><input v-model="note" placeholder="复核意见（可选）" maxlength="500" />
        <button v-for="a in ['APPROVED','REJECTED','REVIEW','judge']" :key="a" :disabled="busy" class="btn secondary" @click="act(a,[detail.id])">{{labels[a]||'逐帧核验'}}</button></div>
      <div v-if="detail.evidence" class="panel">
        <strong>十维证据核验</strong>
        <div v-for="(label,k) in dims" :key="k" class="bar" style="padding:6px 0">
          <strong>{{label}} · {{qualityNames[detail.evidence.quality?.[k]?.state]||"未知"}}</strong><span>{{dimensionValue(k)}}</span>
          <span v-if="dimensionCandidates(k)" class="muted">候选：{{dimensionCandidates(k)}}（尚未确认）</span>
          <span v-for="(why,name) in detail.evidence.context?.ten_checks?.[k]?.review" :key="name" class="muted">建议复核 {{name}} · {{why}}</span>
          <span v-if="k==='events'" class="muted">当前自动事件主要覆盖横穿，空白不代表不存在其他事件</span>
          <span v-if="k==='static_obstacles' && !detail.evidence.context?.static_obstacle_observations" class="muted">暂无静态障碍物专项检测记录</span>
          
          
          <button class="btn secondary" @click="verifyDim=k;verifyValues=(detail.evidence.confirmed[k]||[]).join('、');verifyFrames=String(frame+1)">复核</button>
        </div>
        <div class="bar"><strong>{{dims[verifyDim]}}</strong><input v-model="verifyValues" placeholder="标签（用顿号分隔）"/><input v-model="verifyFrames" placeholder="证据帧号（逗号分隔）"/><button class="btn secondary" @click="verifyFrames=[...new Set([...verifyFrames.split(/[,，]/).filter(Boolean),String(frame+1)])].join(',')">引用当前帧</button><input v-model="verifyNote" placeholder="复核理由" /><button class="btn" :disabled="busy||!verifyNote.trim()||!verifyFrames" @click="verifyDimension">保存复核</button></div>
        <details><summary>逐帧检测、轨迹及复核证据</summary><pre>{{JSON.stringify({policy:detail.evidence.policy,object_policy:detail.evidence.object_policy,models:detail.evidence.models,source_hash:detail.evidence.source_hash,source_lineage:detail.evidence.source_lineage,source_mapping:detail.source_mapping,proof:detail.evidence.proof,manual:detail.evidence.manual,context:detail.evidence.context},null,2)}}</pre></details>
      </div>
      <div v-else class="facets"><span>待逐帧核验</span></div>
      <p v-for="h in detail.history" :key="h.at">{{new Date(h.at*1000).toLocaleString()}} · {{labels[h.action]}} · {{h.note}}</p>

    </section>
  </div>
</div>
</template>
<style>
.flow{display:grid;gap:14px;min-width:0}.flow .panel{padding:14px;min-width:0}.flow .bar,.flow .facets{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.flow .prev{margin-left:auto}.flow input:not([type=checkbox]),.flow select{height:34px;max-width:100%}.flow .facets{margin:14px 0;max-height:120px;overflow:auto}.flow .facets button{color:inherit;background:transparent;border:1px solid #394960;padding:6px 10px;border-radius:7px;cursor:pointer}.flow .facets b{color:#74b6ff}.flow .review .facets{max-height:none}.flow .review .facets span{background:#202e40;padding:5px 9px;border-radius:5px}.flow .chosen{border-color:#418fff;background:#162b47}.flow .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,310px),1fr));gap:12px}.flow article{content-visibility:auto;contain-intrinsic-size:auto 285px}.flow article>div:not(.bar){overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.flow img{display:block;width:100%;object-fit:contain;background:#090e15;margin:10px 0;aspect-ratio:16/9;cursor:pointer}.flow .shade{position:fixed;inset:0;z-index:1100;background:#050810f2;display:flex;justify-content:center;align-items:stretch;overflow:hidden}.flow .review{width:100vw;max-width:100vw;height:100vh;max-height:100vh;margin:0;border-radius:0;border:none;overflow:auto;overflow-wrap:anywhere;box-sizing:border-box;padding:20px 26px 36px}.flow .review img{width:100%;max-height:calc(100vh - 270px);margin:0;object-fit:contain}.flow .player-stage{position:relative;margin:10px 0;background:#090e15}.flow .box-overlay{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.flow .review pre{white-space:pre-wrap}.flow [role=alert]{color:#ffb250}
</style>
