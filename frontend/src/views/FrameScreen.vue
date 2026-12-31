<script setup lang="ts">
import MiningSort from "./MiningSort.vue";
import MiningPaths from "./MiningPaths.vue";
import {tsrFloor,tsrStatus} from "../tsrMining.js";
import "../tsrMining.css";
import MiningControls from "./MiningControls.vue";
import {useRoute,useRouter} from "vue-router";
import { ref,computed,onMounted,onUnmounted,watch } from "vue";
import {useFrameImages} from "./frameImages";
import {timingText} from "../screenTiming";
const {images,failed,plan,retry}=useFrameImages();
const route=useRoute();
const router=useRouter();
const taskCenter=computed(()=>"/tasks?module="+(imageMode.value?"IMAGE_FRAME":"OBJECT_FRAME"));
import TsrQuickReview from "./TsrQuickReview.vue";
const quickReview=ref(false)
function leaveQuick(){
 quickReview.value=false
 if(job.value)void open(job.value.id,1,-1,"")
}
const props=defineProps<{projects:any[],mode:string,reviewBatch?:boolean}>();
const split=ref("results")
const category=ref("")
const prefilled=computed(()=>props.reviewBatch&&split.value==="results")
const colors:Record<string,string>={"锥桶":"#ffbd44","路桩":"#33f7ef","减速带":"#f29dff"}
function predictionTitle(row:any){
 return Object.keys(colors).filter(k=>row.predictions?.[k]?.length).map(k=>k+" "+row.predictions[k].length).join(" · ")
}
function initialBoxes(){
 return selected.value?.box_feedback?.[boxLabel.value]?.boxes??selected.value?.predictions?.[boxLabel.value]??[]
}
const splitNames:Record<string,string>={results:"RC3 检测结果",independent:"独立盲测",south:"跨区加测",diagnostic:"留出复核",training:"训练补标"}
const percent=(v:number|null)=>v==null?"待补样本":(v*100).toFixed(1)+"%"
function nextPending(){
 const i=job.value?.next_pending;
 if(i!=null)void open("road-rc3",Math.floor(i/15)+1,i%15);
}
function changeSplit(key:string,filter=""){
 if(busy.value||targetPage.value)return;
 split.value=key;category.value=filter;job.value=null;
 void open("road-rc3");
}
const source=ref("directory"),directory=ref(""),project=ref(""),labels=ref<string[]>([]);
const picker=ref<HTMLDetailsElement>();
function closePicker(){
 if(picker.value)picker.value.open=false;
}
function outsidePicker(event:Event){
 if(!picker.value?.contains(event.target as Node))closePicker();
}
onMounted(()=>document.addEventListener("pointerdown",outsidePicker));
onUnmounted(()=>document.removeEventListener("pointerdown",outsidePicker));
const custom=ref(false),target=ref(""),condition=ref(""),exclude=ref("");
const forkLabel="实线分叉虚线";
const options=["减速带",forkLabel,"锥桶","水马","路桩","防撞桶","施工围挡","道路落物","轮胎","三角警示牌"];
const forkOnly=computed(()=>!imageMode.value&&!custom.value&&labels.value.length===1&&labels.value[0]===forkLabel);
const expand=ref(props.mode==='object');
const advanced=ref(false);
const jobDetailsOpen=ref(false);
const useGoals=ref(false),quantities=ref<Record<string,number>>({});
const typedTarget=computed({
 get:()=>custom.value?target.value:labels.value.join("、"),
 set:(value:string)=>{
  const words=[...new Set(value.split(/[、,，]/).map(v=>v.trim()).filter(Boolean))];
  if(!value||words.length&&words.every(v=>options.includes(v))&&!/[、,，]$/.test(value)){
   labels.value=words;custom.value=false;target.value="";condition.value="";exclude.value="";
  }else{
   custom.value=true;target.value=value;labels.value=[];
  }
 }
});
function switchTarget(){
 if(!custom.value){target.value=labels.value.length===1?labels.value[0]:"";advanced.value=true}
 custom.value=!custom.value;closePicker();
}
const goalKeys=computed(()=>props.mode==="image"?["以图搜图"]:custom.value?(target.value.trim()?[target.value.trim()]:[]):labels.value);
const amount=ref<number|"">("");
const separateGoals=computed(()=>useGoals.value&&goalKeys.value.length>1);
const goals=computed(()=>{
 if(!separateGoals.value){
  return amount.value===""?{}:Object.fromEntries(goalKeys.value.map(k=>[k,amount.value]));
 }
 return useGoals.value?Object.fromEntries(goalKeys.value.map(k=>[k,quantities.value[k]])):{};
});
const goalsValid=computed(()=>!Object.keys(goals.value).length||(goalKeys.value.length>0&&Object.values(goals.value).every(v=>Number.isInteger(v)&&v>0&&v<=10000000)));
const reasons:Record<string,string>={goal:"各类目标已达成",exhausted:"数据已遍历完",stopped:"已停止，候选已保留",limit:"已到旧版送检上限"};
const sampling=ref<"second"|"all"|"interval">("second"),stride=ref(10),similarity=ref(.72),confidence=ref(.35);
const directories=computed(()=>[...new Set(directory.value.split(/[\r\n]+/).map(v=>v.trim()).filter(Boolean))]);
const incremental=ref(false);
const samplingValid=computed(()=>sampling.value!=="interval"||(Number.isInteger(stride.value)&&stride.value>=1&&stride.value<=1000));
const samplingHint=computed(()=>{
 if(!samplingValid.value)return "间隔请输入 1 至 1000 的整数";
 if(sampling.value==="all")return "检测全部可读帧，不再抽帧。结果仍去重。";
 if(sampling.value==="second")return "按播放时间取帧，已抽帧视频请选择逐帧检测";
 return "依次取第 1、"+(1+stride.value)+"、"+(1+2*stride.value)+"… 张";
});
const picture=ref(""),input=ref<HTMLInputElement>(),preview=ref<HTMLImageElement>();
const region=ref<number[]|null>(null);
let origin:number[]|null=null;
const imageMode=computed(()=>props.mode==="image");
const job=ref<any>(),jobs=ref<any[]>([]),page=ref(1),idx=ref(-1),busy=ref(false),error=ref(""),notice=ref("");
const resultOrder=ref("score_desc");
async function sortResults(value:string){
 const previous=resultOrder.value;
 resultOrder.value=value;
 await open(job.value.id,1);
 if(error.value)resultOrder.value=previous;
}
const selected=computed(()=>job.value?.rows?.[idx.value]);
const skippedVideos=computed(()=>{
 const cfg=job.value?.config;
 const parts=cfg?.sources?.length?cfg.sources:[cfg];
 return {
  count:parts.reduce((n:number,s:any)=>n+(s?.unreadable_videos||0),0),
  examples:parts.flatMap((s:any)=>s?.video_errors||[])
 };
});
type Rect=[number,number,number,number];
const editingBoxes=ref(false), boxLabel=ref(""), draftBoxes=ref<Rect[]>([]);
const boxClasses=computed<string[]>(()=>props.reviewBatch?(job.value?.config.labels||[]):Array.from(new Set<string>([job.value?.config?.target,
 ...(job.value?.config?.labels||[]),"叉车","水马","路桩","行人","自行车","摩托车","小车","货车","公交车",
 "限速标志","禁令标志","警告标志","指示标志","指路标志","信号灯","人行横道标志"].filter(Boolean))));
const drawing=ref<Rect|null>(null);
let anchor:{x:number,y:number,id:number}|undefined;
function loadBoxes(){
 anchor=undefined; drawing.value=null;
 draftBoxes.value=initialBoxes().map((x:Rect)=>[...x]);
}
watch(boxLabel,loadBoxes);
watch(()=>selected.value?.sha256,()=>{
 editingBoxes.value=false;
 boxLabel.value=(prefilled.value&&(category.value||boxClasses.value.find(k=>selected.value?.predictions?.[k]?.length)))||(props.reviewBatch&&boxClasses.value.find(k=>selected.value?.box_feedback?.[k]?.present==null))||boxClasses.value[0]||"";
 loadBoxes();
});
function pointOnFrame(e:PointerEvent){
 const r=canvas.value!.getBoundingClientRect();
 return {x:Math.min(1,Math.max(0,(e.clientX-r.left)/r.width)),y:Math.min(1,Math.max(0,(e.clientY-r.top)/r.height))};
}
function finishBox(e:PointerEvent){
 if(!anchor||anchor.id!==e.pointerId)return;
 slide(e);
 const r=drawing.value;
 if(r&&(r[2]-r[0])*selected.value.width>=2&&(r[3]-r[1])*selected.value.height>=2)draftBoxes.value.push(r);
 anchor=undefined;drawing.value=null;
}
function dirtyDraft(){
 return props.reviewBatch&&JSON.stringify(draftBoxes.value)!==JSON.stringify(initialBoxes());
}
function canLeave(){
 return !busy.value&&(!dirtyDraft()||window.confirm("当前类别的画框尚未保存，放弃修改？"));
}
async function saveBoxes(decision:"save"|"absent"|"withdraw"|"all_absent"|"accept_frame"|"with_target"|"without_target",label=boxLabel.value){
 const row=selected.value;
 if(!row||!label)return;
 if(decision==="accept_frame"&&(!prefilled.value||dirtyDraft()))return;
 if(decision==="all_absent"&&!window.confirm("确认当前整帧没有锥桶、路桩和减速带？"))return;
 if(decision==="absent"&&!window.confirm("确认整张图没有"+label+"？"))return;
 await action("learn_boxes",{sha256:row.sha256,label,decision,complete:true,absent:decision==="absent"||decision==="all_absent",
  ...(props.reviewBatch?{seal:row.seal||job.value.seal,split:split.value,category:category.value,revisions:Object.fromEntries(boxClasses.value.map(k=>[k,row.box_feedback?.[k]?.revision||0]))}:{}),
  boxes:decision==="save"?draftBoxes.value:[],revision:row.box_feedback?.[label]?.revision||0});
 if(!error.value){
  editingBoxes.value=!!props.reviewBatch&&editingBoxes.value;
  if(props.reviewBatch&&decision!=="withdraw"){
   const next=boxClasses.value.find(k=>selected.value?.box_feedback?.[k]?.present==null);
   if(next)boxLabel.value=next;
   else if(job.value.next_pending!=null){loadBoxes();nextPending();return}
  }
  loadBoxes()
 }
}
const boxPreference="cleaning.viewer.showBoxes";
const showBoxes=ref(localStorage.getItem(boxPreference)!=="0");
watch(showBoxes,enabled=>localStorage.setItem(boxPreference,enabled?"1":"0"));
const count=computed(()=>job.value?.filtered??job.value?.matched??0);
const pages=computed(()=>Math.max(1,Math.ceil(count.value/15)));
function gradedSigns(row:any){return row?.hits?.some((h:any)=>h.decision==="front"||h.decision==="review")}
function needsSignCheck(row:any){
 return gradedSigns(row)&&(row.hits.some((h:any)=>h.decision==="review"&&!["yes","no"].includes(h.review))
  ||row.hits.every((h:any)=>h.review==="no"))
}
const pending=computed<string[]>(()=> (job.value?.rows||[]).filter((r:any)=>!r.decision&&!needsSignCheck(r)).map((r:any)=>r.sha256));
function className(code:string){return job.value?.fine35?.classes?.[code]||code}
function hitName(h:any){if(h.fine_name)return h.fine_name;return h.label===forkLabel&&h.direction?(h.direction==="left"?"左分叉":"右分叉"):h.label}
function hitNames(row:any){return [...new Set(row.hits.map(hitName))].join("、")}
function hitColorClass(h:any){
 if(h?.region)return "region";
 if(["OTHER","Other"].includes(h?.label))return "other-box";
 const fl=job.value?.filter_label;
 if(fl && !["OTHER","Other"].includes(fl) && h?.label && h.label!==fl)return "peer-box";
 return "";
}
const paintPresets: Record<string,string> = {[forkLabel]:"fork",分岔点:"fork",汇入点:"merge",虚实变化点:"transition",三色线:"tricolor",双黄线:"double_yellow",纵向减速标线:"longitudinal",斑马线:"zebra",黄实线:"solid",停止线:"stop"};
const chosen=ref(new Set<string>());
const labelFilterQuery=ref("");
const labelsExpanded=ref(false);
const labelOnlyNonZero=ref(false);
const allLabelEntries=computed<[string,number][]>(()=>{
 const lc=job.value?.label_counts||{};
 const entries=Object.entries(lc).filter(([code])=>!job.value?.faces||!["Other·背面","非交通牌","待核实"].includes(code)).map(([k,v])=>[k,Number(v||0)] as [string,number]);
 return job.value?.fine35?entries.sort((a,b)=>b[1]-a[1]):entries;
});
const filteredLabelEntries=computed<[string,number][]>(()=>{
 const q=labelFilterQuery.value.trim().toLowerCase();
 let list=allLabelEntries.value;
 if(labelOnlyNonZero.value)list=list.filter(([,n])=>n>0);
 if(q)list=list.filter(([k])=>k.toLowerCase().includes(q)||className(k).includes(q));
 return list;
});
const visibleLabelEntries=computed<[string,number][]>(()=>{
 const list=filteredLabelEntries.value;
 if(labelsExpanded.value||labelFilterQuery.value.trim()||list.length<=10)return list;
 const top=list.slice(0,10);
 const cur=job.value?.filter_label;
 if(cur&&!top.some(([k])=>k===cur)){
  const found=list.find(([k])=>k===cur);
  if(found)return [...top.slice(0,9),found];
 }
 return top;
});
const quotaSummary=computed(()=>{
 const goals=job.value?.config?.goals;
 const counts=job.value?.candidate_counts;
 if(!goals||!counts)return "";
 const keys=Object.keys(goals).filter(k=>Number(goals[k])>0);
 if(!keys.length)return "";
 const met=keys.filter(k=>Number(counts[k]||0)>=Number(goals[k])).length;
 return `配额达标 ${met} / ${keys.length} 类`;
});
const simPoolResult=ref<{source_job:string;pool_id:string;boxes:number;count:number}|null>(null);
const reviewStats=ref<any>();
const downloadLink=ref("");
const canSelect=computed(()=>!!job.value?.rows?.length&&!job.value.config.validation_only&&!job.value.config.paint_trial);
const canLearn=computed(()=>canSelect.value&&!imageMode.value&&!job.value.config.target&&
 ["running","paused","review","failed","stopped"].includes(job.value.state));
const selectable=computed(()=>job.value?.rows?.filter((r:any)=>r.decision!=="no")||[]);
const pageChecked=computed(()=>selectable.value.length>0&&selectable.value.every((r:any)=>chosen.value.has(r.sha256)));
let statsTimer:number, statsSeq=0;
async function refreshStats(){
 if(!canLearn.value)return;
 const id=job.value.id,n=++statsSeq;
 try{
  const data=await api("",{id,action:"frame_learning_status"});
  if(job.value?.id===id&&statsSeq===n)reviewStats.value=data.job;
 }catch{if(statsSeq===n)reviewStats.value=undefined}
}
watch(()=>[job.value?.id,job.value?.filter_label].join("|"),()=>{
 chosen.value.clear();downloadLink.value="";
});
watch(()=>job.value?.id,()=>{reviewStats.value=undefined;statsSeq++});
watch(()=>canLearn.value?job.value.id:"",id=>{
 clearInterval(statsTimer);
 if(id){void refreshStats();statsTimer=window.setInterval(()=>{if(!document.hidden)void refreshStats()},60000)}
},{flush:"post"});
onUnmounted(()=>clearInterval(statsTimer));
function selectPage(){
 const remove=pageChecked.value;
 for(const r of selectable.value){
  if(remove)chosen.value.delete(r.sha256);
  else chosen.value.add(r.sha256);
 }
}
async function selectAll(confirmed=false){
 if(busy.value)return;
 busy.value=true;error.value="";
 const id=job.value.id;
 try{
  const r=await api("",{action:"selection_keys",id,sort:resultOrder.value,filter_label:job.value.filter_label||"",confirmed});
  if(job.value?.id===id)chosen.value=new Set(r.job.keys);
 }catch(e:any){error.value=e.message}finally{busy.value=false}
}
const shareExportOpen=ref(false),shareExportDir=ref(localStorage.getItem("cleaning.export.shareDir")||"\\\\192.168.20.206\\Data_Platform\\"),shareExportConfirm=ref(false),shareExportResult=ref<{count:number,unc_path:string,exported_dir:string}|null>(null);
watch(shareExportDir,v=>localStorage.setItem("cleaning.export.shareDir",v));
async function exportToShare(){
 if(!chosen.value.size||busy.value)return;
 const target=shareExportDir.value.trim();
 if(!target){error.value="请填写目标网盘路径";return}
 const id=job.value.id,keys=Array.from(chosen.value);
 if(shareExportConfirm.value&&!window.confirm("将所选 "+keys.length+" 张原图标记为确认交付并直接导出到网盘？不会写入训练标签。"))return;
 busy.value=true;error.value="";shareExportResult.value=null;
 try{
  const r=await api("",{action:"export_selection",id,sort:resultOrder.value,keys,confirm:shareExportConfirm.value,filter_label:job.value.filter_label||"",target_dir:target});
  if(job.value?.id!==id)return;
  shareExportResult.value={count:r.job.count,unc_path:r.job.unc_path,exported_dir:r.job.exported_dir};
  if(shareExportConfirm.value)await open(id,page.value);
 }catch(e:any){error.value=e.message}finally{busy.value=false}
}
async function exportSelected(confirm:boolean){
 if(!chosen.value.size||busy.value)return;
 const id=job.value.id,keys=Array.from(chosen.value);
 if(confirm&&!window.confirm("将所选 "+keys.length+" 张原图标记为确认交付并下载 ZIP？不会写入训练标签。"))return;
 busy.value=true;error.value="";
 try{
  const r=await api("",{action:"export_selection",id,sort:resultOrder.value,keys,confirm,filter_label:job.value.filter_label||""});
  if(job.value?.id!==id)return;
  downloadLink.value=base+"?id="+id+"&selection="+r.job.token;
  const link=document.createElement("a");
  link.href=downloadLink.value;link.download="frames-"+r.job.token+".zip";
  document.body.appendChild(link);link.click();link.remove();
  if(confirm)await open(id,page.value);
 }catch(e:any){error.value=e.message}finally{busy.value=false}
}
function reviewed(row:any){
 return Object.entries(row.learning||{}).filter(([,v]:any)=>v.answer).map(([label,v]:any)=>label+(v.answer==="yes"?" ✓":" ×")).join(" · ");
}
async function reviewFrame(label:string,answer:string){
 const row=selected.value;
 if(!canLearn.value||!row||busy.value||!images.has(url(row)))return;
 const previous=row.learning?.[label],id=job.value.id;
 busy.value=true;error.value="";
 try{
  const r=await api("",{id,action:"review_frame",sha256:row.sha256,label,
   decision:previous?.answer===answer?"":answer,revision:previous?.revision||0});
  if(job.value?.id!==id)return;
  statsSeq++;
  reviewStats.value=r.job;
  row.learning=r.job.learning;
 }catch(e:any){error.value=e.message}finally{busy.value=false}
}
function batchExport(){
 if(window.confirm("导出此任务所有类别、所有页面已确认的 "+job.value.confirmed+" 张原图和清单？校验通过后将锁定复核结果。"))void action("export")
}
const locked=computed(()=>!!job.value?.faces?.section || !job.value?.rows || !["review","failed"].includes(job.value.state));
const statuses:Record<string,string>={paused:"已暂停",queued:"等待 GPU",running:"检索中",empty:"无匹配",review:"人工确认",ready:"已校验，待下载",packing:"核验原图中",delivered:"已交付",failed:"失败",stopped:"已停止"};
const reuseTags=ref(true);
function manualTag(t?:any,add?:string){
 const label=t?.label||add||window.prompt("新增当前帧标签，如白天、雨天、倒地自行车")?.trim()
 if(label)void action("tag_frame",{sha256:selected.value.sha256,label,decision:t?"":"yes",revision:t?.revision||0})
}
function tagHit(hit:any,slot:number,d:string){
 const decision=hit.review===d?"":d;
 const reason=decision==="no"?window.prompt("驳回原因（可选，例如尾灯、阴影）",""):"";
 if(reason!==null)void action("tag_hit",{sha256:selected.value.sha256,slot,decision,revision:hit.revision||0,reason})
}
const base="/api/frame-screen";
type Paint={name:string,key:string,rule:string,enabled:boolean,preset?:Record<string,string|number>}
const paint=ref<Paint[]>([]),newTag=ref('')
const trials=computed(()=>paint.value.filter(x=>x.enabled))
const trialChosen=computed(()=>labels.value.some(k=>trials.value.some(x=>x.name===k)))
onMounted(async()=>{
 try{
  const response=await fetch(base+'?paint_catalog=1')
  if(response.ok) paint.value=(await response.json()).items||[]
 }catch{ /* Free-form review remains available on older servers. */ }
})
function recipe(hit:any):Record<string,string|number>|undefined{
 const p=paint.value.find(x=>x.name===hit.label)?.preset
 if(p)return p
 const kind=paintPresets[hit.label]
 if(!kind||(['fork','merge'].includes(kind)&&!['left','right'].includes(hit.direction)))return
 return {kind,side:hit.direction,color:kind==='solid'?'yellow':'white'}
}
function previewRoute(hit:any){
 const {kind,...spec}=recipe(hit)!
 return {path:'/workbench',query:{module:'gnd',layout:kind,...spec,referenceJob:job.value.id,referenceFrame:selected.value.sha256}}
}
let timer:number,seq=0;
let request:AbortController|undefined;
const targetPage=ref(0), shownPage=computed(()=>targetPage.value||page.value);
function cancelPage(){
 request?.abort();request=undefined;targetPage.value=0;
}
async function api(query="",body?:any,signal?:AbortSignal){
 const endpoint=props.reviewBatch?base+"?road_review=road-rc3&split="+split.value+"&category="+encodeURIComponent(category.value)+(query?"&"+query.slice(1):""):base+query;
 const res=await fetch(endpoint,body?{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)}:{signal,cache:"no-store"});
 const value=await res.json();
 if(!value.ok)throw Error(value.error||"加载失败");
 return value;
}
const taskStorage=()=>"screen-last:"+props.mode+":"+group.value;
function syncTaskLink(id:string){
 if(props.reviewBatch||!group.value||route.query.tab!=="objects"||pathMode.value)return;
 if(route.query.group===group.value&&(route.query.screenJob||"")===id)return;
 void router.replace({path:route.path,query:{...route.query,group:group.value,screenJob:id||undefined,quick:undefined,source:undefined}});
}
function update(j:any){
 if(!props.reviewBatch&&group.value&&j.id){
  localStorage.setItem(taskStorage(),j.id);
  syncTaskLink(j.id);
 }
 job.value=j;
 jobs.value=[j,...jobs.value.filter(t=>t.id!==j.id)];
}
async function open(id:string,p=1,pos=-1,label=job.value?.id===id?job.value.filter_label||"":"",poll=false ){
 cancelPage();
 const ctl=request=new AbortController();
 if(!poll)targetPage.value=p;
 const n=++seq;
 try{
 const result=await api("?id="+id+"&page="+p+"&filter_label="+encodeURIComponent(label)+(props.reviewBatch?"":"&sort="+resultOrder.value),undefined,ctl.signal);
 if(n!==seq||ctl.signal.aborted||(poll&&idx.value>=0))return;
 update(result.job);page.value=p;idx.value=pos;error.value="";
 }catch(e:any){if(seq===n&&!ctl.signal.aborted)error.value=e.message}
 finally{if(request===ctl){request=undefined;targetPage.value=0}}
}
const groups=ref<any[]>([]),group=ref(localStorage.getItem("screen-group")||"");
const extraGroups=ref<string[]>([]),taskName=ref(""),submitted=ref("");
const groupName=ref(""),creating=ref(false);
const current=computed(()=>groups.value.find(g=>g.id===group.value));
const editing=ref(false),deleting=ref(false);
function paths(item:any):string[]{
 return item?.directories?.length?item.directories:item?.directory?[item.directory]:[];
}
const currentPaths=computed(()=>paths(current.value));
const pathMode=ref(false),pathInput=ref("");
function comparablePath(input:string){
 const s=input.trim().replace(/^"|"$/g,"").replace(/\\/g,"/").replace(/\/+$/,"");
 return s.replace(/^\/\/192\.168\.20\.206\//,"/mnt/")
   .replace(/^w:\//i,"/mnt/Data_Platform/").replace(/^v:\//i,"/mnt/logs_new/").replace(/^z:\//i,"/mnt/");
}
const sourcePaths=computed(()=>Array.from(new Set(pathInput.value.split(/[\r\n]+/).map(comparablePath).filter(Boolean))));
const sourceKey=(items:string[])=>JSON.stringify(items.map(comparablePath));
function matchPaths(items:any[],key:string){
 const matching=items.filter(g=>!g.project&&g.id!=="legacy"&&sourceKey(paths(g))===key);
 return matching.find(g=>g.id===group.value)||matching[0];
}
const matchedPathGroup=computed(()=>sourcePaths.value.length?matchPaths(groups.value,sourceKey(sourcePaths.value)):null);
function beginPath(){
 cancelPage();seq++;
 pathMode.value=true;creating.value=false;deleting.value=false;
 extraGroups.value=[];submitted.value="";error.value="";notice.value="";incremental.value=false;
}
function returnToProjects(){
 pathMode.value=false;
 if(groups.value.length)void init();else editGroup();
}
async function pathGroup(){
 const dirs=sourcePaths.value;
 if(!dirs.length)throw Error("请输入源数据目录");
 if(dirs.some(path=>/\.(mp4|avi|mkv|mov|vin|jpg|jpeg|png|webp)$/i.test(path)))
   throw Error("请填写源数据目录，不能用单个文件代替目录");
 const key=sourceKey(dirs);
 const list=await api("?group=none");
 let item=matchPaths(list.projects,key);
 if(!item){
   const leaf=dirs[0].split("/").pop()||"数据";
   let hash=2166136261;
   for(let i=0;i<key.length;i++)hash=Math.imul(hash^key.charCodeAt(i),16777619);
   const name="路径 · "+leaf.slice(0,44)+(dirs.length>1?" 等 "+dirs.length+" 个目录":"")+" · "+(hash>>>0).toString(16);
   try{
     item=(await api("",{action:"new_project",name,directories:dirs,project:""})).job;
   }catch(e){
     // A second tab may have registered this source between lookup and create.
     item=matchPaths((await api("?group=none")).projects,key);
     if(!item)throw e;
   }
 }
 if(!item?.id||sourceKey(paths(item))!==key)throw Error("目录与挖掘项目不一致，请重新确认");
 return item;
}
function editGroup(edit=false){
 const item=edit?current.value:null;
 editing.value=edit;deleting.value=false;error.value="";
 groupName.value=item?.name||"";
 source.value=item?.project?"project":"directory";
 project.value=item?.project||"";
 directory.value=paths(item).join("\n");
 creating.value=true;
}
const deletionPreview=ref<{id:string;count:number;confirmation:string}|null>(null);
function openNewProject(){
 if(busy.value)return;
 pathMode.value=false;editGroup()
}
async function previewDelete(){
 if(deleting.value){deleting.value=false;return}
 if(!current.value||busy.value||group.value==="legacy")return;
 busy.value=true;error.value="";
 try{
  const r=await api("",{action:"preview_delete_project",group:group.value});
  if(r.job.id===group.value){deletionPreview.value=r.job;deleting.value=true}
 }catch(e:any){error.value=e.message}
 finally{busy.value=false}
}
async function deleteGroup(){
 if(!current.value||group.value==="legacy"||busy.value)return;
 busy.value=true;
 try{
  if(deletionPreview.value?.id!==group.value)return;
  await api("",{action:"delete_project",group:group.value,confirmation:deletionPreview.value.confirmation});
  group.value="";localStorage.removeItem("screen-group");
  await init();
 }catch(e:any){deleting.value=false;error.value=e.message}
 finally{busy.value=false}
}
async function createGroup(){
 busy.value=true;
 try{
  const r=await api("",{action:editing.value?"update_project":"new_project",group:editing.value?group.value:undefined,name:groupName.value.trim(),directories:source.value==="directory"?directories.value:[],project:source.value==="project"?project.value:""});
  group.value=r.job.id;groupName.value="";directory.value="";project.value="";
  await init();
 }catch(e:any){error.value=e.message}
 finally{busy.value=false}
}
let firstLoad=true;
const visualPrompt=ref(false);
async function init(){
 if(props.reviewBatch){await open("road-rc3");return}
 pathMode.value=false;
 incremental.value=false;
 creating.value=false;editing.value=false;deleting.value=false;
 extraGroups.value=[];submitted.value="";taskName.value="";jobs.value=[];
 const n=++seq;
 cancelPage();
 idx.value=-1;job.value=null;notice.value="";error.value="";
 try{
 const list=await api("?group=none");
 if(n!==seq)return;
 visualPrompt.value=list.visual_prompt===true;
 groups.value=list.projects;
 if(firstLoad&&route.query.source==="path"&&!route.query.screenJob){
   firstLoad=false;beginPath();return;
 }
 if(!job.value&&route.query.group&&firstLoad)group.value=String(route.query.group);
 if(!current.value)group.value=(firstLoad&&route.query.screenJob&&groups.value.some(g=>g.id==="legacy"))?"legacy":groups.value[0]?.id||"";
 if(!group.value){firstLoad=false;beginPath();return}
 localStorage.setItem("screen-group",group.value);
 const r=await api("?group="+encodeURIComponent(group.value)+"&mode="+props.mode);
 if(n!==seq)return;
 jobs.value=r.jobs.filter((j:any)=>j.config.mode===props.mode);
 const requested=firstLoad?route.query.screenJob:null;firstLoad=false;
 if(requested&&!jobs.value.some(j=>j.id===requested)){error.value="挖掘任务已删除或不存在";return}
 const previous=localStorage.getItem(taskStorage());
 if(jobs.value.length)await open(String(requested||jobs.value.find((v:any)=>v.id===previous)?.id||jobs.value[0].id));
 else syncTaskLink("");
 if(requested&&job.value?.id===requested&&job.value?.faces?.annotation&&route.query.quick==="1")quickReview.value=true;
 }catch(e:any){error.value=e.message}
}
watch(()=>props.mode,init);
function pick(file?:File){
 if(!file)return;
 if(!["image/jpeg","image/png","image/webp"].includes(file.type)){error.value="请使用 JPG、PNG 或 WebP";return}
 const url=URL.createObjectURL(file),img=new Image();
 img.onload=()=>{
 URL.revokeObjectURL(url);
 if(Math.min(img.width,img.height)<32){error.value="参考图短边至少 32 像素";return}
 const c=document.createElement("canvas"),scale=Math.min(1,1600/Math.max(img.width,img.height));
 c.width=Math.round(img.width*scale);c.height=Math.round(img.height*scale);
 c.getContext("2d")!.drawImage(img,0,0,c.width,c.height);
 picture.value=c.toDataURL("image/jpeg",.96);region.value=null;error.value="";
 };
 img.onerror=()=>{URL.revokeObjectURL(url);error.value="参考图无法读取"};
 img.src=url;
}
function point(e:PointerEvent){
 const b=preview.value!.getBoundingClientRect();
 return [(e.clientX-b.left)/b.width,(e.clientY-b.top)/b.height].map(v=>Math.min(1,Math.max(0,v)));
}
function begin(e:PointerEvent){
 preview.value!.setPointerCapture(e.pointerId);origin=point(e);region.value=null;
}
function draw(e:PointerEvent){
 if(!origin)return;
 const [a,b]=origin,[x,y]=point(e);
 region.value=[Math.min(a,x),Math.min(b,y),Math.abs(x-a),Math.abs(y-b)];
}
function reference(){
 const im=preview.value;
 if(!im||!im.naturalWidth)throw Error("请先上传参考图");
 const [x,y,w,h]=region.value||[0,0,1,1];
 const c=document.createElement("canvas");c.width=im.naturalWidth*w;c.height=im.naturalHeight*h;
 if(Math.min(c.width,c.height)<32)throw Error("框选区域过小，请放大选区");
 c.getContext("2d")!.drawImage(im,im.naturalWidth*x,im.naturalHeight*y,c.width,c.height,0,0,c.width,c.height);
 return c.toDataURL("image/jpeg",.96).split(",")[1];
}
const tsrSwitch=ref(false);
let savedPrompt: [boolean,string,string,string,string[]]|undefined;
function toggleTsr(){
 if(busy.value||imageMode.value)return;
 closePicker();
 if(!tsrSwitch.value){
  savedPrompt=[custom.value,target.value,condition.value,exclude.value,labels.value.slice()];
  custom.value=true;target.value="交通标识";condition.value="";exclude.value="";labels.value=[];
 }else if(savedPrompt){
  [custom.value,target.value,condition.value,exclude.value,labels.value]=savedPrompt;
 }
 tsrSwitch.value=!tsrSwitch.value;
}
async function action(name:string,data:any={}){
 if(busy.value)return;
 if(name==="continue_remaining"&&!window.confirm("用当前引擎新建任务，只扫描剩余或有变化的帧。旧任务候选和复核结果保持独立。"))return;
 busy.value=true;error.value="";notice.value="";
 const n=++seq;
 try{
 const body:any={id:job.value?.id,action:name,page:page.value,filter_label:job.value?.filter_label||"",...data};
 if(name==="search"){
 if(!pathMode.value&&(!current.value||group.value==="legacy"))throw Error("请选择挖掘项目");
 if(!imageMode.value&&tsrSwitch.value){
  custom.value=true;target.value="交通标识";labels.value=[];
 }
 if(!imageMode.value&&custom.value&&!target.value.trim())throw Error("请填写物体名称");
 if(!imageMode.value&&!custom.value&&!labels.value.length)throw Error("请至少选择一种物体");
 Object.assign(body,{tsr_switch:!imageMode.value&&tsrSwitch.value,reuse_tags:reuseTags.value,expand:expand.value,mode:props.mode,limit:0,goals:goals.value,per_second:sampling.value==="second",stride:sampling.value==="all"?1:sampling.value==="second"?10:stride.value,similarity:similarity.value,confidence:confidence.value,
 group:group.value,...(!imageMode.value&&custom.value?{target:target.value,condition:condition.value,exclude:exclude.value}:{}),
 labels:imageMode.value?[]:labels.value,reference:imageMode.value?reference():undefined});
 if(imageMode.value&&visualPrompt.value&&region.value){
  body.reference=picture.value.split(",")[1];
  body.reference_region=region.value;
 }
  if(pathMode.value){
   const g=await pathGroup();
   if(n!==seq)return;
   const result=await api("",{...body,id:undefined,group:g.id,incremental:incremental.value,task_name:taskName.value.trim()});
   if(n!==seq)return;
   group.value=g.id;localStorage.setItem("screen-group",g.id);
   groups.value=[g,...groups.value.filter(x=>x.id!==g.id)];
   jobs.value=[];update(result.job);page.value=1;idx.value=-1;
   pathMode.value=false;submitted.value="已提交 · "+g.name;
   await router.push(taskCenter.value);
   return;
  }
  const ids=[group.value,...extraGroups.value.filter(x=>x!==group.value)];
  const completed:string[]=[],failed:string[]=[];
  submitted.value="";
  for(const id of ids){
   const g=groups.value.find(item=>item.id===id);
   try{
    const response=await api("",{...body,group:id,incremental:incremental.value,task_name:taskName.value.trim()});
    completed.push(g.name);
    if(n===seq&&id===group.value){update(response.job);page.value=1;idx.value=-1}
   }catch(e:any){failed.push(g.name+" · "+e.message)}
  }
  extraGroups.value=[];
  if(completed.length)submitted.value="已提交 "+completed.length+" 个项目 · "+completed.join("、");
  error.value=failed.join("；");return;
 }
 if(!props.reviewBatch&&["review","approve_page","learn_boxes","learn_frame","tag_frame","tag_hit"].includes(name))body.sort=resultOrder.value;
 const r=await api("",body);
 if(n!==seq)return;
 update(r.job);
 if(name==="export_sim_pool"&&r.job?.sim_pool)simPoolResult.value=r.job.sim_pool;
 if(name==="review"&&data.decision==="no")chosen.value.delete(data.sha256);
 if(["resume","continue_remaining"].includes(name)){page.value=1;idx.value=-1}

 if(name==="review"&&idx.value>=0&&data.decision)await move(1);
 }catch(e:any){error.value=e.message}
 finally{busy.value=false}
}
function decide(row:any,d:string){return action("review",{sha256:row.sha256,decision:row.decision===d?"":d})}
function reclassifyHit(hitIndex:number,newLabel:string){
 if(!selected.value||!newLabel)return;
 return action("reclassify_hit",{sha256:selected.value.sha256,hit_index:hitIndex,previous_label:selected.value.hits[hitIndex].label,new_label:newLabel});
}
async function exportSimPool(){
 if(busy.value||!job.value)return;
 const id=job.value.id;
 const selected=[...chosen.value];
 if(!window.confirm((selected.length?'从选中的 '+selected.length+' 帧':'从整个任务')+'按框提取 Other 和背面牌？34 类业务框、非标牌和待核实框不入池。'))return;
 busy.value=true;error.value="";simPoolResult.value=null;
 try{
  const result=await api("",{action:"export_sim_pool",id,selected,scope:selected.length?"selected":"all_eligible"});
  if(job.value?.id===id)simPoolResult.value={...result.job.sim_pool,source_job:id};
 }catch(e:any){error.value=e.message}
 finally{busy.value=false}
}
async function move(step:number){
 if(targetPage.value||!canLeave())return;
 const j=idx.value+step;
 if(j>=0&&j<job.value.rows.length)idx.value=j;
 else if(page.value+step>=1&&page.value+step<=pages.value)await open(job.value.id,page.value+step,step<0?14:0);
}
function keys(e:KeyboardEvent){
 if(quickReview.value)return;
 if(!selected.value||busy.value)return;
 if(e.key==="Escape")closeViewer();
 if(e.ctrlKey||e.metaKey||e.altKey||e.target instanceof HTMLElement&&e.target.closest('textarea,select,input:not([type=checkbox]),[contenteditable=true]'))return;
 if(e.code==="KeyB"&&!e.repeat)showBoxes.value=!showBoxes.value;
 if(e.key==="ArrowLeft")void move(-1);
 if(e.key==="ArrowRight")void move(1);
}
function paste(e:ClipboardEvent){if(imageMode.value&&idx.value<0&&e.clipboardData?.files[0])pick(e.clipboardData.files[0])}
function url(row:any,thumb=false){return base+(props.reviewBatch?"?road_review=road-rc3&seal="+(row.seal||job.value.seal)+"&id=":"?id=")+job.value.id+"&image="+row.sha256+(thumb?"&thumb=1":"")}
function closeViewer(){if(!canLeave())return;cancelPage();idx.value=-1}
watch(()=>[job.value,idx.value],()=>{
 const data=job.value,rows=data?.rows||[],i=idx.value;
 const keys:string[]=[];
 if(rows[i]){
  const nearby=[rows[i],rows[i+1]||{sha256:data.next_images?.[0]},rows[i-1]||{sha256:data.previous_image}];
  for(const row of nearby)if(row.sha256)keys.push(url(row));
  keys.push(url(rows[i],true));
 }
 keys.push(...rows.map((r:any)=>url(r,true)));
 if(i<0)for(const sha256 of data?.next_images||[])keys.push(url({sha256},true));
 plan(keys);
});
const scale=ref(1),dx=ref(0),dy=ref(0),viewport=ref<HTMLElement>(),canvas=ref<HTMLElement>();
let drag:{x:number,y:number,id:number}|undefined;
function resetZoom(){scale.value=1;dx.value=dy.value=0;drag=undefined}
watch(()=>selected.value?.sha256,resetZoom);
function pan(x:number,y:number){
 if(!viewport.value||!canvas.value)return;
 const limit=(n:number,extent:number)=>Math.max(-extent,Math.min(extent,n));
 dx.value=limit(x,Math.max(0,(canvas.value.offsetWidth*scale.value-viewport.value.clientWidth)/2));
 dy.value=limit(y,Math.max(0,(canvas.value.offsetHeight*scale.value-viewport.value.clientHeight)/2));
}
function zoom(factor:number,event?:MouseEvent){
 const bounds=viewport.value!.getBoundingClientRect();
 const x=event?event.clientX-bounds.left-bounds.width/2:0;
 const y=event?event.clientY-bounds.top-bounds.height/2:0;
 const before=scale.value;
 scale.value=Math.min(8,Math.max(1,before*factor));
 pan(x+(dx.value-x)*scale.value/before,y+(dy.value-y)*scale.value/before);
}
function grab(e:PointerEvent){
 if(editingBoxes.value&&canvas.value&&e.button===0&&e.isPrimary&&!busy.value){
  viewport.value!.setPointerCapture(e.pointerId);
  anchor={...pointOnFrame(e),id:e.pointerId};return;
 }
 if(scale.value<=1||e.button!==0)return;
 viewport.value!.setPointerCapture(e.pointerId);
 drag={x:e.clientX-dx.value,y:e.clientY-dy.value,id:e.pointerId};
}
function slide(e:PointerEvent){
 if(anchor?.id===e.pointerId&&canvas.value){
  const p=pointOnFrame(e);
  drawing.value=[Math.min(anchor.x,p.x),Math.min(anchor.y,p.y),Math.max(anchor.x,p.x),Math.max(anchor.y,p.y)];return;
 }
 if(drag?.id===e.pointerId)pan(e.clientX-drag.x,e.clientY-drag.y);
}
function box(row:any,h:any){
 const [x,y,r,b]=h.box;
 return {left:100*x/row.width+"%",top:100*y/row.height+"%",width:100*(r-x)/row.width+"%",height:100*(b-y)/row.height+"%"};
}
function copy(text:string){
 const el=document.createElement("textarea");el.value=text;document.body.appendChild(el);el.select();
 notice.value=document.execCommand("copy")?"已复制源路径":"请选中路径复制";el.remove();
}
onMounted(()=>{
 void init();window.addEventListener("paste",paste);window.addEventListener("keydown",keys);
 timer=window.setInterval(()=>{if(!quickReview.value&&!pathMode.value&&!request&&!document.hidden&&idx.value<0&&!busy.value&&(["running","queued","packing"].includes(job.value?.state)||(job.value?.fine35&&!job.value.fine35.completed)))void open(job.value.id,page.value,-1,job.value.filter_label||"",true)},3000);
});
onUnmounted(()=>{seq++;cancelPage();clearInterval(timer);window.removeEventListener("paste",paste);window.removeEventListener("keydown",keys)});
</script>
<template>
<section class="screen">
<TsrQuickReview v-if="quickReview&&job?.faces?.annotation" :id="job.id" @close="leaveQuick" />
<div class="panel form" v-if="reviewBatch">
 <div class="line">
  <button v-for="(title,k) in splitNames" :key="k" class="btn secondary" :class="{activeSplit:split===k}" :disabled="busy||!!targetPage" @click="changeSplit(String(k))">
   {{title}} <template v-if="job">{{job.progress[k].done}} / {{job.progress[k].total}}</template>
  </button>
  <button class="btn right" :disabled="job?.next_pending==null||!!targetPage" @click="nextPending">{{prefilled?'查看待复核':'继续标注'}}</button>
 </div>
 <div v-if="prefilled&&job" class="line">
  <button class="btn secondary" :class="{activeSplit:!category}" @click="changeSplit('results')">全部 {{job.progress.results.total}} 张</button>
  <button v-for="(n,k) in job.categories" :key="k" class="btn secondary" :style="{color:colors[String(k)]}" :class="{activeSplit:category===k}" :disabled="!n" @click="changeSplit('results',String(k))">{{k}} {{n}} 张</button>
  <span>点击图片看新版框，可直接确认或修正。减速带虚线框为检索区域。</span>
 </div>
 <span v-if="!prefilled">只需判断整帧有无目标，无需画框。只标可见实体减速带，不标平面标线和路缘石。柔性导向柱归入路桩。</span>
 <div v-if="!prefilled&&job?.assisted" class="muted">本组含预标辅助复核，指标仅供参考，不作为独立盲测通过凭据。</div>
 <div v-if="!prefilled" class="muted">每类提交即保存，整组完成后显示帧级对比。独立盲测单独验收，跨区加测用于检查长尾场景，训练补标不计入验收。</div>
 <div v-if="job?.metrics" class="table-wrap">
  <table class="data-table"><thead><tr><th>类别</th><th>粒度</th><th>原 P</th><th>新 P</th><th>原 R</th><th>新 R</th><th>结果</th></tr></thead>
  <tbody><tr v-for="m in job.metrics" :key="m.label+m.unit"><td>{{m.label}}</td><td>{{m.unit==="box"?"框级":"帧级"}}</td>
   <td>{{percent(m.baseline.p)}}</td><td>{{percent(m.candidate.p)}}</td><td>{{percent(m.baseline.r)}}</td><td>{{percent(m.candidate.r)}}</td><td>{{m.status}}</td></tr></tbody></table>
 </div>
</div>
<div class="panel form" v-else>
 <template v-if="!creating">
  <MiningControls class="object-controls" :title="imageMode?'以图搜图':'物体挖掘'" :start-label="extraGroups.length?'提交 '+(extraGroups.length+1)+' 个项目':imageMode?'开始搜图':'开始挖掘'"
   :disabled="busy||!samplingValid||!goalsValid||!goalKeys.length||(imageMode&&(!picture||similarity<.5||similarity>1))||(pathMode?!sourcePaths.length:!current||group==='legacy')"
   :advanced="advanced" :adjusted="incremental||!!taskName||!!extraGroups.length||separateGoals||(imageMode?expand||similarity!==.72:!reuseTags||!expand||confidence!==.35||!!(custom&&(condition||exclude)))"
   :tasks="taskCenter" :new-project="imageMode?undefined:openNewProject" :task-label="imageMode?'搜图任务':'物体挖掘任务'" @toggle="advanced=!advanced" @start="closePicker();action('search')">
   <select aria-label="数据来源" :disabled="busy" :value="pathMode?'path':'project'"
     @change="($event.target as HTMLSelectElement).value==='path'?beginPath():returnToProjects()">
    <option value="project">当前项目</option><option value="path">数据路径</option>
   </select>
   <MiningPaths v-if="pathMode" v-model="pathInput" :disabled="busy" aria-label="数据路径" placeholder="网盘或服务器目录，支持多条路径，每行一条"/>
   <select v-else class="source-project" aria-label="挖掘项目" v-model="group" :disabled="busy" @change="init">
    <option v-for="g in groups" :key="g.id" :value="g.id">{{g.name}}</option>
   </select>
   <select aria-label="路径抽帧策略" v-model="sampling">
    <option value="second">每秒 1 帧</option><option value="all">逐帧</option><option value="interval">自定义帧间隔</option>
   </select>
   <label v-if="sampling==='interval'">每 <input class="step" aria-label="抽帧间隔" type="number" v-model.number="stride" min="1" max="1000" required/> 帧取 1 帧</label>
   <div v-if="imageMode" class="object-entry reference-entry" @drop.prevent="pick($event.dataTransfer?.files[0])" @dragover.prevent>
    <input hidden type="file" accept="image/png,image/jpeg,image/webp" ref="input" aria-label="选择参考图" @change="pick(input?.files?.[0]);if(input)input.value=''"/>
    <button class="reference-button" type="button" :disabled="busy" @click="input?.click()">
     <b>{{picture?'更换参考图':'上传参考图'}}</b>
     <span class="muted">{{picture?(region?'已框选目标':'使用整图'):'拖入或 Ctrl + V 粘贴'}}</span>
    </button>
   </div>
   <div v-else class="object-entry">
    <button class="tsr-toggle" type="button" role="switch" :aria-checked="tsrSwitch" :disabled="busy" @click="toggleTsr">TSR 挖掘</button>
    <div v-if="tsrSwitch" class="tsr-active">34 类 + Other <small>{{tsrFloor(pathMode?sourcePaths:currentPaths,confidence,extraGroups.length>0)}}</small></div>
    <input class="target-field" v-model="typedTarget" maxlength="100" aria-label="目标物体" placeholder="想找什么物体？例如：减速带"/>
   <details ref="picker" class="object-picker" @keydown.esc="closePicker();picker?.querySelector('summary')?.focus()" @focusout="e=>{if(e.relatedTarget&&!picker?.contains(e.relatedTarget as Node))closePicker()}">
    <summary aria-label="选择常用物体">多选</summary>
    <div class="picker-panel">
     <div class="line"><b>指定物体</b><small class="muted">多选，匹配任一项</small>
      <button type="button" class="right picker-link" @click="labels=[];custom=false">清空</button></div>
     <div class="picker-options">
      <label v-for="k in options" :key="k"><input :disabled="trialChosen" type="checkbox" v-model="labels" :value="k" @change="custom=false"/>{{k}}</label>
     </div>
     <details v-if="trials.length"><summary>道路标线 · 试验复核</summary>
      <div class="picker-options"><label v-for="r in trials" :key="r.key" :title="r.rule"><input type="checkbox" v-model="labels" :value="r.name" :disabled="!!labels.length&&!trialChosen" @change="custom=false"/>{{r.name}}</label></div>
     </details>
     <div class="line">
      <button type="button" class="picker-link" @click="switchTarget()">{{custom?'返回常用物体':'自定义条件'}}</button>
      <button type="button" class="btn sm right" @click="closePicker">完成</button>
     </div>
    </div>
   </details>

   </div>
   <input v-if="!separateGoals" type="number" class="amount" v-model.number="amount" min="1" max="10000000"
    placeholder="目标张数" aria-label="目标张数" :title="imageMode?'留空遍历全部':'留空遍历全部，选多个物体时每类分别计数'"/>
  </MiningControls>
  <div v-if="imageMode&&picture" class="drop line" @drop.prevent="pick($event.dataTransfer?.files[0])" @dragover.prevent>
  <div class="pic">
   <img ref="preview" alt="参考图，可拖动框选目标" :src="picture" draggable="false" @pointerdown.prevent="begin" @pointermove="draw" @pointerup="origin=null" @pointercancel="origin=null"/>
   <i v-if="region" :style="{left:region[0]*100+'%',top:region[1]*100+'%',width:region[2]*100+'%',height:region[3]*100+'%'}"/>
  </div>
   <span class="muted">{{region?'仅搜索框选区域，拖动可重新框选':'拖动框选目标，或直接使用整图搜索'}}</span>
   <button v-if="region" class="btn secondary" type="button" @click="region=null">使用整图</button>
   <button type="button" class="picker-link right" @click="picture='';region=null;origin=null">移除参考图</button>
  </div>
  <small v-if="pathMode&&sourcePaths.length" class="muted">{{sourcePaths.length}} 个目录 · 共享目标 · {{imageMode?'':'排队执行 · '}} {{matchedPathGroup?'复用项目「'+matchedPathGroup.name+'」':'自动创建挖掘项目'}} · 候选单独保存，等待人工复核</small>
  <small v-if="amount!==''||separateGoals" class="muted">按去重图片计数，达到目标或遍历完即停。</small>
  <small v-if="custom&&(condition||exclude)" class="muted">自定义条件 {{condition}} {{exclude?'· 排除 '+exclude:''}}</small>
  <div v-if="advanced" class="object-options">
   <div class="line">
    <input maxlength="80" v-model="taskName" placeholder="任务名称（可选）" aria-label="任务名称"/>
    <label><input type="checkbox" role="switch" aria-label="增量遍历" v-model="incremental" :disabled="busy"/>增量遍历</label>
    <label v-if="!imageMode&&!custom"><input type="checkbox" v-model="reuseTags"/>复用已确认标签</label>
    <label v-if="!forkOnly&&!trialChosen"><input type="checkbox" v-model="expand"/>扩展召回</label>
    <label v-if="imageMode">{{expand?'主检相似度':'最低相似度'}} <input type="number" step=".01" min=".5" max="1" v-model.number="similarity"/></label>
    <label v-else>检测阈值 <input type="number" step=".05" min=".25" max=".95" v-model.number="confidence"/></label>
    <button v-if="!tsrSwitch&&!imageMode&&!trialChosen" class="picker-link" @click="switchTarget">{{custom?'返回常用物体':'添加自定义条件'}}</button>
   </div>
   <div v-if="custom" class="line">
    <input v-model.trim="condition" class="grow" maxlength="100" aria-label="目标状态或场景" placeholder="状态或场景，例如夜晚、雪天"/>
    <input v-model.trim="exclude" class="grow" maxlength="100" aria-label="排除条件" placeholder="排除条件（可选）"/>
   </div>
   <div v-if="goalKeys.length>1" class="line">
    <label><input v-model="useGoals" type="checkbox"/>各类分别设置张数</label>
    <template v-if="separateGoals">
     <label v-for="k in goalKeys" :key="k">{{k}} <input type="number" min="1" max="10000000" v-model.number="quantities[k]" :aria-label="k+'目标张数'"/> 张</label>
    </template>
   </div>
   <small class="muted">{{samplingHint}}。{{incremental?'同一条件下仅扫描新增或变化的帧。':''}}支持图片、VIN 和视频目录，不复制源文件。</small>
   <div class="line">
    <button v-if="imageMode" class="btn secondary" :disabled="busy" @click="openNewProject">新建项目</button>
    <template v-if="!pathMode&&current&&group!=='legacy'">
     <button class="btn secondary" :disabled="busy" @click="editGroup(true)">编辑项目</button>
     <button class="remove-project" :disabled="busy" @click="previewDelete">删除项目</button>
     <details v-if="groups.filter(g=>g.id!=='legacy').length>1">
      <summary>同时提交其他项目 {{extraGroups.length?'· 已选 '+extraGroups.length:''}}</summary>
      <div class="line"><label v-for="g in groups.filter(g=>g.id!==group&&g.id!=='legacy')" :key="g.id">
       <input type="checkbox" v-model="extraGroups" :disabled="busy" :value="g.id"/> {{g.name}}
      </label></div>
     </details>
    </template>
   </div>
   <div v-if="deleting" class="line delete-confirm" role="alert">
    删除「{{current?.name}}」及全部 {{deletionPreview?.count}} 个任务和任务结果？不可恢复。保留源文件、索引和缓存。
    <button class="btn secondary" @click="deleting=false">取消</button>
    <button class="btn confirm-remove" :disabled="busy" @click="deleteGroup">确认删除</button>
   </div>
   <div v-if="!pathMode" class="path muted">{{currentPaths.join(" · ")||current?.project}}</div>
  </div>
  <div v-if="!pathMode&&jobs.length" class="line task-history">
   <label>项目任务 · {{jobs.length}}
    <select aria-label="项目任务" :value="job?.id" :disabled="busy" @change="open(($event.target as HTMLSelectElement).value)">
     <option v-for="j in jobs" :key="j.id" :value="j.id">{{j.config.task_name||(imageMode?'以图搜图':j.config.labels.join(' / '))}} · {{statuses[j.state]}} · {{new Date(j.created*1000).toLocaleString()}}</option>
    </select>
   </label>
  </div>
 </template>
 <template v-else-if="creating">
  <div class="line"><strong>{{editing?'编辑挖掘项目':'新建挖掘项目'}}</strong></div>
  <div class="line">
   <input class="grow" v-model.trim="groupName" aria-label="挖掘项目名称" placeholder="挖掘项目名称" maxlength="80"/>
   <select v-model="source" aria-label="数据来源"><option value="directory">源数据路径</option><option value="project">数据仓库项目</option></select>
  </div>
  <template v-if="source==='directory'">
   <MiningPaths v-model="directory" aria-label="网盘或挂载目录" placeholder="粘贴网盘路径或服务器挂载目录，每行一个。"/>
   <small class="muted">共 {{directories.length}} 个目录 · 每行一个，自动去重。请勿同时添加父目录和子目录。</small>
  </template>
  <select v-else v-model="project" aria-label="数据仓库项目">
   <option value="">选择项目</option>
   <option v-if="project&&!projects.some(p=>p.name===project)" :value="project">{{project}}</option>
   <option v-for="p in projects" :key="p.name" :value="p.name">{{p.display_name||p.name}} · {{p.asset_count}} 帧</option>
  </select>
  <div class="line">
   <span class="muted">{{editing?'更改仅用于后续任务，历史任务保留原来源。':'源数据只读，项目仅保存来源配置。'}}</span>
   <div class="line right">
    <button class="btn secondary" :disabled="busy" @click="creating=false;error='';if(!groups.length)beginPath()">取消</button>
    <button class="btn primary" :disabled="busy||!groupName.trim()||!(source==='directory'?directories.length:project)" @click="createGroup">{{editing?'保存修改':'创建项目'}}</button>
   </div>
  </div>
 </template>
</div>
<p class="muted" v-if="submitted">{{submitted}}</p>
<p v-if="error" class="alert-box danger">{{error}}</p>
<template v-if="job && !creating && !pathMode">
 <template v-if="!reviewBatch">
 <div class="job-summary-card">
  <div class="job-summary-bar">
   <div class="job-summary-main">
    <strong class="job-title">{{job.config.task_name||(imageMode?'以图搜图':job.config.labels.join(' / '))}}</strong>
    <span class="job-badge" :class="job.state">{{job.stopping?'保存中':job.state==='paused'?'已暂停':statuses[job.state]}}</span>
    <span v-if="job.fine35" class="job-badge sem" :title="(job.fine35.version||'通用 35 类')+' · 候选 '+job.fine35.done+'/'+job.fine35.rows+' 张 · 细分 '+job.fine35.classified+'/'+job.fine35.boxes+' 框 · 修正 '+job.fine35.corrected+' 框'">35类 {{job.fine35.completed?'已完成':'分类中'}}</span>
    <span v-if="job.finish_reason" class="job-badge done">{{job.finish_reason==='unchanged'?'无新增':reasons[job.finish_reason]}}</span>
    <div class="job-kpis">
     <span class="job-kpi">已扫 <b>{{job.scanned}}</b><template v-if="job.config.source_files">/{{job.config.source_files}}</template></span>
     <span class="job-kpi">候选 <b>{{job.matched}}</b></span>
     <span class="job-kpi">已确认 <b>{{job.confirmed||0}}</b></span>
     <span v-if="job.excluded" class="job-kpi muted">排除 {{job.excluded}}</span>
     <span v-if="job.unreadable" class="job-kpi warn">不可读 {{job.unreadable}}</span>
     <span v-if="job.fine35" class="job-kpi">细分 <b>{{job.fine35.classified}}</b>/{{job.fine35.boxes}} 框</span>
     <span v-if="job.faces?.annotation" class="job-kpi">人工 <b>{{job.faces.annotation.done}}</b>/{{job.faces.annotation.total}}</span>
    </div>
   </div>
   <div class="job-summary-actions">
    <button v-if="job.faces?.annotation" class="btn sm primary" @click="quickReview=true">快速标注</button>
    <button v-if="job.state==='running'" class="btn sm secondary" :disabled="busy||job.stopping" @click="action('pause')">暂停</button>
    <button v-if="(job.resumable&&['paused','review','stopped','failed'].includes(job.state))||(job.state==='failed'&&job.checkpoint_scanned!=null)" class="btn sm primary" :disabled="busy" @click="action('resume')">{{job.state==='failed'?'断点继续':'继续扫描'}}</button>
    <button v-else-if="job.legacy_resume" class="btn sm primary" :disabled="busy" @click="action('continue_remaining')">续扫剩余</button>
    <button v-if="job.state==='paused'" class="btn sm secondary" :disabled="busy" @click="action('stop')">结束并复核</button>
    <router-link v-if="job.confirmed&&!job.config.validation_only&&!job.config.paint_trial" class="btn sm secondary" :to="{path:'/warehouse',query:{tab:'tags',deliveryJob:job.id}}">仓库查看</router-link>
    <a class="btn sm primary" v-if="['delivered','ready'].includes(job.state)" :href="base+'?id='+job.id+'&download=1'">下载 ({{job.delivered}})</a>
    <button class="btn sm secondary" type="button" @click="jobDetailsOpen=!jobDetailsOpen">{{jobDetailsOpen?'收起详情 ▴':'详情 ▾'}}</button>
   </div>
  </div>
  <small v-if="tsrStatus(job)">TSR 34 类 + Other · {{tsrStatus(job)}} · 非 34 类正面标牌及背面牌可转仿真池</small>
  <small v-if="job.cache_unavailable">缓存不可用，已转实时检测</small>
  <small v-else-if="job.cache_hits||job.cache_misses">检测缓存命中 {{job.cache_hits||0}} 帧 · 新推理 {{job.cache_misses||0}} 帧</small>
  <div v-if="jobDetailsOpen" class="job-summary-details">
   <div class="detail-row">
    <span class="detail-k">任务配置</span>
    <span class="detail-v">
     {{job.config.road_sampling?'高速 '+job.config.road_sampling.highway+' 抽 1 · 城区 '+job.config.road_sampling.urban+' 抽 1':job.config.per_second?'每秒 1 帧':job.config.stride===1?'逐帧检测':'1/'+job.config.stride}}
     <template v-if="job.config.source_format"> · {{job.config.source_format.replace('image','图片')}}{{job.config.selected_2m?' · 2M':''}} · {{job.config.source_files}} 个文件</template>
     <template v-if="job.config.target"> · 目标：{{job.config.target}} {{job.config.condition}}{{job.config.exclude?'（排除 '+job.config.exclude+'）':''}}</template>
     <template v-if="job.config.expand&&job.config.condition&&!job.config.feedback_counts"> · 扩展召回（冷启动）</template>
     <template v-if="quotaSummary"> · {{quotaSummary}}</template>
    </span>
   </div>
   <div v-if="job.candidate_counts&&Object.keys(job.label_counts||{}).length<=1" class="detail-row">
    <span class="detail-k">分类候选</span>
    <span class="detail-v"><span v-for="(n,k) in job.candidate_counts" :key="k">{{className(String(k))}} {{n}}{{job.config.goals?.[k]?' / '+job.config.goals[k]:''}} 张　</span></span>
   </div>
   <div v-if="job.fine35" class="detail-row">
    <span class="detail-k">35 类语义</span>
    <span class="detail-v">
     {{job.fine35.version||'通用 35 类'}} · 已发布候选 {{job.fine35.done}}/{{job.fine35.rows}} 张 · 已细分 {{job.fine35.classified}}/{{job.fine35.boxes}} 框 · 修正 {{job.fine35.corrected}} 框
     <template v-if="job.faces"> · 按框分流，背面仅用于仿真复核，非交通牌不入池</template>
    </span>
   </div>
   <div v-if="job.faces?.annotation" class="detail-row">
    <span class="detail-k">人员进度</span>
    <span class="detail-v">
     <span v-for="p in job.faces.annotation.people" :key="p.actor" style="margin-right:10px">{{p.actor}} {{p.count}} 框（待定 {{p.unsure}}）</span>
     <a :href="'/api/frame-screen?id='+job.id+'&sort=score_desc&tsr_labels=1'">导出人工标注 JSONL</a>
    </span>
   </div>
   <div v-if="job.fps||job.reused||job.rejected_repeat" class="detail-row">
    <span class="detail-k">检测详情</span>
    <span class="detail-v mono">
     <template v-if="job.fps">{{timingText(job,job.scanned,job.state==='running')}} {{job.config?.bump_router||''}}</template>
     <template v-if="job.reused||job.rejected_repeat"> · 复用 {{job.reused||0}} 帧 · 跳过推理 {{job.inference_skipped||0}} 帧 · 过滤驳回 {{job.rejected_repeat||0}} 个</template>
    </span>
   </div>
   <div v-if="job.config.incremental||job.config.feedback_counts||job.config.previous_job||job.config.paint_trial||(['running','failed'].includes(job.state)&&job.checkpoint_scanned!=null)" class="detail-row">
    <span class="detail-k">运行说明</span>
    <span class="detail-v">
     <template v-if="job.config.incremental">增量遍历 · 跳过 {{job.skipped_unchanged||0}} 帧 · </template>
     <template v-if="job.config.feedback_counts">反馈校准 确认 {{job.config.feedback_counts[0]}}/排除 {{job.config.feedback_counts[1]}} · </template>
     <template v-if="job.config.previous_job">原任务已扫 {{job.config.previous_scanned}} 帧 · </template>
     <template v-if="['running','failed'].includes(job.state)&&job.checkpoint_scanned!=null">断点保存至 {{job.checkpoint_scanned}} 帧 · </template>
     <template v-if="job.config.paint_trial">试验候选不可交付</template>
    </span>
   </div>
   <div v-if="(job.sign_back_pools||[]).length" class="detail-row">
    <span class="detail-k">背面仿真池</span>
    <span class="detail-v"><span v-for="pool in job.sign_back_pools" :key="pool.pool_id" style="margin-right:10px">{{pool.country}} · {{pool.frame_count}} 张 / {{pool.box_count}} 框</span></span>
   </div>
   <div class="detail-row">
    <span class="detail-k">来源目录</span>
    <span class="detail-v">
     <template v-if="paths(job.config).length">
      <div class="path" v-for="p in paths(job.config)" :key="p">{{p}}</div>
     </template>
     <template v-else>{{job.config.project}}</template>
    </span>
   </div>
   <div v-if="skippedVideos.count" class="detail-row">
    <span class="detail-k">不可读文件</span>
    <span class="detail-v">已跳过 {{skippedVideos.count}} 个：<span v-for="item in skippedVideos.examples" :key="item.path" class="path">{{item.path}}（{{item.reason}}）</span></span>
   </div>
  </div>
 </div>
 <div v-if="job.fine35?.errors" class="alert-box danger" style="margin:6px 0">{{job.fine35.errors}} 张细分类待重试</div>
 <p v-if="job.error" class="alert-box danger">{{job.error}}</p>
 <p v-if="job.state==='running'&&!job.rows?.length" class="muted">扫描中，首批候选发布后即可复核和导出。</p>
 <p v-if="job.state==='stopped'&&job.matched&&!job.rows" class="muted">扫描已停止，候选清单未保存。</p>
 <p v-if="job.state==='empty'&&job.finish_reason!=='unchanged'" class="muted">没有符合条件的图片</p>
 <div class="class-filter-panel" v-if="job.rows?.length||job.filter_label">
  <div class="line class-filter-bar">
   <MiningSort :model-value="resultOrder" :disabled="busy||!!targetPage" @update:model-value="sortResults"/>
   <span v-if="job.pending_clocks" class="muted">{{job.pending_clocks}} 个录像暂按分段和帧号排序</span>
   <template v-if="!imageMode&&allLabelEntries.length>1">
    <button class="btn sm" :class="{secondary:job.filter_label}" :disabled="busy" @click="open(job.id,1,-1,'')">{{job.faces?'正面候选':'全部'}} · {{job.faces?.counts[''].frames??job.published??job.matched}}</button>
    <template v-if="job.faces">
     <button v-for="group in ['Other·背面','待核实','非交通牌']" :key="group" class="btn sm" :class="{secondary:job.filter_label!==group}"
       :disabled="busy||!!targetPage||!job.faces.counts[group].frames" @click="open(job.id,1,-1,group)">{{group==='Other·背面'?'Other · 背面仿真':group}} · {{job.faces.counts[group].frames}}</button>
    </template>
    <input v-if="allLabelEntries.length>6&&!job.faces?.section" class="class-search" v-model.trim="labelFilterQuery" placeholder="搜类别…" aria-label="筛选类别"/>
    <label v-if="allLabelEntries.length>6&&!job.faces?.section" class="class-nonzero"><input type="checkbox" v-model="labelOnlyNonZero"/> 仅看有图</label>
    <span class="muted class-meta" v-if="allLabelEntries.length>6&&!job.faces?.section">共 {{allLabelEntries.length}} 类<template v-if="job.filter_label"> · 当前：<b>{{className(job.filter_label)}}</b></template></span>
    <button v-if="filteredLabelEntries.length>10&&!labelFilterQuery&&!job.faces?.section" class="btn sm secondary right" @click="labelsExpanded=!labelsExpanded">{{labelsExpanded?'收起类别 ▴':'展开全部 '+filteredLabelEntries.length+' 类 ▾'}}</button>
   </template>
  </div>
  <div v-if="!imageMode&&allLabelEntries.length>1&&!job.faces?.section" class="class-filter-grid">
   <button v-for="[label,num] in visibleLabelEntries" :key="label"
    class="class-pill"
    :class="{active:job.filter_label===label, other:['OTHER','Other'].includes(label), met:job.config.goals?.[label]&&num>=job.config.goals[label]}"
    :disabled="busy||!num"
    :title="label+'：'+num+(job.config.goals?.[label]?' / '+job.config.goals[label]:'')+' 张'"
    @click="open(job.id,1,-1,label)">
    <span class="class-name">{{className(label)}}</span>
    <span class="class-cnt">{{num}}<template v-if="job.config.goals?.[label]">/{{job.config.goals[label]}}</template></span>
   </button>
  </div>
 </div>
 <div class="line" v-if="!canSelect && job.fine35 && ['review','ready','delivered'].includes(job.state)">
  <button type="button" class="btn secondary" :disabled="busy" @click="exportSimPool">Other + 背面转仿真池</button>
  <small class="muted">仅仿真复核 · 非 34 类正面标牌和背面牌按框入池，不作交付</small>
  <span v-if="simPoolResult?.source_job===job.id">{{simPoolResult.count}} 张 · {{simPoolResult.boxes}} 框 · {{simPoolResult.pool_id}}</span>
 </div>
 <div class="review-tools" v-if="canSelect">
  <div class="line">
   <button class="btn" :disabled="busy||!!targetPage" @click="idx=Math.max(0,job.rows.findIndex((r:any)=>canLearn?!reviewed(r):!r.decision&&!chosen.has(r.sha256)))">人工复核</button>
   <button class="btn secondary" :disabled="busy||!!targetPage||!selectable.length" @click="selectPage">{{pageChecked?'取消本页':'选本页'}}</button>
   <button class="btn secondary" :disabled="busy||!!targetPage" @click="selectAll()">全选{{job.filter_label?'当前类别':''}}</button>
   <button class="btn secondary" v-if="chosen.size" :disabled="busy" @click="chosen.clear()">取消选择</button>
   <span aria-live="polite">已选 {{chosen.size}} / {{count}} 张</span>
   <button class="btn secondary right" :disabled="busy||!chosen.size||!!targetPage" @click="exportSelected(false)">导出所选</button>
   <button v-if="job.fine35 || job.config.policy==='sk-tsr-v3'" class="btn secondary" :disabled="busy||!!targetPage" @click="exportSimPool" title="按框提取非 34 类正面标牌和背面牌，混合帧保留业务标牌">Other + 背面转仿真池</button>
   <button class="btn secondary" :disabled="busy||!chosen.size||!!targetPage" @click="shareExportOpen=!shareExportOpen">导出到网盘</button>
   <button v-if="['running','paused','review','failed','stopped'].includes(job.state)" class="btn" :disabled="busy||!chosen.size||!!targetPage" @click="exportSelected(true)">确认交付并导出</button>
   <details class="review-more">
    <summary>更多</summary>
    <div>
     <button :disabled="busy||!job.confirmed" @click="selectAll(true)">选中已确认</button>
     <button v-if="!locked" :disabled="busy||!!targetPage||!pending.length" @click="action('approve_page',{pending})">仅确认本页待定项</button>
     <button v-if="!locked" :disabled="busy||!job.confirmed" @click="batchExport">锁定并打包已确认</button>
     <a v-if="downloadLink" :href="downloadLink">重新下载本次选择</a>
    </div>
   </details>
  </div>
  <div v-if="shareExportOpen" class="line" style="margin-top:8px;padding-top:8px;border-top:1px solid var(--border-subtle);flex-wrap:wrap">
   <input class="grow" v-model.trim="shareExportDir" aria-label="目标网盘路径" placeholder="粘贴网盘路径，如 \\192.168.20.206\Data_Platform\... 或 \\192.168.20.206\to_label_new\..."/>
   <button class="btn sm secondary" type="button" @click="shareExportDir='\\\\192.168.20.206\\Data_Platform\\'">Data_Platform</button>
   <button class="btn sm secondary" type="button" @click="shareExportDir='\\\\192.168.20.206\\to_label_new\\'">to_label_new</button>
   <button class="btn sm secondary" type="button" @click="shareExportDir='\\\\192.168.20.206\\done_data_new\\'">done_data_new</button>
   <label style="display:inline-flex;align-items:center;gap:4px"><input type="checkbox" v-model="shareExportConfirm"/>同时确认交付</label>
   <button class="btn sm" :disabled="busy||!chosen.size||!shareExportDir.trim()" @click="exportToShare">{{busy?'导出中…':'开始导出 ('+chosen.size+' 张)'}}</button>
  </div>
  <div v-if="simPoolResult?.source_job===job.id" class="review-note" style="margin-top:6px">
   已转入仿真底图池 <b>{{simPoolResult.pool_id}}</b>（共 <b>{{simPoolResult.count}}</b> 张，{{simPoolResult.boxes}} 框）
  </div>
  <div v-if="shareExportResult" class="review-note" style="margin-top:6px">
   已导出 <b>{{shareExportResult.count}}</b> 张到网盘：<span class="mono">{{shareExportResult.unc_path}}</span>
   <button class="btn sm secondary" style="margin-left:8px" @click="copy(shareExportResult.unc_path)">复制路径</button>
  </div>
  <details v-if="canLearn" class="review-note" aria-live="polite"><summary>学习记录</summary>
   <template v-if="reviewStats">已复核 {{reviewStats.reviewed}} 张 · {{reviewStats.labels}} 条整帧标注 · 影子训练已收录 {{reviewStats.included??'待查询'}} 条 · {{reviewStats.online?'每分钟检查更新':'学习服务状态待核对'}}</template>
   <template v-else>按类别复核整帧后进入学习流程</template>。交付选择不参与训练。
  </details>
 </div>
 </template>
 <div class="grid" v-if="job.rows">
  <article v-for="(r,i) in job.rows" :key="r.sha256" :class="[r.decision,{picked:chosen.has(r.sha256)}]">
   <label class="select-frame" v-if="canSelect"><input type="checkbox" v-model="chosen" :value="r.sha256" :disabled="busy||!!targetPage||r.decision==='no'" :aria-label="'选择第 '+((page-1)*15+i+1)+' 张'"/></label>
   <button class="photo" :disabled="!!targetPage" @click="failed.has(url(r,true))?retry(url(r,true)):idx=i">
    <span v-if="images.has(url(r,true))" class="pic"><img :src="images.get(url(r,true))" decoding="async"/><i v-for="(h,k) in r.hits" :key="k" :class="hitColorClass(h)" :style="prefilled?{...box(r,h),borderColor:colors[h.label],borderStyle:h.label==='减速带'?'dashed':'solid'}:box(r,h)"/></span>
    <span v-else class="muted">{{failed.has(url(r,true))?'加载失败，点击重试':'加载中…'}}</span>
   </button>
   <div v-if="reviewBatch" class="line">{{prefilled?predictionTitle(r):r.path}} · {{r.marked===3?"已复核":r.marked?r.marked+" / 3 类":"待复核"}}</div>
   <template v-else>
   <div class="line">
    <b>{{imageMode?'相似度':className(job.filter_label)||hitNames(r)}} {{r.display_score==null?'—':(100*r.display_score).toFixed(1)+(job.config.target||(!imageMode&&r.hits.find((h:any)=>!job.filter_label||h.label===job.filter_label)?.region)?' 分':'%')}}</b>
    <span v-if="r.hits.some((h:any)=>h.tsr_track?.best && h.tsr_track.count>1 && (!job.filter_label||h.label===job.filter_label))" title="同一标牌在相邻帧中的推荐画面，仍需人工确认">跨帧优选</span>
    <span v-if="needsSignCheck(r)">待逐框复核</span>
    <span v-else-if="r.review_kind&&r.review_kind!=='普通候选'" :class="{muted:r.review_kind!=='优先复核'}">{{r.review_kind}}</span>
    <span v-if="r.decision">{{r.decision==='yes'?'已确认':'已排除'}}</span>
   </div>
   <div v-if="canLearn&&reviewed(r)" class="review-note">{{reviewed(r)}}</div>
   <div v-if="r.capture_time && r.capture_time !== r.path.split('/').pop()" class="review-note" style="overflow-wrap:anywhere">{{r.capture_time}}</div>
   <div class="file muted" :title="r.path">{{r.path.split('/').pop()}}</div>
   <div class="line" v-if="!locked&&!job.config.paint_trial"><button class="btn sm" :disabled="busy||!!targetPage" @click="needsSignCheck(r)?idx=i:decide(r,'yes')">{{needsSignCheck(r)?'逐框复核':r.decision==='yes'?'撤销确认':'确认交付'}}</button><button class="btn sm secondary" :disabled="busy||!!targetPage" @click="decide(r,'no')">{{r.decision==='no'?'撤销排除':'排除'}}</button></div>
   </template>
  </article>
 </div>
 <div v-if="pages>1&&job.rows" class="line pager pagebar">
  <button class="btn secondary" :disabled="shownPage===1||busy" @click="open(job.id,shownPage-1)">上一页</button>
  <span aria-live="polite">{{shownPage}} / {{pages}}{{targetPage?' …':''}}</span>
  <button class="btn secondary" :disabled="shownPage>=pages||busy" @click="open(job.id,shownPage+1)">下一页</button>
 </div>
 <div class="viewer" v-if="selected" :class="{reviewing:canLearn||reviewBatch}" @click.self="closeViewer()">
  <div class="line">
   <b>第 {{(page-1)*15+idx+1}} / {{count}} 张</b>
   <span v-if="selected.capture_time" class="muted">{{selected.capture_time}}</span>
   <label v-if="!reviewBatch" class="box-toggle" title="按 B 显示或隐藏框和编号"><input type="checkbox" v-model="showBoxes" aria-keyshortcuts="B"/>检测框 <kbd>B</kbd></label>
   <template v-if="prefilled">
    <span v-for="c in boxClasses" :key="c" :style="{color:colors[c]}">{{c}} {{selected.predictions[c].length}} 框</span>
    <span>{{splitNames[selected.batch]}}</span>
    <button class="btn" v-if="selected.marked<3&&!editingBoxes" :disabled="busy||!!targetPage||!images.has(url(selected))||dirtyDraft()" @click="saveBoxes('accept_frame')">{{selected.marked?'确认其余类别':'确认整图正确'}}</button>
   </template>
   <button v-if="reviewBatch" class="btn secondary" :disabled="busy" @click="if(canLeave()){editingBoxes=!editingBoxes;loadBoxes()}">{{editingBoxes?'返回帧复核':'调整框（可选）'}}</button>
   <div class="box-legend" v-if="showBoxes&&!reviewBatch">
    <span v-for="(h,i) in selected.hits" :key="i"><b :class="hitColorClass(h)">框 {{Number(i)+1}}</b> {{hitName(h)}} <template v-if="h.human_answer">· 人工复核 </template><template v-else-if="h.fine_name&&!job.faces?.section">· 分类 {{(100*h.fine_score).toFixed(1)}}%{{h.fine_score<.7?' 待复核':''}}{{h.detector_box?' · 修正框':''}} · 检测 </template>{{(100*h.score).toFixed(1)}}{{job.config.target||(!imageMode&&h.region)?' 分':'%'}}</span>
   </div>
   <button class="btn secondary right" @click="closeViewer()">关闭</button>
  </div>
  <p v-if="error" class="alert-box danger">{{error}}</p>
  <div v-if="!reviewBatch" class="muted box-help">{{showBoxes?'图中编号对应上方同号框，分数越高表示匹配度越高。':'原图 · 按 B 显示检测框'}}<template v-if="showBoxes&&selected.hits.some((h:any)=>h.region)">黄色虚线仅表示检索区域。</template></div>
  <div v-if="job.config.target && !job.fine35 && !gradedSigns(selected) && !selected.hits[0].region" class="muted">{{selected.hits[0].priority?'优先复核':'补充复核'}} · 检测 {{selected.hits[0].detection}} · 局部 {{selected.hits[0].visual_support}} · 周边 {{selected.hits[0].context_support}}</div>
  <div v-if="reviewBatch&&!editingBoxes" class="review-votes line">
   <div class="line" v-for="c in boxClasses" :key="c">
    <b>{{c}}</b>
    <button v-for="yes in [true,false]" :key="String(yes)" class="btn sm" :class="{secondary:selected.box_feedback[c]?.present!==yes}"
      :disabled="busy||!!targetPage||!images.has(url(selected))"
      @click="saveBoxes(selected.box_feedback[c]?.present===yes?'withdraw':yes?'with_target':'without_target',c)">
      {{yes?'有':'无'}}{{selected.box_feedback[c]?.present===yes?' ✓':''}}
    </button>
   </div>
   <button v-if="!selected.marked&&!prefilled" class="btn secondary" :disabled="busy||!images.has(url(selected))" @click="saveBoxes('all_absent')">三类均无</button>
   <span class="muted">按整帧判断，框仅辅助定位。再点可撤销。</span>
  </div>
  <div v-if="reviewBatch&&editingBoxes" class="line">
   <button v-for="c in boxClasses" :key="c" class="btn sm" :class="{secondary:c!==boxLabel}" :disabled="busy" @click="canLeave()&&(boxLabel=c)">
    {{c}} {{selected.box_feedback[c]?.boxes==null?(prefilled?'预标 '+selected.predictions[c].length:'待标'):selected.box_feedback[c].boxes.length+' 框 ✓'}}
   </button>
   <button class="btn sm secondary" :disabled="!draftBoxes.length||busy" @click="draftBoxes.pop()">撤回一框</button>
   <button v-if="prefilled&&draftBoxes.length" class="btn sm secondary" :disabled="busy" @click="draftBoxes=[]">清空本类</button>
   <button class="btn sm" :disabled="!draftBoxes.length||busy||!images.has(url(selected))" @click="saveBoxes('save')">确认已标全 · {{draftBoxes.length}}</button>
   <button class="btn sm secondary" :disabled="busy||!!draftBoxes.length||!images.has(url(selected))" @click="saveBoxes('absent')">全图无此类</button>
   <button v-if="!prefilled&&!selected.marked&&!draftBoxes.length" class="btn sm secondary" :disabled="busy||!images.has(url(selected))" @click="saveBoxes('all_absent')">三类均无</button>
   <button v-if="selected.box_feedback[boxLabel]?.boxes!=null" class="btn sm secondary" :disabled="busy" @click="saveBoxes('withdraw')">撤销标注</button>
   <button v-if="prefilled" v-for="(_,i) in draftBoxes" :key="'delete'+i" class="btn sm secondary" :disabled="busy" @click="draftBoxes.splice(i,1)">删除框 {{i+1}}</button>
   <span>{{editingBoxes?'拖动画框 · 滚轮放大':'拖动平移 · 滚轮放大'}}</span>
  </div>
  <div v-if="!locked&&!imageMode&&!job.config.validation_only&&!job.config.paint_trial" class="line">
    <button class="btn sm secondary" @click="editingBoxes=!editingBoxes;loadBoxes()">{{editingBoxes?'取消编辑':'精确框标注'}}</button>
    <template v-if="editingBoxes">
      <select v-model="boxLabel" aria-label="标注类别"><option v-for="c in boxClasses" :key="c">{{c}}</option></select>
      <span>拖框标全该类所有实例 · {{draftBoxes.length}} 个</span>
      <button class="btn sm secondary" :disabled="!draftBoxes.length||busy" @click="draftBoxes.pop()">撤回一框</button>
      <button class="btn sm" :disabled="!draftBoxes.length||busy||!images.has(url(selected))" @click="saveBoxes('save')">确认已标全</button>
      <button class="btn sm secondary" :disabled="busy||!!draftBoxes.length||!images.has(url(selected))" @click="saveBoxes('absent')">确认全图无此类</button>
      <button v-if="selected.box_feedback?.[boxLabel]?.boxes" class="btn sm secondary" :disabled="busy" @click="saveBoxes('withdraw')">撤销标注</button>
    </template>
  </div>
  <div class="viewport" ref="viewport" :class="{magnified:scale>1}" :style="editingBoxes?{cursor:'crosshair'}:{}" @wheel.prevent="zoom($event.deltaY<0?1.2:1/1.2,$event)" @dblclick="scale>1?resetZoom():zoom(2,$event)" @pointerdown="grab" @pointermove="slide" @pointerup="finishBox" @lostpointercapture="drag=undefined;anchor=undefined;drawing=null">
   <div v-if="images.has(url(selected))||images.has(url(selected,true))" class="pic" ref="canvas" :key="selected.sha256"
    :style="{width:'min(100%, '+(((canLearn||reviewBatch)?54:62)*selected.width/selected.height)+'vh)',aspectRatio:selected.width+'/'+selected.height,transform:'translate('+dx+'px,'+dy+'px) scale('+scale+')'}">
    <img draggable="false" :src="images.get(url(selected))||images.get(url(selected,true))"/>
    <template v-if="editingBoxes">
     <i v-for="(r,i) in (drawing?[...draftBoxes,drawing]:draftBoxes)" :key="i"
       :style="{left:r[0]*100+'%',top:r[1]*100+'%',width:(r[2]-r[0])*100+'%',height:(r[3]-r[1])*100+'%',border:'2px solid #4ade80'}"><b>{{i+1}}</b></i>
    </template>
    <template v-else-if="prefilled">
     <i v-for="(h,i) in selected.hits" :key="i" :style="{...box(selected,h),borderColor:colors[h.label],borderWidth:2/scale+'px',borderStyle:h.label==='减速带'?'dashed':'solid'}"/>
    </template>
    <template v-else-if="showBoxes&&!reviewBatch">
     <i v-for="(h,i) in selected.hits" :key="i" :class="hitColorClass(h)" :style="{...box(selected,h),borderWidth:2/scale+'px'}"><b :style="{transform:'scale('+1/scale+')'}">{{Number(i)+1}}</b></i>
    </template>
   </div>
   <span v-else>加载中…</span>
  </div>
  <div v-if="canLearn" class="review-votes line">
   <b>整帧复核</b>
   <div class="line" v-for="category in job.config.labels" :key="category">
    {{category}}
    <button v-for="v in ['yes','no']" :key="v" class="btn sm"
     :class="{secondary:selected.learning?.[category]?.answer!==v}"
     :aria-pressed="selected.learning?.[category]?.answer===v"
     :disabled="busy||!!targetPage||!images.has(url(selected))"
     @click="reviewFrame(category,v)">{{v==='yes'?'有':'无'}}{{selected.learning?.[category]?.answer===v?' ✓':''}}</button>
   </div>
   <span class="muted">不确定可留空，再点撤销</span>
  </div>
  <div class="hit-actions" v-if="!locked&&!imageMode&&(!job.config.target||gradedSigns(selected))">
   <div v-for="(h,i) in selected.hits" :key="i" class="line">
    <b>框 {{Number(i)+1}} {{hitName(h)}}</b>
    <span v-if="h.decision==='review'">{{h.review==='yes'?'人工已确认':h.review==='no'?'已驳回':'待核实正面'}}</span>
    <span v-else-if="h.decision==='front'">{{h.needs_review?'正面 · 类别待核实':'正面'}}</span>
    <span v-if="h.detail">远距补检</span>
    <span v-if="h.country">{{h.country}} · {{h.manual_label||h.fine_code}} · 模型 {{Math.round(h.fine_score*100)}}%</span>
    <span v-if="h.manual_reclassified">人工改类 · 原 {{h.prediction?.label}}</span>
    <select v-if="!job.config.target&&(job.config.labels||[]).length>1" :value="h.label" aria-label="改类" :disabled="busy||!!targetPage" @change="reclassifyHit(Number(i),($event.target as HTMLSelectElement).value)" style="height:28px;font-size:12px">
     <option v-for="lbl in job.config.labels" :key="lbl" :value="lbl">改类 → {{lbl}}</option>
    </select>
    <router-link v-if="h.review==='yes' && h.decision!=='review' && recipe(h)" class="btn sm secondary" :to="previewRoute(h)">用此类型仿真</router-link>
    <button class="btn sm" :class="{secondary:h.review!=='yes'}" :disabled="busy||!!targetPage||!images.has(url(selected))" @click="tagHit(h,Number(i),'yes')">{{h.review==='yes'?'撤销标签':'确认标签'}}</button>
    <button class="btn sm" :class="{secondary:h.review!=='no'}" :disabled="busy||!!targetPage||!images.has(url(selected))" @click="tagHit(h,Number(i),'no')">{{h.review==='no'?'撤销驳回':'驳回目标'}}</button>
   </div>
  </div>
  <div class="line" v-if="!locked">
   <template v-for="t in selected.manual_tags" :key="t.label">
    <button class="btn sm secondary" :disabled="busy||!!targetPage||!images.has(url(selected))" @click="manualTag(t)" title="撤销">{{t.label}} ×</button>
    <router-link v-if="recipe(t)" class="btn sm secondary" :to="previewRoute(t)">预览{{t.label}}</router-link>
   </template>
   <select v-if="paint.length" v-model="newTag" aria-label="追加道路标线" :disabled="busy||!!targetPage||!images.has(url(selected))" @change="if(newTag){manualTag(null,newTag);newTag=''}">
    <option value="">＋ 标线标签</option><option v-for="r in paint" :value="r.name" :key="r.key" :title="r.rule">{{r.name}}</option>
   </select>
   <button class="btn sm secondary" :disabled="busy||!!targetPage||!images.has(url(selected))" @click="manualTag()">＋ 帧标签</button>
  </div>
  <div v-if="!reviewBatch" class="line"><span class="path">{{selected.path}}</span><button class="btn sm secondary" @click="copy(selected.path)">复制源路径</button>{{notice}}</div>
  <div class="line pager"><label v-if="canSelect"><input type="checkbox" v-model="chosen" :value="selected.sha256" :disabled="busy||selected.decision==='no'"/> 选中此图</label><button class="btn secondary" :disabled="busy||!!targetPage||(page===1&&idx===0)" @click="move(-1)">← 上一张</button>
   <button class="btn secondary" aria-label="缩小" :disabled="scale<=1" @click="zoom(0.8)">−</button>
   <button class="btn secondary" title="点击复位 · 滚轮缩放，放大后拖动" @click="resetZoom">{{Math.round(scale*100)}}%</button>
   <button class="btn secondary" aria-label="放大" :disabled="scale>=8" @click="zoom(1.25)">＋</button>
   <button v-if="failed.has(url(selected))" class="btn secondary" @click="retry(url(selected))">重试原图</button>
   <span v-else-if="!images.has(url(selected))" class="muted">原图加载中</span>
   <template v-if="!locked&&!job.config.paint_trial"><button class="btn" :disabled="busy||!!targetPage||needsSignCheck(selected)||!images.has(url(selected))" @click="decide(selected,'yes')">{{selected.decision==='yes'?'撤销确认':'确认交付'}}</button><button class="btn secondary" :disabled="busy||!!targetPage||!images.has(url(selected))" @click="decide(selected,'no')">{{selected.decision==='no'?'撤销排除':'排除'}}</button></template>
   <button class="btn secondary" :disabled="busy||!!targetPage||(page===pages&&idx===job.rows.length-1)" @click="move(1)">下一张 →</button></div>
 </div>
</template>
</section>
</template>
<style scoped>
.activeSplit{outline:1px solid #65afff;color:#a8d6ff}
.review-tools{display:grid;gap:8px;padding:12px;border:1px solid var(--border);border-radius:8px;background:var(--panel)}
.review-tools .btn{font-size:14px;height:32px}
.review-note{font-size:13px;line-height:1.6;color:#9fb9cf}
.review-more{position:relative}
.review-more summary{cursor:pointer}
.review-more>div{position:absolute;z-index:15;right:0;top:calc(100% + 8px);background:#192434;padding:6px;border:1px solid var(--border);border-radius:8px;display:grid;width:190px}
.review-more button,.review-more a{padding:9px;background:transparent;border:none;text-align:left;color:inherit;font:inherit;cursor:pointer}
.review-more button:disabled{opacity:.45}
.review-more button:hover{background:#ffffff12}
.grid article{position:relative}
.grid article.picked{outline:2px solid #50aaff}
.select-frame{position:absolute;z-index:3;left:6px;top:6px;display:grid;place-items:center;padding:4px;background:#111d2ad9;cursor:pointer;border-radius:5px}
.select-frame input{margin:0;cursor:pointer}
.viewer.reviewing{justify-content:safe center;gap:8px}
.viewer.reviewing .viewport{height:54vh}
.viewer.reviewing .viewport img{max-height:54vh}
.viewer.reviewing .viewport .pic{max-width:100%;max-height:54vh}
.review-votes{background:#162539;padding:8px;border-radius:8px}
.review-votes>div{gap:5px}

.object-controls .source-project{flex:1 1 205px;min-width:0;max-width:100%}
.object-controls select,.object-controls input{height:36px}
.object-controls .amount{width:112px}
.object-controls .step{width:66px}
.object-entry{display:flex;align-items:center;min-width:0;flex:1.35 1 230px}
.reference-button{width:100%;min-height:36px;padding:6px 10px;border:1px dashed #507da5;border-radius:7px;color:#9bcfff;background:#4087cb10;display:flex;align-items:center;justify-content:center;flex-wrap:wrap;gap:4px 10px;font:inherit;cursor:pointer}
.reference-button:hover,.reference-button:focus-visible{background:#4087cb25;border-color:#8acbff}
.reference-button .muted{font-size:12px}
.object-entry .target-field{flex:1;min-width:0;border-radius:7px 0 0 7px}
.object-entry .object-picker>summary{min-width:0;height:36px;box-sizing:border-box;gap:6px;border-radius:0 7px 7px 0}
.object-entry .picker-panel{left:auto;right:0}
.object-options{background:#7995b010;border-radius:8px;padding:12px;display:grid;gap:10px}
@media(max-width:720px){.object-entry,.object-controls .source-project{flex-basis:100%}}

.project-select,.increment-switch{display:inline-flex;align-items:center;gap:10px;font-weight:600;min-width:0}
.project-select select{width:clamp(160px,19vw,310px);min-width:0}
.project-bar{row-gap:12px}
.project-bar button,.project-bar a{white-space:nowrap}
.remove-project{border:0;background:none;color:#ff9797;padding:7px;cursor:pointer}
.delete-confirm{padding:12px;background:#432127;border-radius:7px;color:#ffd3d3}
.confirm-remove{background:#b93844;color:white}
.source-list{display:grid;grid-template-columns:auto minmax(0,1fr) auto;align-items:start;gap:12px;background:#101822;padding:10px 12px;border-radius:7px}
.source-count{font-size:12px;color:#8ec2ff;background:#1c3351;padding:4px 8px;border-radius:5px}
.source-items{min-width:0;max-height:190px;overflow-y:auto}
.source-item{font:13px/25px monospace;color:#bdcce0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;user-select:text}
.source-item.expanded{white-space:normal;overflow-wrap:anywhere}
.task-line{padding-top:14px;border-top:1px solid var(--border)}
.task-history label{display:flex;align-items:center;gap:12px;max-width:100%;min-width:0;white-space:nowrap;color:#bdcce0}
.task-history select{min-width:0;text-overflow:ellipsis}
.task-line summary,.task-sources summary,.increment-switch{cursor:pointer}
.task-sources div{padding:5px 0}
.screen .increment-switch input[type=checkbox]{appearance:none;cursor:pointer;width:36px;height:20px;border:0;border-radius:20px;padding:3px;margin:0;background:#526077}
.increment-switch input::after{display:block;content:"";width:14px;height:14px;border-radius:50%;background:white;transition:transform .15s}
.screen .increment-switch input[type=checkbox]:checked{background:#327cf5}
.increment-switch input:checked::after{transform:translateX(16px)}
@media(max-width:680px){.project-select{width:100%}.project-select select{flex:1}.project-bar .right{margin-left:0}.source-list{gap:6px;padding:8px}.source-items{grid-column:1/-1;grid-row:2}.source-list button{grid-column:3}}
.pagebar{position:sticky;bottom:0;background:#101923;padding:8px;z-index:2}
.pagebar span{min-width:10ch;text-align:center;font-variant-numeric:tabular-nums}
.viewport{width:100%;height:62vh;flex:none;display:flex;align-items:center;justify-content:center;overflow:hidden;touch-action:none;user-select:none;cursor:zoom-in;background:#060a10}
.viewport.magnified{cursor:grab}
.viewport.magnified:active{cursor:grabbing}
.viewport .pic img{width:100%;height:100%;pointer-events:none}
.viewport .pic i b{display:inline-block;transform-origin:top left}
.box-toggle{display:inline-flex;align-items:center;gap:6px;cursor:pointer;white-space:nowrap}
.box-toggle input{accent-color:#3481ff}
.box-toggle kbd{font:12px monospace;border:1px solid var(--border);border-radius:4px;padding:1px 5px}
.box-legend{display:flex;gap:14px;flex:1 1 140px;overflow-x:auto;white-space:nowrap;align-items:center;min-width:0;padding:5px 0}
.box-legend b{color:#32e5b4}.box-legend b.region{color:#ffd072}.box-legend b.peer-box{color:#fbbf24}.box-legend b.other-box{color:#94a3b8}
.viewport .pic i.region b{background:#49320c;color:#ffe0a0}
.viewport .pic i.peer-box b{background:#4a3006;color:#fde68a}
.viewport .pic i.other-box b{background:#334155;color:#e2e8f0}
.box-help{font-size:12px}
.object-picker{position:relative}
.object-picker summary{display:flex;align-items:center;gap:15px;justify-content:space-between;cursor:pointer;background:#0d141e;border:1px solid var(--border);border-radius:7px;padding:0 12px;min-width:155px;height:34px}
.object-picker summary::after{content:"▾";color:#9bb0c7}
.object-picker[open] summary{border-color:#408af5}
.picker-panel{position:absolute;top:calc(100% + 5px);left:0;z-index:40;background:#182330;border:1px solid #364a64;box-shadow:0 12px 30px #0006;border-radius:9px;padding:14px;width:min(340px,calc(100vw - 80px))}
.picker-options{display:grid;grid-template-columns:repeat(2,1fr);gap:2px;padding:10px 0;margin-bottom:10px;border-bottom:1px solid var(--border)}
.picker-options label{display:flex;align-items:center;gap:8px;cursor:pointer;padding:6px;border-radius:5px}
.picker-options label:hover{background:#233654}
.picker-link{border:0;background:none;color:#8bbdff;cursor:pointer;padding:4px}

.screen,.form{display:grid;gap:14px;min-width:0}.form{padding:16px}.line{display:flex;align-items:center;gap:10px;flex-wrap:wrap;min-width:0}.grow{flex:1;min-width:220px}.right{margin-left:auto}.screen input,.screen select{height:34px;border:1px solid var(--border);border-radius:7px;color:inherit;background:#0d141e;padding:0 10px;max-width:100%}.screen input[type=number]{width:86px}.drop{border:1px dashed #415878;border-radius:8px;padding:12px}.pic{display:inline-block;position:relative;line-height:0;max-width:100%}.pic img{display:block;max-width:100%}.pic i{position:absolute;box-sizing:border-box;border:2px solid #32e5b4;pointer-events:none}.drop img{max-height:230px;touch-action:none;cursor:crosshair}.grid{display:grid;gap:12px;grid-template-columns:repeat(5,minmax(0,1fr))}.grid article{min-width:0;background:#151f2b;border-radius:10px;border:1px solid var(--border);overflow:hidden;padding-bottom:10px}.grid article.yes{border-color:#22be93}.grid article.no{opacity:.6}.grid article>div{margin:8px 10px 0}.photo{width:100%;background:#080d14;display:flex;justify-content:center;align-items:center;height:168px;border:0;padding:0;cursor:zoom-in}.photo img{max-height:168px}.file{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:12px}.pager{justify-content:center}.path{overflow-wrap:anywhere;user-select:text}.viewer{position:fixed;inset:0;z-index:9999;display:flex;flex-direction:column;justify-content:center;align-items:center;gap:12px;background:#0a1019fa;padding:20px}.viewer>.line{width:100%}.viewer img{max-height:62vh}.viewer{overflow:auto}.viewer i b{background:#072c2b;color:white;font:12px/18px monospace;padding:2px 5px}.hit-actions{display:flex;flex-wrap:wrap;gap:12px;max-height:14vh;overflow:auto;flex:none}.viewer .pic{flex:none}.viewer .path{max-width:80%}@media(max-width:1200px){.grid{grid-template-columns:repeat(3,minmax(0,1fr))}}@media(max-width:700px){.grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
.screen input[type=checkbox]{width:16px;height:16px}.pic i.region{border:2px dashed #ffd072}.pic i.peer-box{border:2px solid #fbbf24}.pic i.other-box{border:2px dashed #94a3b8}
.class-filter-panel{display:grid;gap:10px;padding:10px 12px;border:1px solid var(--border);border-radius:8px;background:#111a26}
.class-filter-bar{gap:8px 10px}
.class-search{width:150px;height:30px !important;font-size:12px}
.class-nonzero{display:inline-flex;align-items:center;gap:5px;font-size:12px;color:#b8c8dc;cursor:pointer;white-space:nowrap}
.class-meta{font-size:12px}
.class-filter-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(178px,1fr));gap:6px}
.class-pill{display:flex;align-items:center;justify-content:space-between;gap:8px;height:30px;padding:0 10px;border-radius:6px;border:1px solid #2b3c54;background:#172232;color:#d6e3f3;font:12px/1 inherit;cursor:pointer;min-width:0;transition:border-color .15s,background .15s}
.class-pill:hover:not(:disabled){border-color:#4e89d8;background:#1d2d44}
.class-pill:disabled{opacity:.38;cursor:not-allowed}
.class-pill.active{border-color:#50aaff;background:#1d3f6e;color:#ffffff;font-weight:600}
.class-pill.met:not(.active){border-color:#266b58;background:#132a27}
.class-pill.other{border-style:dashed;border-color:#55657d}
.class-pill.other.active{border-style:solid;border-color:#94a3b8;background:#2b3a4f}
.class-name{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;text-align:left}
.class-cnt{flex:none;font-variant-numeric:tabular-nums;font-size:11px;padding:2px 6px;border-radius:999px;background:#0d141e;color:#9cc2ea}
.class-pill.active .class-cnt{background:#0e2544;color:#ffffff}
.class-pill.met .class-cnt{color:#5eead4}
.job-summary-card{margin:8px 0 10px;padding:10px 14px;border-radius:10px;border:1px solid #243247;background:#111927}
.job-summary-bar{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.job-summary-main{display:flex;align-items:center;gap:8px;flex-wrap:wrap;min-width:0}
.job-title{font-size:14px;color:#f1f5f9;white-space:nowrap}
.job-badge{display:inline-flex;align-items:center;height:22px;padding:0 8px;border-radius:999px;font-size:11px;font-weight:600;background:#1e293b;color:#cbd5e1;border:1px solid #334155}
.job-badge.running{background:#172554;color:#93c5fd;border-color:#2563eb}
.job-badge.review,.job-badge.done{background:#0f2922;color:#5eead4;border-color:#0f766e}
.job-badge.sem{background:#1e1b4b;color:#c4b5fd;border-color:#4f46e5}
.job-badge.failed{background:#450a0a;color:#fca5a5;border-color:#dc2626}
.job-kpis{display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-left:4px}
.job-kpi{font-size:12px;color:#94a3b8;padding:2px 8px;border-radius:6px;background:#0c1320;border:1px solid #1e2a3b;font-variant-numeric:tabular-nums}
.job-kpi b{color:#e2e8f0;font-weight:600}
.job-kpi.warn{color:#fbbf24;border-color:#78350f}
.job-summary-actions{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.job-summary-details{margin-top:10px;padding-top:10px;border-top:1px solid #1f2c40;display:flex;flex-direction:column;gap:6px;font-size:12px;color:#94a3b8}
.detail-row{display:grid;grid-template-columns:76px 1fr;gap:8px;align-items:baseline}
.detail-k{color:#64748b;font-weight:600;white-space:nowrap}
.detail-v{color:#cbd5e1;word-break:break-all}
</style>
