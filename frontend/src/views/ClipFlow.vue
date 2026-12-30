<script setup lang="ts">
import {ref, computed, onMounted, onUnmounted, watch, nextTick} from "vue";
import MiningSort from "./MiningSort.vue";
import SceneSearch from "./SceneSearch.vue";
const emit = defineEmits(["pool","project"]);
const labels: Record<string,string> = {PENDING:"待判定",REVIEW:"待复核",APPROVED:"人工通过",AUTO_PASS:"自动通过",REJECTED:"已驳回",failed:"判定失败",running:"判定中",queued:"排队中",qc_passed:"质检通过",rendered:"已渲染",no_output:"未产出",unverified:"待核验",done:"已完成",verify_dimension:"维度复核"};
const dims: Record<string,string> = {time:"时段",weather:"天气",scene:"场景",objects:"交通参与者",static_obstacles:"静态障碍物",events:"事件",traffic_sign:"交通标志",road_shape:"道路形态",road_surface:"路面",junction:"路口"};
import {useRoute,useRouter} from "vue-router";
const route=useRoute();
const sceneId=ref(String(route.query.sceneTask||""));
const sceneTier=ref("auto");
const sceneOrder=ref("priority");
function sortScenes(value:string){
 sceneOrder.value=value;
 void load(1);
}
const tiers=[{id:"all",label:"全部候选"},{id:"priority",label:"优先复核"},{id:"standard",label:"普通候选"},
             {id:"uncertain",label:"证据不足"},{id:"tagged",label:"有标签支持"}];
const voteTitle:Record<string,string>={support:"模型支持",reject:"模型反对",unclear:"模型不确定"};
function sceneCaption(x:any){
 const f=x.scene_hit?.focus;
 if(!x.scene_hit)return "";
 const parts=["第 "+(x.scene_hit.display_frame+1)+" 帧"];
 if(x.scene_hit.capture_time)parts.push(x.scene_hit.capture_time);
 if(sceneOrder.value.startsWith("score")&&x.scene_hit.display_score!=null)parts.push("综合分 "+x.scene_hit.display_score.toFixed(3));
 if(f?.reason)parts.push(tiers.find(t=>t.id===x.scene_hit.grade)?.label||"待复核",
    f.tagged?"标签支持":f.weak_tag?"弱标签支持":x.scene_hit.raw_ref?"原帧检测":"无匹配标签",f.reason);
 if(f?.stable&&f.span)parts.push(f.sampled?"连续命中 "+f.verified_samples+" 个采样点":"连续 "+(f.span[1]-f.span[0]+1)+" 帧");
 if(f?.inferred)parts.push(...Object.values(f.inferred).map(v=>"推断 "+String(v)));
 if(typeof f?.human==="boolean")parts.push(f.human?"挖掘时人工已确认":"挖掘时人工已排除");
 if(x.scene_hit.vote)parts.push(voteTitle[x.scene_hit.vote]);
 return parts.join(" · ");
}
async function changeScene(id:string){
 const changed=sceneId.value!==id;
 if(changed){
  sceneId.value=id; sceneTier.value="auto";selected.value={};q.value="";
  status.value="";quality.value="";job.value="";tagFilters.value=[];
   if(!id)await router.replace({path:route.path,query:{tab:"clips",project:project.value}});
   else data.value=null;
 }
 if(!detail.value)await load(changed?1:page.value);
}
function tier(value:string){
 sceneTier.value=value;selected.value={};load();
}
const batchKey=String(route.query.review_batch||"");
const truckBatch=batchKey==="truck50"||batchKey==="truck100";
const batchSize=batchKey==="truck100"?100:50;
const reviewer=ref(localStorage.getItem("clipCalibrationReviewer")||"");
const decisionNames:Record<string,string>={yes:"有前方货车",no:"无前方货车",skip:"暂跳过"};
const reviewed=(r:any)=>r.decision==="yes"||r.decision==="no";
const quality=ref(String(route.query.quality||""));
const qualityNames:Record<string,string>={verified:"已验证",weak:"弱证据",none:"无",confident:"校准高置信",pending:"待确认",conflict:"互斥冲突",unknown:"未知"};
const router=useRouter();
const job=ref(String(route.query.job||""));
const project=ref(String(route.query.project||"")), dim=ref(String(route.query.dim||"time")), status=ref(""), q=ref("");
const tagFilters=ref<{dim:string,val:string}[]>(route.query.val && dims[String(route.query.dim)] ? [{dim:String(route.query.dim),val:String(route.query.val)}] : []);
const dimensionOptions=ref<Record<string,{val:string,n:number}[]>>({});
const openFilter=ref("");
const filterSearch=ref("");
const tagFilterOpen=ref(false);
let distributionRequest:AbortController|undefined;
let distributionProject="";
let distributionAt=0;
async function loadDimensions(p:string,force=false){
  if(!p||(!force&&distributionProject===p&&Date.now()-distributionAt<30000))return;
  distributionRequest?.abort();
  const request=distributionRequest=new AbortController();
  if(distributionProject!==p)dimensionOptions.value={};
  distributionProject=p;distributionAt=Date.now();
  try{
    const result=await (await fetch("/api/clip-flow?"+new URLSearchParams({all_dims:"1",view:"options",scope:scope.value,project:p}),{signal:request.signal})).json();
    if(result.ok&&!request.signal.aborted)dimensionOptions.value=result.dimensions||{};
  }catch{if(!request.signal.aborted)distributionAt=0;}
}
function selectedTags(key:string){return tagFilters.value.filter(f=>f.dim===key).map(f=>f.val);}
function filterValues(key:string){const keyword=filterSearch.value.trim().toLowerCase();return (dimensionOptions.value[key]||[]).filter(x=>!keyword||x.val.toLowerCase().includes(keyword));}
function showFilter(key:string){openFilter.value=openFilter.value===key?"":key;filterSearch.value="";if(openFilter.value)void loadDimensions(project.value);}
function closeFilter(){openFilter.value="";filterSearch.value="";}
function clearDimension(key:string){tagFilters.value=tagFilters.value.filter(f=>f.dim!==key);selected.value={};load();}
function cardTags(x:any){const tags=x.accepted_tags||x.tags;return [...new Set([...(tags.time||[]),...(tags.weather||[]),...tagFilters.value.flatMap(f=>tags[f.dim]||[]),...(tags[dim.value]||[])])].join(" · ");}
const scope=ref(["accepted","verified","review"].includes(String(route.query.scope))?String(route.query.scope):"accepted"), verifyDim=ref("scene"), verifyValues=ref(""), verifyFrames=ref(""), verifyNote=ref("");
const page=ref(1), data=ref<any>(null), selected=ref<Record<string,any>>({});
const detail=ref<any>(null), frame=ref(0), note=ref(""), error=ref(""), busy=ref(false), loading=ref(false);
const switchingClip=ref(false);
const clipIndex=computed(()=> (data.value?.items||[]).findIndex((item:any)=>item.id===detail.value?.id));
const pageSize=computed(()=>Number(data.value?.page_size)||15);
const clipPosition=computed(()=>clipIndex.value<0?0:(page.value-1)*pageSize.value+clipIndex.value+1);
const canPreviousClip=computed(()=>clipPosition.value>1);
const canNextClip=computed(()=>clipPosition.value>0&&clipPosition.value<(data.value?.total||0));
function dimensionValue(k:string) {
  const ev=detail.value?.evidence;
  const confirmed=ev?.confirmed?.[k]||[];
  const weak=ev?.weak_tags?.[k]||[];
  const labels=[...new Set([...confirmed,...weak])];
  if(labels.length) return labels.join(" · ");
  if(ev?.manual?.[k]) return "无（已人工核验）";
  if(!ev?.context && ["weather","scene","road_shape","road_surface","junction"].includes(k)) return "待判定";
  return (ev?.pending?.[k]?.length || Object.keys(ev?.weak_tags?.[k]||{}).length) ? "待确认" : "无";
}
function dimensionCandidates(k:string) {
  const q=detail.value?.evidence?.quality?.[k];
  return (q?.pending||[]).join(" · ");
}
const playing=ref(false), playSpeed=ref(6), buffering=ref(false), bufferDone=ref(0);
const showBoxes=ref(!truckBatch), showProjections=ref(false), clipBoxes=ref<Record<string,any>>({});
const displayedFrame=ref(-1), previewError=ref(""), previewAspect=ref(16/9);
const playerCanvas=ref<HTMLCanvasElement|null>(null);
const currentFrameMeta=computed(()=>clipBoxes.value[String(displayedFrame.value)]||{width:0,height:0,boxes:[]});
const frameGeometryMatches=computed(()=>{
  const meta=currentFrameMeta.value;
  return meta.width>0 && meta.height>0 && Math.abs(meta.width/meta.height/previewAspect.value-1)<.02;
});
const currentFrameBoxes=computed(()=>frameGeometryMatches.value
  ? (currentFrameMeta.value.boxes||[]).filter((b:any)=>b.source!=="xml_annotation"||showProjections.value)
  : []);
const currentFrameSummary=computed(()=>{
  const m:Record<string,number>={};
  for(const b of currentFrameBoxes.value){const k=String(b.label||"obj")+(b.source==="vision_candidate"?"（候选）":"");m[k]=(m[k]||0)+1;}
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
let previewSession=0;
let previewController:AbortController|undefined;
let prefetching=false;
const previewCache=new Map<number,HTMLImageElement>();
const pendingFrames=new Set<number>();
const ids=computed(()=>Object.keys(selected.value));
const ready=computed(()=>ids.value.length>0 && Object.values(selected.value).every(x=>x.simulation_eligible));
const productionModule=computed(()=>String(route.query.production||"").toUpperCase());
const sensorSelection=computed(()=>["OBJ","GND"].includes(productionModule.value));
const sensorReady=computed(()=>ids.value.length===1&&ready.value&&Boolean(Object.values(selected.value)[0]?.native_sensor)&&(productionModule.value!=="OBJ"||Boolean(Object.values(selected.value)[0]?.has_annotations)));
let controller: AbortController|undefined, record: AbortController|undefined;
let timer=0, debounce=0;
const pageCursors: Record<number,string> = {};
let cursorFilters="";
function image(id:string,i=-1,play=false) { return "/api/clip-flow/frame?"+new URLSearchParams({id,frame:String(i),...(play?{play:"1"}:{})}); }
async function load(n=1) {
  if(truckBatch){
    if(busy.value)return;
    loading.value=true;
    try{
      const x=await (await fetch("/api/clip-flow?review_batch="+batchKey,{cache:"no-store"})).json();
      if(!x.ok||x.batch!==batchKey||x.items.length!==batchSize)throw Error(x.error||"批次不完整");
      data.value=x;
      error.value="";
    }catch(e:any){error.value=e.message}finally{loading.value=false}
    return;
  }
  controller?.abort();
  const current=controller=new AbortController();
  void loadIntake();
  loading.value=true;
  window.clearTimeout(timer);
  try {
    const query=new URLSearchParams({quality:quality.value,scope:scope.value,job:job.value,project:project.value,dim:dim.value,tag_filters:JSON.stringify(tagFilters.value.map(f=>[f.dim,f.val])),status:status.value,q:q.value.trim(),page:String(n)});
    const filters=JSON.stringify([quality.value,scope.value,job.value,project.value,dim.value,tagFilters.value,status.value,q.value.trim()]);
    if(filters!==cursorFilters){ for(const key of Object.keys(pageCursors)) delete pageCursors[Number(key)]; cursorFilters=filters; }
    if(pageCursors[n]) query.set("after",pageCursors[n]);
    let r:Response;
    if(sceneId.value && !productionModule.value){
      const params:Record<string,string>={};
      query.forEach((val,key)=>{if(key!=="project"&&key!=="after")params[key]=val});
      r=await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},
         signal:current.signal,body:JSON.stringify({action:"mine_scene",job_action:"clips",job:sceneId.value,
         tier:sceneTier.value,sort:sceneOrder.value,params})});
    }else {
      if(!tagFilterOpen.value)query.set("view","cards");
      r=await fetch("/api/clip-flow?"+query,{signal:current.signal});
    }
    const x=await r.json();
    if(current.signal.aborted)return;
    if(!x.ok) throw new Error(x.error);
    data.value=x; project.value=x.project; emit("project",x.project); page.value=x.page; error.value="";
    if(tagFilterOpen.value)void loadDimensions(x.project);
    if(!sceneId.value&&x.items?.length) pageCursors[x.page+1]=x.items[x.items.length-1].id;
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
async function sensor(module: string, id=detail.value?.id) {
  if (!id || busy.value) return;
  busy.value = true;
  try {
    const result = await (await fetch("/api/clip-flow/sensor?" + new URLSearchParams({id,module}))).json();
    if (!result.ok) throw new Error(result.error);
    const region=project.value.split(/[_-]/)[0].toUpperCase();
    router.push({path:"/workbench",query:{module,source:result.path,clip_uid:id,...(/^[A-Z]{2}$/.test(region)?{country:region}:{})}});
  } catch (e:any) { error.value=e.message; close(); }
  finally { busy.value=false; }
}
function search(){window.clearTimeout(debounce); debounce=window.setTimeout(()=>load(),300);}
function toggleFilters(){
 tagFilterOpen.value=!tagFilterOpen.value;
 if(tagFilterOpen.value){
  void loadDimensions(project.value);
  if(!data.value||data.value.view==="cards")void load(page.value);
 }
}
function reset(){
 if(data.value&&data.value.project!==project.value){
  distributionRequest?.abort();distributionProject="";dimensionOptions.value={};
  data.value={projects:data.value.projects,items:[],jobs:{},page:1,total:0};page.value=1;
 }
 job.value="";quality.value="";selected.value={};tagFilters.value=[];status.value="";q.value="";closeFilter();load();}
function hasTag(d:string,v:string){return tagFilters.value.some(f=>f.dim===d&&f.val===v);}
function toggleTag(d:string,v:string){
  const i=tagFilters.value.findIndex(f=>f.dim===d&&f.val===v);
  if(!quality.value)dim.value=d;
  if(i>=0)tagFilters.value.splice(i,1);else tagFilters.value.push({dim:d,val:v});
  selected.value={};load();
}
function removeTag(i:number){tagFilters.value.splice(i,1);selected.value={};load();}
function clearTagFilters(){tagFilters.value=[];selected.value={};closeFilter();load();}
function pick(x:any){
  if(selected.value[x.id])delete selected.value[x.id];
  else if(sensorSelection.value)selected.value={[x.id]:x};
  else if(ids.value.length<100)selected.value[x.id]=x;
  else error.value="每批最多 100 段";
}
async function inspect(x:any,initial=x.scene_hit?.display_frame??0){
  if(detail.value?.id!==x.id){verifyValues.value="";verifyFrames.value="";verifyNote.value="";}
  stopPlay();
  resetPreview();
  record?.abort();
  const current=record=new AbortController();
  note.value="";frame.value=initial;
  detail.value={...x};
  clipBoxes.value={};
  await nextTick();
  void showFrame(initial);
  if(truckBatch){
    segStart.value=(x.start_frame??0)+1;
    segEnd.value=(x.end_frame??(x.n-1))+1;
    return;
  }
  try{
    const [d, b] = await Promise.all([
      fetch("/api/clip-flow?id="+x.id,{signal:current.signal}).then(r=>r.json()),
      fetch("/api/clip-flow/boxes?id="+x.id,{signal:current.signal}).then(r=>r.json()).catch(()=>({ok:false,frames:{}})),
    ]);
    if(!d.ok)throw new Error(d.error);
    if(!current.signal.aborted){
      detail.value={...x,...d};
      if(b?.ok && b.frames){clipBoxes.value=b.frames;}
      if(x.scene_hit){
        const scene=data.value?.scene_scope;
        if(x.scene_hit.raw_ref){
          detail.value.evidence={revision:x.scene_hit.evidence_revision,
            event_types:{[scene.meta.label]:scene.task.query},event_feedback:x.scene_hit.feedback||{},
            confirmed:{},pending:{},frames:[],motion_candidates:[]};
          clipBoxes.value={};
        }
        const ev=detail.value.evidence;
        if(!ev?.revision||ev.revision!==x.scene_hit.evidence_revision){
          error.value="挖掘证据已变化，请重新核对。";return;
        }
        await nextTick();
        if(current.signal.aborted)return;
        const label=scene?.meta.label;
        if(label && ev.event_types){
          if(label.startsWith("nl:"))detail.value.evidence.event_types[label]=scene.task.query;
          eventLabel.value=label;
          await nextTick();
          if(!current.signal.aborted&&!eventVote.value){
            const window=x.scene_hit.focus?.review_window;
            const useWindow=window&&window[1]-window[0]>=2;
            segStart.value=(useWindow?window[0]:x.scene_hit.start)+1;
            segEnd.value=(useWindow?window[1]:x.scene_hit.end)+1;
          }
        }
      }
    }
  }catch(e:any){if(!current.signal.aborted){error.value=e.message;detail.value=null;}}
}
async function switchClip(direction:-1|1){
  if(busy.value||loading.value||switchingClip.value||!detail.value)return;
  if(direction<0?!canPreviousClip.value:!canNextClip.value)return;
  const previousId=detail.value.id;
  const resume=playing.value;
  switchingClip.value=true;
  try{
    let target=data.value.items[clipIndex.value+direction];
    if(!target){
      const targetPage=page.value+direction;
      await load(targetPage);
      if(page.value!==targetPage||detail.value?.id!==previousId)return;
      const items=data.value?.items||[];
      target=direction>0?items[0]:items[items.length-1];
    }
    if(!target||detail.value?.id!==previousId)return;
    await inspect(target);
    if(resume&&detail.value?.id===target.id)togglePlay();
  }finally{switchingClip.value=false;}
}
function stopPlay(){
  playToken++;
  playing.value=false;
  buffering.value=false;
  if(playTimer){window.clearTimeout(playTimer);playTimer=0;}
}

function resetPreview(){
  previewSession++;
  previewController?.abort();
  previewController=new AbortController();
  previewCache.clear();
  pendingFrames.clear();
  prefetching=false;
  displayedFrame.value=-1;
  if(playerCanvas.value){
    const canvas=playerCanvas.value;
    canvas.width=720;
    canvas.height=405;
  }
  previewAspect.value=16/9;
  previewError.value="";
  bufferDone.value=0;
}

function drawFrame(index:number){
  const im=previewCache.get(index), canvas=playerCanvas.value;
  if(!im||!canvas)return false;
  if(canvas.width!==im.naturalWidth||canvas.height!==im.naturalHeight){
    canvas.width=im.naturalWidth;
    canvas.height=im.naturalHeight;
  }
  const ctx=canvas.getContext("2d",{alpha:false});
  if(!ctx)return false;
  ctx.drawImage(im,0,0);
  previewAspect.value=canvas.width/canvas.height;
  displayedFrame.value=index;
  previewError.value="";
  previewCache.delete(index);
  previewCache.set(index,im);
  return true;
}

async function decodeFrame(index:number,blob:Blob,session:number){
  const url=URL.createObjectURL(blob);
  try{
    const im=new Image();
    im.src=url;
    await im.decode();
    if(session!==previewSession)return;
    previewCache.set(index,im);
    while(previewCache.size>32){
      const oldest=previewCache.keys().next().value;
      if(oldest===undefined)break;
      if(oldest===displayedFrame.value){
        const current=previewCache.get(oldest)!;
        previewCache.delete(oldest);
        previewCache.set(oldest,current);
      }else previewCache.delete(oldest);
    }
    bufferDone.value=previewCache.size;
    if(index===frame.value)drawFrame(index);
  }finally{URL.revokeObjectURL(url);}
}

async function fetchSingle(index:number){
  if(!detail.value||pendingFrames.has(index)||previewCache.has(index))return;
  const session=previewSession, signal=previewController?.signal;
  pendingFrames.add(index);
  try{
    const res=await fetch(image(detail.value.id,index,true),{signal});
    if(!res.ok)throw new Error("源帧读取失败");
    await decodeFrame(index,await res.blob(),session);
  }catch{
    if(session===previewSession && (index===frame.value||playing.value)){
      stopPlay();
      previewError.value=`第 ${index+1} 帧读取失败，可切换帧重试`;
    }
  }finally{if(session===previewSession)pendingFrames.delete(index);}
}

async function prefetch(){
  if(!detail.value||prefetching)return;
  const n=Math.max(1,Number(detail.value.n)||1), session=previewSession;
  const indices:number[]=[];
  for(let offset=1;offset<Math.min(n,13)&&indices.length<6;offset++){
    const index=(frame.value+offset)%n;
    if(!previewCache.has(index)&&!pendingFrames.has(index))indices.push(index);
  }
  if(!indices.length)return;
  prefetching=true;
  for(const index of indices)pendingFrames.add(index);
  try{
    const params=new URLSearchParams({id:detail.value.id,frames:indices.join(",")});
    const res=await fetch("/api/clip-flow/frames?"+params,{signal:previewController?.signal});
    if(!res.ok)throw new Error("批量预览失败");
    const bytes=await res.arrayBuffer(), view=new DataView(bytes);
    const decodes:Promise<void>[]=[];
    let offset=0;
    for(const index of indices){
      if(offset+4>bytes.byteLength)throw new Error("预览包不完整");
      const size=view.getUint32(offset);offset+=4;
      if(offset+size>bytes.byteLength)throw new Error("预览包不完整");
      if(size)decodes.push(decodeFrame(index,new Blob([bytes.slice(offset,offset+size)],{type:"image/jpeg"}),session).catch(()=>{}));
      offset+=size;
    }
    await Promise.all(decodes);
  }catch{
    // A failed batch can be retried using the normal single-frame endpoint.
  }finally{
    if(session===previewSession){
      for(const index of indices)pendingFrames.delete(index);
      prefetching=false;
    }
  }
}

async function showFrame(index:number){
  if(!detail.value)return;
  if(!drawFrame(index)){
    previewError.value="";
    await fetchSingle(index);
  }
  if(detail.value)void prefetch();
}

watch(frame,index=>{void showFrame(index);});

function togglePlay(){
  if(!detail.value)return;
  if(playing.value||buffering.value){stopPlay();return;}
  const n=Math.max(1,Number(detail.value.n)||1);
  if(n<=1)return;
  if(frame.value>=n-1)frame.value=0;
  const token=++playToken;
  playing.value=true;
  buffering.value=!drawFrame(frame.value);
  void showFrame(frame.value);
  const tick=()=>{
    if(token!==playToken||!detail.value)return;
    const following=displayedFrame.value!==frame.value?frame.value:(frame.value+1)%n;
    if(drawFrame(following)){
      frame.value=following;
      buffering.value=false;
      void prefetch();
    }else{
      buffering.value=true;
      void fetchSingle(following);
    }
    playTimer=window.setTimeout(tick,buffering.value?60:Math.round(1000/playSpeed.value));
  };
  playTimer=window.setTimeout(tick,Math.round(1000/playSpeed.value));
}
const eventLabel=ref(""),segStart=ref(1),segEnd=ref(3);
function firstPending(){
  const rows=data.value?.items||[];
  const next=rows.find((r:any)=>!reviewed(r)&&r.decision!=="skip")||rows.find((r:any)=>!reviewed(r));
  if(next)void inspect(next);
}
async function saveTruck(decision:string){
  const item=detail.value;
  if(!item||busy.value||loading.value||!truckBatch)return;
  if(!reviewer.value.trim()){error.value="请填写复核人姓名或工号";return}
  stopPlay(); busy.value=true; error.value="";
  try{
    localStorage.setItem("clipCalibrationReviewer",reviewer.value.trim());
    const answer=await (await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({action:"calibration_vote",review_batch:batchKey,uid:item.id,source_hash:item.source_hash,
        decision,reviewer:reviewer.value.trim(),revision:item.revision,start:segStart.value-1,end:segEnd.value-1})})).json();
    if(!answer.ok||answer.batch!==batchKey)throw Error(answer.error||"保存失败");
    data.value=answer;
    if(detail.value?.id!==item.id)return;
    const pos=answer.items.findIndex((r:any)=>r.id===item.id);
    if(decision==="withdraw"){detail.value=answer.items[pos];return}
    const rest=[...answer.items.slice(pos+1),...answer.items.slice(0,pos)];
    const next=rest.find((r:any)=>!reviewed(r)&&r.decision!=="skip");
    if(next)await inspect(next);else close();
  }catch(e:any){error.value=e.message}finally{busy.value=false}
}
const eventVote=computed(()=>detail.value?.evidence?.event_feedback?.[eventLabel.value]);
function loadEventRange(){
 segStart.value=(eventVote.value?.start??0)+1;
 segEnd.value=(eventVote.value?.end??Math.min(2,(detail.value?.n||3)-1))+1;
}
watch(()=>detail.value?.evidence?.revision,()=>{
 eventLabel.value=Object.keys(detail.value?.evidence?.event_types||{})[0]||"";
 loadEventRange();
});
watch(eventLabel,loadEventRange);
async function labelEvent(decision:string){
 const item=detail.value;if(!item?.evidence||busy.value)return;
 busy.value=true;error.value="";
 try{
  const response=await (await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},
   body:JSON.stringify({...(item.scene_hit?.raw_ref?{action:"mine_scene",job_action:"raw_vote",job:sceneId.value}:{action:"learn_event",scene_job:sceneId.value}),
    ids:[item.id],label:eventLabel.value,decision,
    scene_query:eventLabel.value.startsWith("nl:")?String(data.value?.scene_scope?.task.query||route.query.sceneQuery||""):undefined,
    start:segStart.value-1,end:segEnd.value-1,evidence_revision:item.evidence.revision,
    revision:eventVote.value?.revision||0})})).json();
  if(!response.ok)throw Error(response.error);
  if(detail.value?.id===item.id){
   item.evidence.event_feedback[eventLabel.value]={revision:response.revision,...(decision==="withdraw"?{}:
    {start:segStart.value-1,end:segEnd.value-1,answer:decision==="yes"?1:0})};
  }
 }catch(e:any){error.value=e.message}finally{busy.value=false}
}
async function verifyDimension(){
  if(!detail.value)return; busy.value=true;
  try{const x=await (await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({action:"verify_dimension",ids:[detail.value.id],dim:verifyDim.value,values:verifyValues.value.split("、").map(v=>v.trim()).filter(Boolean),frames:verifyFrames.value.split(/[,，]/).map(v=>Number(v.trim())-1),note:verifyNote.value})})).json();if(!x.ok)throw new Error(x.error);await inspect(detail.value);await load(page.value);verifyNote.value="";}catch(e:any){error.value=e.message;}finally{busy.value=false;}
}
function close(){stopPlay();resetPreview();record?.abort();detail.value=null;}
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
  }else if(e.key==="PageUp"||e.key==="PageDown"){
    e.preventDefault();void switchClip(e.key==="PageUp"?-1:1);
  }else if(e.key==="ArrowLeft"){
    e.preventDefault(); stopPlay(); frame.value=Math.max(0,frame.value-1);
  }else if(e.key==="ArrowRight"){
    e.preventDefault(); stopPlay(); frame.value=Math.min(n-1,frame.value+1);
  }
}
function onVisibilityChange(){
  if(document.hidden){window.clearTimeout(timer);stopPlay();}
  else void load(page.value);
}
onMounted(async()=>{
  window.addEventListener("keydown",keydown);
  document.addEventListener("visibilitychange",onVisibilityChange);
  await load();
  if(truckBatch){
    const target=data.value?.items.find((r:any)=>r.id===route.query.id);
    if(target)await inspect(target);else if(route.query.resume==="1")firstPending();
    return;
  }
  if(route.query.id){
    const uid=String(route.query.id);
    const index=Math.max(0,Number(route.query.frame)||0);
    await inspect({id:uid,n:index+1,name:"来源片段",tags:{}},index);
    await nextTick();
    const item=detail.value;
    const label=String(route.query.event||"");
    if(item?.id===uid && label){
      const text=String(route.query.sceneQuery||"");
      if(/^nl:[a-f0-9]{32}$/.test(label) && text && text.length<=160 &&
         item.evidence?.revision===route.query.evidence && item.evidence.event_types){
        item.evidence.event_types[label]=text;
      }
      const a=Number(route.query.fromFrame), b=Number(route.query.toFrame);
      if(!item.evidence?.revision || item.evidence.revision!==route.query.evidence){
        error.value="挖掘时的检测证据已变化，未预填事件区间。请重新核对。";
      }else if(Object.prototype.hasOwnProperty.call(item.evidence.event_types||{},label)
               && Number.isInteger(a) && Number.isInteger(b) && a>=0 && b<item.n && b-a>=2 && b-a<512){
        eventLabel.value=label;
        await nextTick();
        if(detail.value===item && !eventVote.value){
          segStart.value=a+1;
          segEnd.value=b+1;
        }
      }
    }
  }
});
onUnmounted(()=>{distributionRequest?.abort();stopPlay();resetPreview();document.removeEventListener("visibilitychange",onVisibilityChange);window.removeEventListener("keydown",keydown);controller?.abort();record?.abort();window.clearTimeout(timer);window.clearTimeout(debounce);});
</script>
<template>
<div class="flow" @click="closeFilter">
  <div v-if="truckBatch" class="panel">
    <div class="bar"><strong>前方货车 · {{batchSize}} 段{{batchKey==="truck100"?"独立测试":"校准复核"}}</strong>
      <span>已标 {{data?.done||0}} / {{batchSize}} · 暂跳过 {{data?.skipped||0}}</span>
      <progress :value="data?.done||0"  :max="batchSize"/>
      <button class="btn" :disabled="!data||data.done===batchSize||loading" @click="firstPending">继续未标片段</button>
      <button class="btn secondary" @click="load()">刷新</button>
      <a href="/v2/cleaning?tab=clips">全部 Clip</a>
    </div>
    <p>请看完整段。同向行驶路径前方出现货车即为有，不要求持续跟车。只在邻道或路边的货车不算。存疑请暂跳过。</p>
    <label>复核人 <input v-model="reviewer" maxlength="64" placeholder="姓名或工号，只需填写一次"/></label>
    <span v-if="data?.done===batchSize"> · 已全部保存，可进入{{batchKey==="truck100"?"独立验收":"校准"}}</span>
  </div>
  <div v-else class="panel clip-search-panel">
    <div class="bar clip-search-top">
      <select v-model="project" aria-label="项目" @change="sceneId?changeScene(''):reset()"><option v-for="p in data?.projects" :key="p.project" :value="p.project">{{p.project}}</option></select>
      <input v-model="q" class="clip-search-input" @focus="closeFilter" placeholder="搜索 Clip ID、包名或视频路径" @input="search" />
      <button class="btn secondary" :class="{chosen:registerOpen}" title="有标注的 XML / 标定源数据" @click="toggleEntry('gt')">新增真值数据</button>
      <button class="btn secondary" :class="{chosen:intakeOpen}" title="图片 / 视频 / Lidar 无标注源数据" @click="toggleEntry('full')">新增全量数据</button>
    </div>
    <SceneSearch v-if="!productionModule && (project||!loading)" :project="project" :key="project+String(route.query.sceneTask||'')" @change="changeScene"/>
    <div v-if="intakeOpen" style="display:grid;gap:8px">
      <div class="bar"><strong>新增全量数据</strong><span class="muted">图片/视频或 Lidar 片段，自动识别</span><label class="muted" style="display:inline-flex;align-items:center;gap:4px"><input type="checkbox" v-model="intakeEvent" /> 事件窗口</label><input v-model="intakePath" style="flex:1" placeholder="图片/视频目录，或含相机帧与 Lidar/雷达目录的片段目录" />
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
      <strong>新增真值数据</strong>
      <input v-model="nativePath" placeholder="原始片段完整目录" style="flex:1" />
      <input v-model="nativeProject" placeholder="项目名称" />
      <select v-model="nativeModule"><option value="gnd">GND</option><option value="obj">OBJ</option></select>
      <label class="muted" style="display:inline-flex;align-items:center;gap:4px" title="每 N 帧取 1 帧；1 = 全帧">抽帧 <input v-model.number="nativeStep" type="number" min="1" max="100" style="width:64px" /> 帧取 1（1=全帧）</label>
      <button class="btn" :disabled="busy||!nativePath.trim()" @click="registerSensor">校验并登记</button>
    </div>
    <section class="clip-filter-section" aria-label="标签筛选">
      <div class="clip-filter-heading"><button class="btn secondary" :aria-expanded="tagFilterOpen" @click.stop="toggleFilters">{{tagFilterOpen?'收起':'展开'}} <span aria-hidden="true">{{tagFilterOpen?'▴':'▾'}}</span></button><strong>标签筛选</strong><small class="muted">跨维度同时满足 · 同维度任选其一</small></div>
      <template v-if="tagFilterOpen">
      <div class="clip-filter-grid">
        <div v-for="(label,key) in dims" :key="key" class="filter-control" @click.stop @keydown.esc="closeFilter">
          <span class="filter-label">{{label}}</span>
          <button class="filter-select" :class="{active:selectedTags(key).length,open:openFilter===key}" :aria-expanded="openFilter===key" @click="showFilter(key)">
            <span>{{selectedTags(key).join('、')||'全部'}}</span><small v-if="selectedTags(key).length>1">{{selectedTags(key).length}}</small><span class="filter-chevron">▾</span>
          </button>
          <div v-if="openFilter===key" class="filter-menu">
            <div class="filter-menu-head"><input v-model="filterSearch" :placeholder="'搜索'+label+'标签'" /><button class="filter-clear" @click="clearDimension(key)">清除</button></div>
            <button v-for="f in filterValues(key)" :key="f.val" class="filter-option" :class="{active:hasTag(key,f.val)}" @click="toggleTag(key,f.val)"><span class="filter-tick">{{hasTag(key,f.val)?'✓':''}}</span><span>{{f.val}}</span><small>{{f.n.toLocaleString()}}</small></button>
            <small v-if="!filterValues(key).length" class="filter-empty muted">暂无匹配标签</small>
          </div>
        </div>
      </div>
      <div v-if="tagFilters.length" class="clip-selected"><span class="muted">已选 {{tagFilters.length}} 项</span><button v-for="(f,i) in tagFilters" :key="f.dim+'|'+f.val" class="filter-chip" @click.stop="removeTag(i)">{{dims[f.dim]}} · {{f.val}} <span aria-label="移除">×</span></button><button class="filter-clear" @click.stop="clearTagFilters">清除全部</button></div>
      <div class="clip-advanced">
        <label>标签来源<select v-model="scope" @change="selected={};loadDimensions(project,true);load()"><option value="accepted">正式标签（含弱证据）</option><option value="verified">仅已验证</option><option value="review">含模型候选</option></select></label>
        <label>审核状态<select v-model="status" @change="load()"><option value="">全部</option><option v-for="(count,key) in data?.statuses" :key="key" :value="key">{{labels[key]||key}} · {{count}}</option></select></label>
        <label>判定任务<select v-model="job" @change="load()"><option value="">全部</option><option v-for="state in ['queued','running','failed','done']" :key="state" :value="state">{{labels[state]||'已判定'}} {{data?.jobs?.[state]||0}}</option></select></label>
        <label>质量维度<select v-model="dim" @change="load()"><option v-for="(label,key) in dims" :key="key" :value="key">{{label}}</option></select></label>
        <label>标签质量<select v-model="quality" @change="load()"><option value="">全部</option><option v-for="(name,key) in qualityNames" :key="key" :value="key">{{name}} {{data?.quality?.[key]||0}}</option></select></label>
        <small v-if="data" class="muted">扫描完成 {{data.evidence_status?.detection?.done||0}} · 排队 {{data.evidence_status?.detection?.queued||0}} · 失败 {{data.evidence_status?.detection?.failed||0}}</small>
      </div>
      </template>
    </section>
  </div>
  <div v-if="error||data?.sync_error" role="alert">{{error || '索引更新失败，仍使用上次快照'}} <button class="btn secondary" @click="load(page)">刷新</button></div>
  <div v-if="sceneId" class="bar" style="margin:10px 0">
    <template v-if="data?.scene_scope">
     <MiningSort :model-value="sceneOrder" clip :disabled="loading" @update:model-value="sortScenes"/>
     <label>复核范围
      <select aria-label="复核范围" :value="data.scene_scope.tier" @change="tier(($event.target as HTMLSelectElement).value)">
       <option v-for="entry in tiers" :key="entry.id" :value="entry.id">{{entry.label}} {{data.scene_scope.counts[entry.id]}}</option>
      </select>
     </label>
     <details class="muted"><summary style="cursor:pointer">分级说明</summary>
       分级只用于复核排序，无标签也可命中。画面位置估计不能确认同车道。
     </details>
     <small v-if="data.scene_scope.counts.stale">已跳过 {{data.scene_scope.counts.stale}} 段过期证据</small>
    </template>
    <button class="btn secondary" @click="changeScene('')">返回项目全部 Clip</button>
  </div>
  <div v-if="!truckBatch" class="bar">
    <a v-if="!sceneId" href="/v2/cleaning?tab=clips&review_batch=truck100">前方货车 · 独立测试 100 条</a>
    <a v-if="!sceneId" href="/v2/cleaning?tab=clips&review_batch=truck50">前方货车 · 校准 50 条</a>
    <strong>{{loading?'加载中…':(data?.total||0).toLocaleString()+' 段'}}</strong>
    <span v-if="productionModule" class="muted">{{productionModule}} 生产选段 · {{sensorSelection?'选择一段已判定且具备所需标定的数据':'勾选已判定片段后建立挖掘池'}}</span>
    <button v-if="!sceneId&&!sensorSelection" class="btn secondary" @click="data.items.forEach((x:any)=>{if(!selected[x.id])pick(x)})" :disabled="!data||loading">选本页</button>
    <button v-if="ids.length" class="btn secondary" @click="selected={}">清空已选 {{ids.length}}</button>
    <button v-if="ids.length" class="btn secondary" :disabled="busy||!ids.length" @click="act('judge',ids)">逐帧核验</button>
    <button v-if="ids.length&&sensorSelection" class="btn" :disabled="!sensorReady||busy" @click="sensor(productionModule.toLowerCase(),ids[0])">送入 {{productionModule}} 仿真</button>
    <button v-else-if="ids.length" class="btn" :disabled="!ready" title="证据判定完成且未驳回的片段可建池，入池后按仿真模块质检" @click="emit('pool',project,ids)">按选段建池</button>
    <span v-if="ids.length&&!ready" class="muted">需完成证据判定，已驳回片段不可送入生产</span>
    <span v-else-if="ids.length&&sensorSelection&&!sensorReady" class="muted">{{productionModule==='OBJ'?'OBJ 需完整标定标注与点云片段':'GND 需多传感器原始片段'}}</span>
    <button class="btn secondary prev" :disabled="page<=1||loading" @click="load(page-1)">上一页</button>
    <span>{{page}} / {{Math.max(1,Math.ceil((data?.total||0)/pageSize))}}</span>
    <button class="btn secondary" :disabled="!data||page*pageSize>=data.total||loading" @click="load(page+1)">下一页</button>
  </div>
  <div v-if="data && !data.total && !loading" class="panel">当前条件没有匹配片段 <button class="btn secondary" @click="sceneTier='all';reset()">清除筛选</button></div>
  <div class="cards">
    <article v-for="x in data?.items" :key="x.id" class="panel" :class="{chosen:selected[x.id]}" style="cursor:pointer" @click="inspect(x)">
      <div v-if="truckBatch" class="bar"><strong :style="{color:reviewed(x)?'#31bf91':'inherit'}">{{decisionNames[x.decision]||'待复核'}}</strong> · {{x.n}} 帧</div>
      <div v-else class="bar"><input v-if="!sceneId" type="checkbox" :aria-label="x.name" :checked="!!selected[x.id]" @click.stop @change="pick(x)" />
        <span>{{labels[x.state]||labels[x.status]||x.status}}<template v-if="quality"> · {{dims[dim]}} {{qualityNames[x.quality]||"未知"}}</template></span><small class="muted">{{x.n}} 帧</small>
        <span v-if="x.data_kind" :title="sourceBadge(x.data_kind).title" :style="'font-size:11px;line-height:16px;padding:1px 7px;border-radius:4px;'+sourceBadge(x.data_kind).style">{{sourceBadge(x.data_kind).label}}</span>
      </div>
      <img loading="lazy" decoding="async" :src="image(x.id,x.scene_hit?.display_frame??-1)" alt="预览不可用" />
      <strong v-if="x.scene_hit" style="font-size:12px">{{sceneCaption(x)}}</strong>
      <div :title="x.video">{{x.name}}</div>
      <small v-if="!truckBatch" class="muted">{{cardTags(x)||'无标签'}}</small>
      <small v-if="x.weak_tags?.[dim]?.length" style="color:var(--warning,#e9ac55)">弱证据 · {{x.weak_tags[dim].join('、')}}</small>
      <small v-if="x.pending_tags?.[dim]?.length" style="color:var(--warning,#e9ac55)">待确认 · {{x.pending_tags[dim].join('、')}}</small>
      <router-link v-if="x.sim?.length" class="btn secondary" :to="{path:'/results/'+x.sim[0].job}" @click.stop>仿真结果 · {{labels[x.sim[0].status]||x.sim[0].status}}</router-link>
    </article>
  </div>
  <div v-if="detail" class="shade" @click.self="close">
    <section class="panel review" role="dialog" aria-label="片段复核">
      <div class="bar"><strong>{{detail.name}}</strong><span v-if="detail.data_kind" :title="sourceBadge(detail.data_kind).title" :style="'font-size:11px;line-height:16px;padding:1px 7px;border-radius:4px;'+sourceBadge(detail.data_kind).style">{{sourceBadge(detail.data_kind).label}}</span><button v-if="detail.native_sensor&&detail.simulation_eligible" class="btn secondary" :disabled="busy" @click="sensor('obj')">OBJ 仿真</button>
        <button v-if="detail.native_sensor&&detail.simulation_eligible" class="btn secondary" :disabled="busy" @click="sensor('gnd')">GND 仿真</button>
        <div class="clip-review-nav prev">
          <button class="btn secondary" :disabled="!canPreviousClip||switchingClip||loading||busy" @click="switchClip(-1)" title="上一段 Clip (Page Up)">‹ 上一段</button>
          <span v-if="clipPosition" class="muted clip-review-position">{{clipPosition.toLocaleString()}} / {{data.total.toLocaleString()}} 段</span>
          <button class="btn secondary" :disabled="!canNextClip||switchingClip||loading||busy" @click="switchClip(1)" title="下一段 Clip (Page Down)">下一段 ›</button>
          <button class="btn secondary" @click="close">关闭</button>
        </div></div>
      <small>{{detail.source_mapping?.resolved_video||detail.video}} · {{detail.start||detail.end?`${detail.start} – ${detail.end} 秒`:'时间未记录'}}</small>
      <div v-if="detail.scene_hit" class="bar">
        <button class="btn secondary" @click="stopPlay();frame=detail.scene_hit.display_frame">回到推荐帧</button>
        <span>{{sceneCaption(detail)}}</span>
        <button v-if="detail.scene_hit.keyframe!==detail.scene_hit.display_frame" class="btn secondary"
          @click="stopPlay();frame=detail.scene_hit.keyframe">原投票关键帧 {{detail.scene_hit.keyframe+1}}</button>
      </div>
      <div class="player-stage" :style="{width: `min(100%, calc((100vh - 270px) * ${previewAspect}))`}">
        <canvas ref="playerCanvas" class="player-canvas" width="720" height="405" aria-label="当前 Clip 源帧" />
        <svg v-if="showBoxes && detail.scene_hit?.focus?.box && displayedFrame===detail.scene_hit.display_frame"
          class="box-overlay" viewBox="0 0 1 1" preserveAspectRatio="none" aria-label="推荐帧目标框">
          <rect v-for="(b,i) in detail.scene_hit.focus.boxes||[detail.scene_hit.focus.box]" :key="i"
            :x="b[0]" :y="b[1]" :width="b[2]-b[0]" :height="b[3]-b[1]" fill="none"
            stroke="#ffd15b" stroke-width="2" vector-effect="non-scaling-stroke"/>
        </svg>
        <div v-if="displayedFrame < 0 || previewError" class="preview-status">{{previewError || "正在读取源帧…"}}</div>
        <svg
          v-if="showBoxes && currentFrameMeta.width && currentFrameMeta.height && currentFrameBoxes.length"
          class="box-overlay"
          :viewBox="`0 0 ${currentFrameMeta.width} ${currentFrameMeta.height}`"
          preserveAspectRatio="none"
        >
          <g v-for="(b,bi) in currentFrameBoxes" :key="bi">
            <polygon v-if="b.polygon?.length"
              :points="b.polygon.map((p:number[])=>p.join(',')).join(' ')"
              :fill="boxColor(b.label)" fill-opacity="0.08"
              :stroke="boxColor(b.label)" :stroke-width="Math.max(2, Math.round(currentFrameMeta.width / 520))" />
            <rect v-else
              :x="b.box[0]"
              :y="b.box[1]"
              :width="Math.max(2, b.box[2] - b.box[0])"
              :height="Math.max(2, b.box[3] - b.box[1])"
              fill="none"
              :stroke-dasharray="b.source === 'xml_annotation' || b.source === 'vision_candidate' ? '8 5' : undefined"
              :stroke="boxColor(b.label)"
              :stroke-width="Math.max(2, Math.round(currentFrameMeta.width / 520))"
            />
            <rect
              :x="b.box[0]"
              :y="Math.max(0, b.box[1] - Math.round(currentFrameMeta.width / 58))"
              :width="Math.max(60, (String(b.label).length + (b.source === 'vision_candidate' ? 9 : 5)) * Math.round(currentFrameMeta.width / 115))"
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
            >{{ b.label }}{{ b.source === 'vision_candidate' ? '·候选' : b.source==='vision_panel_fusion'?'·融合':'' }} {{ b.source === 'semantic_mask' ? '·分割' : b.confidence == null ? '·图像证据' : Math.round(b.confidence * 100) + '%' }}</text>
          </g>
        </svg>
      </div>
      <div class="bar">
        <button class="btn" :disabled="(detail.n||1)<=1" @click="togglePlay">{{ buffering ? `缓冲中 ${bufferDone} 帧` : playing ? "暂停" : "播放" }}</button>
        <select v-model.number="playSpeed" aria-label="播放帧率">
          <option :value="2">2 fps</option><option :value="6">6 fps</option><option :value="10">10 fps</option>
        </select>
        <label v-if="!truckBatch" style="display:inline-flex;align-items:center;gap:5px;font-size:12px;cursor:pointer">
          <input type="checkbox" v-model="showBoxes" /> 检测框 ({{currentFrameBoxes.length}})
        </label>
        <label v-if="detail.has_annotations" style="display:inline-flex;align-items:center;gap:5px;font-size:12px;cursor:pointer">
          <input type="checkbox" v-model="showProjections" /> 雷达标注投影框
        </label>
        <input type="range" min="0" :max="Math.max(0,detail.n-1)" v-model.lazy.number="frame" style="flex:1" @input="stopPlay" /> {{displayedFrame < 0 ? "…" : displayedFrame+1}} / {{detail.n}}
      </div>
      <div class="bar" style="font-size:11px;margin-top:-2px"><span class="muted">快捷键：空格 播放/暂停 · ← / → 上一帧 / 下一帧 · Page Up / Down 上一段 / 下一段</span></div>
      <div v-if="showBoxes" class="bar" style="font-size:12px;margin-top:4px">
        <span class="muted">当前帧检出：</span>
        <span v-for="[lbl,cnt] in currentFrameSummary" :key="lbl" :style="{background:'rgba(255,255,255,0.06)',borderLeft:`3px solid ${boxColor(lbl)}`,padding:'2px 7px',borderRadius:'4px'}">{{lbl}} ×{{cnt}}</span>
        <span v-if="!currentFrameSummary.length" class="muted">{{ currentFrameMeta.boxes?.length && !frameGeometryMatches ? "当前帧坐标尺寸不一致，已隐藏检测框" : "当前帧无图像检测框" }}</span>
      </div>
      <p v-if="detail.error||error" role="alert">{{error||detail.error}}</p>
      <div class="panel" v-if="truckBatch">
        <div class="bar"><strong>同向行驶路径前方是否出现货车？</strong>
          <span>{{decisionNames[detail.decision]||'待复核'}} · 已标 {{data.done}} / {{batchSize}}</span>
          <input v-model="reviewer" maxlength="64" aria-label="复核人" placeholder="姓名或工号"/>
        </div>
        <div class="bar">出现区间
          <button class="btn secondary" :disabled="displayedFrame<0" @click="segStart=displayedFrame+1">设起点</button>
          <input type="number" v-model.number="segStart" min="1" :max="detail.n" aria-label="起始帧" style="width:70px"/>
          <button class="btn secondary" :disabled="displayedFrame<0" @click="segEnd=displayedFrame+1">设终点</button>
          <input type="number" v-model.number="segEnd" min="1" :max="detail.n" aria-label="结束帧" style="width:70px"/>
          <button class="btn" :disabled="busy||displayedFrame<0||segStart>segEnd" @click="saveTruck('yes')">有前方货车</button>
          <button class="btn secondary" :disabled="busy||displayedFrame<0" @click="saveTruck('no')">无前方货车</button>
          <button class="btn secondary" :disabled="busy" @click="saveTruck('skip')">暂跳过</button>
          <button v-if="detail.decision && detail.decision!=='withdraw'" class="btn secondary" :disabled="busy" @click="saveTruck('withdraw')">撤销</button>
        </div>
        <small>有货车时请核对出现区间。保存后自动进入下一条，暂跳过不计入完成数。</small>
      </div>
      <template v-else>
      <div v-if="!detail.scene_hit?.raw_ref" class="bar"><input v-model="note" placeholder="复核意见（可选）" maxlength="500" />
        <button v-for="a in ['APPROVED','REJECTED','REVIEW','judge']" :key="a" :disabled="busy" class="btn secondary" @click="act(a,[detail.id])">{{labels[a]||'逐帧核验'}}</button></div>
      <div v-if="detail.evidence" class="panel">
        <details v-if="detail.evidence.event_types" :open="!!detail.scene_hit||Boolean(route.query.event && route.query.id===detail.id)">
          <summary>{{detail.scene_hit?.raw_ref?'原帧复核 · 单独保存，不写入正式标签':'时序训练标注 · 独立于正式标签'}}</summary>
          <div class="bar">
            <select v-model="eventLabel" :disabled="busy" aria-label="时序场景"><option v-for="(title,code) in detail.evidence.event_types" :key="code" :value="code">{{title}}</option></select>
            <button class="btn secondary" :disabled="busy||displayedFrame<0" @click="segStart=displayedFrame+1">设为起点</button>
            <input type="number" :disabled="busy" v-model.number="segStart" min="1" :max="detail.n" aria-label="起始帧" style="width:80px"/>
            <button class="btn secondary" :disabled="busy||displayedFrame<0" @click="segEnd=displayedFrame+1">设为终点</button>
            <input type="number" :disabled="busy" v-model.number="segEnd" min="1" :max="detail.n" aria-label="结束帧" style="width:80px"/>
            <button v-for="v in ['yes','no']" :key="v" class="btn" :class="{secondary:eventVote?.answer!==(v==='yes'?1:0)}"
             :disabled="busy||segEnd-segStart<2||segEnd-segStart>=512" @click="labelEvent(v)">{{v==='yes'?'区间有该事件':'区间无该事件'}}</button>
            <button v-if="eventVote?.answer!=null" class="btn secondary" :disabled="busy" @click="labelEvent('withdraw')">撤销</button>
          </div>
          <small>每个片段每类保留一个区间，包含起止帧，长度为 3 至 512 帧。重新提交会替换上次标注。</small>
        </details>
        <div v-if="detail.evidence.scenario_candidates?.length || detail.evidence.speed_bump_candidates?.length" class="bar">
          <strong>待复核场景</strong>
          <button v-for="(item,i) in detail.evidence.scenario_candidates" :key="'scene'+i"
            class="btn secondary" :title="'需核实：'+item.needs" @click="stopPlay();frame=item.frames[0]">
            {{item.title}} · 第 {{item.frames[0]+1}} 帧
          </button>
          <button v-for="(hit,i) in detail.evidence.speed_bump_candidates" :key="'bump'+i"
            class="btn secondary" @click="stopPlay();frame=hit.frame">减速带 · 第 {{hit.frame+1}} 帧</button>
        </div>
        <template v-if="!detail.scene_hit?.raw_ref">
        <strong>十维证据核验</strong>
        <div v-for="(label,k) in dims" :key="k" class="bar" style="padding:6px 0">
          <strong>{{label}} · {{qualityNames[detail.evidence.quality?.[k]?.state]||"未知"}}</strong><span :title="dimensionValue(k)==='无' ? '未发现可用标签' : undefined">{{dimensionValue(k)}}</span>
          <span v-if="dimensionCandidates(k)" class="muted">待确认 · {{dimensionCandidates(k)}}</span>
          <span v-for="(why,name) in detail.evidence.context?.ten_checks?.[k]?.review" :key="name" class="muted">建议复核 {{name}} · {{why}}</span>
          <span v-for="(proof,name) in detail.evidence.context?.weak_evidence?.[k]" :key="name" v-show="(detail.evidence.weak_tags?.[k]||[]).includes(name)" style="color:var(--warning,#e9ac55)">弱证据 · {{name}}（{{proof.length}} 项）</span>
          <span v-if="k==='static_obstacles' && !detail.evidence.context?.static_obstacle_observations" class="muted">暂无静态障碍物专项检测记录</span>
          
          
          <button class="btn secondary"  :disabled="displayedFrame<0" @click="verifyDim=k;verifyValues=(detail.evidence.confirmed[k]||[]).join('、');verifyFrames=String(displayedFrame+1)">复核</button>
        </div>
        <div class="bar"><strong>{{dims[verifyDim]}}</strong><input v-model="verifyValues" placeholder="标签（用顿号分隔）"/><input v-model="verifyFrames" placeholder="证据帧号（逗号分隔）"/><button class="btn secondary"  :disabled="displayedFrame<0" @click="verifyFrames=[...new Set([...verifyFrames.split(/[,，]/).filter(Boolean),String(displayedFrame+1)])].join(',')">引用当前帧</button><input v-model="verifyNote" placeholder="复核理由" /><button class="btn" :disabled="busy||!verifyNote.trim()||!verifyFrames" @click="verifyDimension">保存复核</button></div>
        <details><summary>逐帧检测、轨迹及复核证据</summary><pre>{{JSON.stringify({policy:detail.evidence.policy,object_policy:detail.evidence.object_policy,models:detail.evidence.models,source_hash:detail.evidence.source_hash,source_lineage:detail.evidence.source_lineage,source_mapping:detail.source_mapping,proof:detail.evidence.proof,manual:detail.evidence.manual,context:detail.evidence.context},null,2)}}</pre></details>
        </template>
      </div>
      <div v-else class="facets"><span>待逐帧核验</span></div>
      <p v-for="h in detail.history" :key="h.at">{{new Date(h.at*1000).toLocaleString()}} · {{labels[h.action]}} · {{h.note}}</p>
      </template>

    </section>
  </div>
</div>
</template>
<style>
.flow .clip-review-nav{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.flow .clip-review-position{font-size:12px;font-variant-numeric:tabular-nums;white-space:nowrap}
.flow .clip-search-panel{overflow:visible;padding:16px;position:relative;z-index:4}.flow .clip-search-top{gap:10px}.flow .clip-search-input{flex:1;min-width:180px;max-width:480px!important}.flow .clip-filter-section{margin-top:14px;padding-top:14px;border-top:1px solid var(--border,#2a3545)}.flow .clip-filter-heading{display:flex;align-items:center;gap:10px;margin-bottom:12px;flex-wrap:wrap}.flow .filter-advanced{margin-left:auto}.flow .clip-filter-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}.flow .filter-control{position:relative;min-width:0}.flow .filter-label{display:block;font-size:12px;color:var(--muted,#94a3b8);margin-bottom:5px}.flow .filter-select{display:flex;align-items:center;gap:7px;justify-content:space-between;width:100%;height:35px;border:1px solid #354356;border-radius:6px;background:#101720;color:inherit;text-align:left;padding:0 10px;cursor:pointer}.flow .filter-select>span:first-child{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:1}.flow .filter-select.active{background:#173557;border-color:#477ab4;color:#d8ecff}.flow .filter-select.open{border-color:#5997e5}.flow .filter-chevron{color:#91a2b8}.flow .filter-menu{position:absolute;z-index:12;top:100%;left:0;width:max(100%,220px);max-width:calc(100vw - 40px);max-height:300px;overflow:auto;margin-top:4px;background:#182230;border:1px solid #40526a;border-radius:8px;box-shadow:0 12px 28px #0008;padding:6px}.flow .filter-control:nth-child(5n) .filter-menu{left:auto;right:0}.flow .filter-menu-head{display:flex;gap:5px;align-items:center;padding:4px 4px 7px;position:sticky;top:0;background:#182230;z-index:1}.flow .filter-menu-head input{min-width:0;flex:1;width:100%}.flow .filter-clear{color:#93c5fd;border:0;background:none;white-space:nowrap;cursor:pointer;padding:5px 7px}.flow .filter-option{display:flex;align-items:center;width:100%;gap:8px;padding:8px;border:0;background:transparent;border-radius:4px;color:inherit;text-align:left;cursor:pointer}.flow .filter-option:hover,.flow .filter-option.active{background:#223b56}.flow .filter-option small{margin-left:auto;color:#91b7db}.flow .filter-tick{display:grid;place-items:center;width:16px;height:16px;border:1px solid #58708b;border-radius:3px;flex-shrink:0}.flow .filter-option.active .filter-tick{background:#2d75ca;border-color:#2d75ca}.flow .filter-empty{display:block;padding:9px}.flow .clip-selected{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-top:11px}.flow .filter-chip{background:#1b3553;color:#d5e9ff;border:1px solid #416285;border-radius:5px;padding:5px 8px;cursor:pointer}.flow .filter-chip span{margin-left:4px;color:#9ebce1}.flow .clip-advanced{display:flex;align-items:end;gap:12px;flex-wrap:wrap;margin-top:12px;padding-top:12px;border-top:1px solid #2a3545}.flow .clip-advanced label{display:flex;flex-direction:column;gap:5px;font-size:12px;color:var(--muted,#94a3b8)}.flow .clip-advanced small{align-self:center;margin-left:auto}@media(max-width:1050px){.flow .clip-filter-grid{grid-template-columns:repeat(3,minmax(0,1fr))}.flow .filter-control:nth-child(5n) .filter-menu{left:0;right:auto}.flow .filter-control:nth-child(3n) .filter-menu{left:auto;right:0}}@media(max-width:650px){.flow .clip-filter-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.flow .filter-control:nth-child(3n) .filter-menu{left:0;right:auto}.flow .filter-control:nth-child(2n) .filter-menu{left:auto;right:0}}

.flow{display:grid;gap:14px;min-width:0}.flow .panel{padding:14px;min-width:0}.flow .bar,.flow .facets{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.flow .prev{margin-left:auto}.flow input:not([type=checkbox]),.flow select{height:34px;max-width:100%}.flow .facets{margin:14px 0;max-height:120px;overflow:auto}.flow .facets button{color:inherit;background:transparent;border:1px solid #394960;padding:6px 10px;border-radius:7px;cursor:pointer}.flow .facets b{color:#74b6ff}.flow .review .facets{max-height:none}.flow .review .facets span{background:#202e40;padding:5px 9px;border-radius:5px}.flow .chosen{border-color:#418fff;background:#162b47}.flow .cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,310px),1fr));gap:12px}.flow article{content-visibility:auto;contain-intrinsic-size:auto 285px}.flow article>div:not(.bar){overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.flow img{display:block;width:100%;object-fit:contain;background:#090e15;margin:10px 0;aspect-ratio:16/9;cursor:pointer}.flow .shade{position:fixed;inset:0;z-index:1100;background:#050810f2;display:flex;justify-content:center;align-items:stretch;overflow:hidden}.flow .review{width:100vw;max-width:100vw;height:100vh;max-height:100vh;margin:0;border-radius:0;border:none;overflow:auto;overflow-wrap:anywhere;box-sizing:border-box;padding:20px 26px 36px}.flow .review img{width:100%;max-height:calc(100vh - 270px);margin:0;object-fit:contain}.flow .player-stage{position:relative;margin:10px auto;background:#090e15;max-width:100%}.flow .player-canvas{display:block;width:100%;height:auto;aspect-ratio:auto}.flow .preview-status{position:absolute;inset:0;display:grid;place-items:center;background:#090e15b3;color:var(--text-muted);pointer-events:none}.flow .box-overlay{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}.flow .review pre{white-space:pre-wrap}.flow [role=alert]{color:#ffb250}
</style>
