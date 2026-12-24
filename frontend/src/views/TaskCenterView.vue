<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { timingText, type ScreenTiming } from "../screenTiming";
const liveTiming = ref<Record<string, ScreenTiming>>({});
const savedScans=ref<Record<string,{frames?:number;skipped:number}>>({});
async function refreshTiming(){
  // Some panel versions only expose the worker checkpoint in the object list.
  if(store.tasks.some(t=>t.screen?.mode==="object"&&["running","failed"].includes(t.state))){
    try{
      const data=await fetch("/api/frame-screen?mode=object",{cache:"no-store"}).then(r=>r.json());
      if(data.ok)savedScans.value=Object.fromEntries(data.jobs.map((j:any)=>[j.id,{
        frames:j.checkpoint_scanned,
        skipped:j.config.sources?.reduce((n:number,s:any)=>n+(s.unreadable_videos||0),0)??j.config.unreadable_videos??0
      }]));
    }catch{savedScans.value={}}
  }
  // Older dashboard processes only forward fps in their summary.
  if(!store.tasks.some(t=>t.screen && t.state==="running" && t.screen.elapsed_seconds==null))return;
  try {
    const data=await fetch("/api/frame-screen?active=1",{cache:"no-store"}).then(r=>r.json());
    liveTiming.value=Object.fromEntries((data.jobs||[]).map((j:any)=>[j.id,{fps:j.fps,recent_fps:j.recent_fps,elapsed_seconds:j.elapsed_seconds}]));
  } catch { liveTiming.value={}; }
}
import { useRoute, useRouter } from "vue-router";
import {
  countryLabel,
  moduleFeatureSummary,
  useTasksStore,
  type TaskRow,
} from "../stores/tasks";
import { useUiStore } from "../stores/ui";
import SlideDrawer from "../components/SlideDrawer.vue";
import SvgIcon from "../components/SvgIcon.vue";

const router = useRouter();
const route=useRoute();
const store = useTasksStore();
const clipFallbackTasks = computed<any[]>(() =>
  (store.clipProgress?.length ? store.clipProgress : store.clipJobs.map((j: any) => ({
    project: j.project, total: j.n, context_done: 0,
    detect_running: j.state === "running" ? j.n : 0,
    detect_queued: j.state === "queued" ? j.n : 0,
    context_running: 0, context_waiting: 0, detect_failed: 0, context_failed: j.state === "failed" ? j.n : 0,
  }))).map((j: any) => {
    const running = Number(j.detect_running || 0) + Number(j.context_running || 0);
    const waiting = Number(j.detect_queued || 0) + Number(j.context_waiting || 0);
    const failed = Number(j.detect_failed || 0) + Number(j.context_failed || 0);
    const stage = Number(j.context_running || 0) > 0 ? "Context 推理中"
      : Number(j.detect_running || 0) > 0 ? "Detect 推理中"
      : Number(j.context_waiting || 0) > 0 ? "等待 Context"
      : Number(j.detect_queued || 0) > 0 ? "等待 Detect"
      : failed > 0 ? "有失败任务" : "已完成";
    return {
      job: `clip:${j.project}`, displayName: `${j.project} · Clip 标签重判`,
      module: "CLIP", source: `Clip 自动判定 · ${stage}`, country: "",
      state: j.paused ? "paused" : running > 0 ? "running" : waiting > 0 ? "queued" : failed > 0 ? "failed" : "done",
      frames: Number(j.total || 0), n: Number(j.total || 0), done: Number(j.context_done || 0), created: 0,
      params: { project: j.project, progress: j },
    };
  })
  .filter((t: any) => !store.tasks.some((s: any) => s.job === t.job))
);
const sceneTasks=ref<any[]>([]),sceneError=ref("");
const gpuQueue=ref<any[]>([]);
const gpuOrder=computed(()=>new Map<string,number>(gpuQueue.value.map((r,i)=>[r.job,i])));
const queueRows=computed(()=>gpuQueue.value.map(r=>{
  const item=store.tasks.find(t=>t.job===r.job);
  return {...r,total:r.total||item?.frames||0};
}));
let fetchingScenes=false;
async function refreshScenes(){
  if(fetchingScenes)return;
  fetchingScenes=true;
  try{
    const response=await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({action:"mine_scene",job_action:"list"})});
    const data=await response.json();
    if(!data.ok)throw Error(data.error);
    gpuQueue.value=data.gpu_queue||[];
    sceneTasks.value=data.tasks.map((s:any)=>({
      job:"scene:"+s.id,displayName:s.query,module:"SCENE",source:s.path||s.project,country:"",
      state:s.state,created:s.created,frames:s.indexing?s.files:s.total,done:s.indexing?s.indexed:s.visited,n:s.found,
      sceneTask:s,training_eligible:s.found>0?false:undefined
    }));
    sceneError.value="";
  }catch(e:any){sceneError.value="场景任务加载失败："+e.message}
  finally{fetchingScenes=false}
}
const allTasks = computed<any[]>(() => [...sceneTasks.value,...store.tasks, ...clipFallbackTasks.value].sort((a,b)=>(gpuOrder.value.get(a.job)??Infinity)-(gpuOrder.value.get(b.job)??Infinity)));
const ui = useUiStore();

const activeTab = ref<"ALL" | "running" | "paused" | "queued" | "done" | "shortfall" | "pending_review" | "failed" | "archived">("ALL");
const activeModule = ref("ALL");
const activeCountry = ref("ALL");
const dateRange = ref<"all" | "7d" | "today">("all");
const query = ref("");
const page = ref(1);
const pageSize = 15;
const outputOnly=ref(false), outputClass=ref("");
const deliveryOpen=ref(false), deliveryPath=ref("/mnt/Data_Platform/delivery"), deliveryMode=ref("preview");
const deliverySelection=ref<string[]>([]), deliveryBusy=ref(false);
function openDelivery(jobs:string[]=[]){deliverySelection.value=jobs;deliveryOpen.value=true;openMenuJob.value="";}
function applyRoute(){
  outputOnly.value=route.query.output==="1";
  activeModule.value=String(route.query.module||"ALL");
  activeCountry.value=String(route.query.country||"ALL");
  outputClass.value=String(route.query.class||"");
  if(outputOnly.value)activeTab.value="ALL";
  if(route.query.delivery==="1")openDelivery(route.query.job?[String(route.query.job)]:[]);
}
watch(()=>route.fullPath,applyRoute);
async function submitDelivery(){
  if(!deliverySelection.value.length||!deliveryPath.value.trim())return ui.toast("请选择产出任务和目标目录","warn");
  deliveryBusy.value=true;
  try{
    const r=await fetch("/api/clip-flow/delivery",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({jobs:deliverySelection.value,path:deliveryPath.value.trim(),mode:deliveryMode.value})});
    const d=await r.json();if(!r.ok||!d.ok)throw new Error(d.error||"交付失败");
    ui.toast("交付任务已提交","success");deliverySelection.value=[];pickedDelete.value={};await store.fetchAll(true);
  }catch(e:any){ui.toast(e.message,"error");}
  finally{deliveryBusy.value=false;}
}


const selectedJob = ref("");
const openMenuJob = ref("");
const editingName = ref("");
const savingName = ref(false);
const pickedDelete = ref<Record<string, boolean>>({});
const deletingBatch = ref(false);

const pickedDeleteIds = computed(() => Object.keys(pickedDelete.value).filter((k) => pickedDelete.value[k]));
const pickedOutputs=computed(()=>allTasks.value.filter(t=>pickedDelete.value[t.job]&&t.outputJob).map(t=>t.outputJob));

async function deleteSelectedTasks(jobs?: string[]) {
  const list = jobs || pickedDeleteIds.value;
  if (!list.length || deletingBatch.value) return;
  const scenes=list.filter(j=>j.startsWith("scene:"));
  if(scenes.length){
    if(scenes.length!==list.length){
      ui.toast("场景任务请单独勾选删除，避免误删其他项目","error");return;
    }
    if(!window.confirm("删除 "+scenes.length+" 个自然语言挖掘任务及候选记录？保留原始文件、Clip 项目和人工标注。删除后不可恢复。"))return;
    deletingBatch.value=true;
    try{
      const response=await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},
        body:JSON.stringify({action:"mine_scene",job_action:"delete",jobs:scenes.map(k=>k.slice(6))})});
      const data=await response.json();
      if(!response.ok||!data.ok)throw Error(data.error||"删除失败");
      for(const key of scenes)delete pickedDelete.value[key];
      sceneTasks.value=sceneTasks.value.filter(t=>!scenes.includes(t.job));
      ui.toast("已删除 "+data.deleted.length+" 个场景任务","success");
      await refreshScenes();
    }catch(e:any){ui.toast(e.message,"error")}
    finally{deletingBatch.value=false}
    return;
  }
  const screens = list.filter(j => /^[0-9a-f]{32}$/.test(j)).length;
  const clips = list.filter(j => j.startsWith("clip:")).length;
  const confirmText = [
    `确认删除选中的 ${list.length} 项？此操作不可恢复。`,
    screens && `${screens} 个清洗任务将删除记录、候选清单和复核结果。保留清洗项目、源数据和已下载文件。`,
    clips && `${clips} 个 CLIP 项目将清除全部 Clip、判定证据、索引和关联记录，保留原始数据。`,
    list.length > screens + clips && "其他任务的产出目录与标注将一并删除。",
  ].filter(Boolean).join("\n");
  if (!window.confirm(confirmText)) return;
  deletingBatch.value = true;
  openMenuJob.value = "";
  try {
    const r = await fetch("/api/task/delete_batch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jobs: list }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "删除失败");
    const removed = new Set<string>((d.okJobs || []).map((item: {job: string}) => item.job));
    for (const id of removed) delete pickedDelete.value[id];
    if (removed.has(selectedJob.value)) selectedJob.value = "";
    if (d.failJobs?.length) ui.toast(`已删除 ${removed.size} 项，${d.failJobs.length} 项失败（${d.failJobs[0].error}）`, "error");
    else ui.toast(`已删除 ${removed.size} 个任务`, "success");
    store.fetchAll(true);
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  } finally {
    deletingBatch.value = false;
  }
}

let pollTimer: number | null = null;

function isShortfall(t: TaskRow): boolean {
  return typeof t.quota_gap === "number" && t.quota_gap > 0;
}
function isPendingReview(t: TaskRow): boolean {
  return t.state === "done" && t.training_eligible === false;
}
function isFailed(t: TaskRow): boolean {
  return t.state === "failed" || t.state === "stopped";
}

function inModule(t:any){
  if(activeModule.value==="OBJECT_FRAME")return t.screen?.mode==="object";
  if(activeModule.value==="IMAGE_FRAME")return t.screen?.mode==="image";
  return activeModule.value==="ALL"||t.module===activeModule.value;
}
watch(activeModule,()=>{pickedDelete.value={};activeTab.value="ALL";});
const createRoute=computed(()=>{
  if(activeModule.value==="SCENE")return "/cleaning?tab=clips&source=path";
  if(activeModule.value==="IMAGE_FRAME")return "/cleaning?tab=objects&source=path";
  if(["CLEAN","OBJECT_FRAME"].includes(activeModule.value))return "/cleaning?tab=objects&mode=object&source=path";
  if(activeModule.value==="CLIP")return "/cleaning?tab=clips";
  return "/workbench";
});
const availableCountries = computed(() => {
  const s = new Set<string>();
  for (const t of allTasks.value) {
    if (t.country) s.add(t.country);
  }
  return Array.from(s).sort();
});

const tabCounts = computed(() => {
  const c = {
    ALL: 0,
    running: 0,
    paused: 0,
    queued: 0,
    done: 0,
    shortfall: 0,
    pending_review: 0,
    failed: 0,
    archived: 0,
  };
  for (const t of allTasks.value) {
    if(!inModule(t))continue;
    if (t.archived) {
      c.archived++;
      continue;
    }
    c.ALL++;
    if (t.state === "running") c.running++;
    else if (t.state === "paused") c.paused++;
    else if (t.state === "queued") c.queued++;
    else if (isFailed(t)) c.failed++;
    else if (t.state === "done") c.done++;
    if (isShortfall(t)) c.shortfall++;
    if (isPendingReview(t)) c.pending_review++;
  }
  return c;
});

const filtered = computed(() => {
  const q = query.value.trim().toLowerCase();
  const nowSec = Date.now() / 1000;
  const minCreated =
    dateRange.value === "today"
      ? nowSec - 86400
      : dateRange.value === "7d"
      ? nowSec - 7 * 86400
      : 0;

  return allTasks.value.filter((t) => {
    if (activeTab.value === "archived") {
      if (!t.archived) return false;
    } else if (t.archived && !outputOnly.value) {
      return false;
    }
    if(outputOnly.value&&!t.outputJob)return false;
    if(outputClass.value&&!t.outputClasses?.includes(outputClass.value))return false;

    if (activeTab.value === "running" && t.state !== "running") return false;
    if (activeTab.value === "paused" && t.state !== "paused") return false;
    if (activeTab.value === "queued" && t.state !== "queued") return false;
    if (activeTab.value === "done" && t.state !== "done") return false;
    if (activeTab.value === "shortfall" && !isShortfall(t)) return false;
    if (activeTab.value === "pending_review" && !isPendingReview(t)) return false;
    if (activeTab.value === "failed" && !isFailed(t)) return false;

    if(!inModule(t))return false;
    if (activeCountry.value !== "ALL" && t.country !== activeCountry.value) return false;
    if (minCreated > 0 && (t.created || 0) < minCreated) return false;

    if (!q) return true;
    const hay = `${t.screen?.target||""} ${t.screen?.groupName||""} ${t.displayName} ${t.job} ${t.module} ${t.country} ${t.source} ${t.dataset || ""}`.toLowerCase();
    return hay.includes(q);
  });
});

const pageCount = computed(() => Math.max(1, Math.ceil(filtered.value.length / pageSize)));
const paged = computed(() => {
  const start = (page.value - 1) * pageSize;
  return filtered.value.slice(start, start + pageSize);
});

const selectedTaskRow = computed(() => store.tasks.find((t) => t.job === selectedJob.value) || null);
const selectedDetail = computed(() => store.details[selectedJob.value] || null);

watch([activeTab, activeModule, activeCountry, dateRange, query,outputOnly,outputClass], () => {
  page.value = 1;
});

function rowBadgeClass(t: TaskRow): string {
  if (t.state === "running" || t.state === "queued") return t.state;
  if (t.state === "paused") return "warn";
  if (isFailed(t)) return "failed";
  if (isShortfall(t)) return "warn";
  if (isPendingReview(t)) return "pending_review";
  if (t.state === "done") return "done";
  return "neutral";
}

function rowBadgeText(t: TaskRow): string {
  const slot=gpuQueue.value.find(row=>row.job===t.job);
  if(slot?.reason)return slot.reason;
  if(t.state==="queued"&&slot?.position)return "排队第 "+slot.position+" 位";
  if((t as any).sceneTask?.waiting_gpu)return "等待 GPU";
  if((t as any).sceneTask?.goal_met)return "已达目标";
  if((t as any).sceneTask?.goal&&(t as any).sceneTask.reason==="exhausted")return "遍历完 · 未达标";
  if(t.state==="running"&&(t as any).sceneTask?.indexing)return "建立索引中";
  if(t.screen?.phase)return t.screen.phase;
  if (t.state === "running") return "运行中";
  if (t.state === "paused") return "已暂停";
  if (t.state === "queued") return "排队中";
  if (t.state === "stopped") return "已停止";
  if (t.state === "failed") return "异常失败";
  if (isShortfall(t)) return "存在缺额";
  if (isPendingReview(t)) return "待复核";
  if (t.state === "done") return "已完成";
  return t.state || "未知";
}

function rowProgressPct(t: TaskRow): number {
  if (t.state === "done") return 100;
  if (isFailed(t)) return t.frames > 0 && t.done > 0 ? Math.min(100, Number(((t.done / t.frames) * 100).toFixed(2))) : 100;
  if (t.frames > 0) return Math.max(2, Math.min(99.99, Number(((t.done / t.frames) * 100).toFixed(2))));
  return t.state === "running" ? 30 : 8;
}

function rowProgressLabel(t: TaskRow): string {
  if((t as any).sceneTask&&t.frames)return (100*t.done/t.frames).toFixed(1)+"%";
  if (t.module === "CLIP") return `${t.done || 0}/${t.frames || 0} 已完成`;
  if (t.state === "done") return "100.00%";
  if (t.frames > 0) {
    const pct = Math.min(100, Math.max(0, (t.done / t.frames) * 100));
    return `${pct.toFixed(2)}%`;
  }
  return t.state === "running" ? "运行中" : "0.00%";
}

function formatCompactNum(n?: number): string {
  const v = Number(n || 0);
  if (v >= 10000) return `${(v / 10000).toFixed(1)}w`;
  return String(v);
}

function rowProgressMeta(t: TaskRow): string {
  const pctStr = rowProgressLabel(t);
  const parts: string[] = [];
  if (t.frames > 0) {
    const valid = t.state === "done" ? (t.n || t.frames) : t.done;
    parts.push(`有效 ${valid}/${t.frames}`);
  }
  if (t.scanned && t.scanned > 0) {
    parts.push(`已扫 ${formatCompactNum(t.scanned)}`);
  }
  parts.push(pctStr);
  return parts.join(" · ");
}

function formatOutput(t: TaskRow): string {
  if(t.outputFrames!=null)return t.outputFrames.toLocaleString()+" 帧";
  if (t.module === "TSR") {
    if (t.n > 0 && t.frames > 0 && t.n !== t.frames) {
      return `${t.n} 标牌`;
    }
    return `${t.n || t.frames || 0} 张`;
  }
  return `${t.n || t.done || t.frames || 0} 帧`;
}

function formatTime(ts?: number): string {
  if (!ts) return "—";
  const d = new Date(ts * 1000);
  if (Number.isNaN(d.getTime())) return "—";
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  const dd = String(d.getDate()).padStart(2, "0");
  const hh = String(d.getHours()).padStart(2, "0");
  const mi = String(d.getMinutes()).padStart(2, "0");
  return `${mm}-${dd} ${hh}:${mi}`;
}

function stateCn(s?: string): string {
  return (
    {
      done: "已完成",
      running: "运行中",
      queued: "排队中",
      failed: "失败",
      stopped: "已停止",
      unknown: "未知",
      satisfied: "已满足",
      unmet: "存在缺额",
      none: "无配额约束",
      passed: "质检通过",
      failed_quality: "质检未通过",
      failed_qc: "质检未通过",
      pending_review: "待人工复核",
      unchecked: "未检查",
      complete: "XML 完整匹配",
      partial: "部分匹配",
      prelabel_only: "仅预标注",
      not_exported: "未导出",
    } as Record<string, string>
  )[s || ""] || s || "未知";
}

function pct(v?: number | null): string {
  return v == null ? "—" : `${(v * 100).toFixed(1)}%`;
}

async function controlScreen(t:TaskRow,action:"pause"|"resume"|"stop"|"continue_remaining"){
 if(action==="stop"&&!window.confirm(t.screen?.mode==="image"?"结束搜图？结束后无法继续。":"结束本次扫描并保留已有候选？"))return;
 if(action==="continue_remaining"&&!window.confirm("校验旧任务的扫描记录后，用当前引擎新建续扫任务。原候选和复核结果留在旧任务中。"))return;
 try{
  const res=await fetch("/api/frame-screen",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({id:t.job,action})});
  const result=await res.json();
  if(!result.ok)throw Error(result.error);
  ui.toast(({pause:"正在保存断点",resume:"已提交续跑",stop:"已请求停止",continue_remaining:"已新建续扫任务"})[action],"success");
  await store.fetchAll(true);
 }catch(e:any){ui.toast(e.message,"error")}
}
async function controlScene(t:any,action:"pause"|"resume"){
  try{
    const res=await fetch("/api/clip-flow",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({action:"mine_scene",job_action:action,job:t.sceneTask.id})});
    const result=await res.json();
    if(!result.ok)throw Error(result.error);
    await refreshScenes();
  }catch(e:any){ui.toast(e.message,"error")}
}
function openTaskDetail(t: TaskRow) {
  if((t as any).sceneTask){
    const s=(t as any).sceneTask;
    if(s.indexing){ui.toast(s.error||"路径索引完成后可查看 Clip","info");return}
    router.push({path:"/cleaning",query:{tab:"clips",project:s.project,sceneTask:s.id}});
    return;
  }
  if(t.screen){
    router.push({path:"/cleaning",query:{tab:"objects",mode:t.screen.mode,group:t.screen.group,screenJob:t.job}});
    return;
  }
  if (t.module === "CLIP") {
    const p = (t as any).params || {};
    router.push({ path: "/warehouse", query: { tab: "clips", project: p.project } });
    return;
  }
  selectedJob.value = t.job;
  editingName.value = t.customName || t.displayName;
  openMenuJob.value = "";
  store.fetchDetail(t.job);
}

function openResult(t: TaskRow) {
  if (t.module === "CLIP") {
    router.push({ path: "/warehouse", query: { tab: "clips", project: (t as any).params?.project } });
    return;
  }
  router.push(`/results/${encodeURIComponent(t.job)}`);
}

async function saveCustomName() {
  if (!selectedJob.value) return;
  savingName.value = true;
  try {
    await store.updateTaskMeta(selectedJob.value, { name: editingName.value.trim() });
    ui.toast("任务名称已更新", "success");
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  } finally {
    savingName.value = false;
  }
}

const pausingJob = ref("");

async function onTogglePause(t: TaskRow) {
  if (pausingJob.value) return;
  const wantPause = t.state !== "paused";
  pausingJob.value = t.job;
  openMenuJob.value = "";
  try {
    await store.togglePauseTask(t.job, wantPause);
    ui.toast(wantPause ? `任务已暂停：${t.displayName}` : `任务已继续运行：${t.displayName}`, "info");
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  } finally {
    pausingJob.value = "";
  }
}

async function onStopCleanEarly(t: TaskRow) {
  if (!window.confirm(`确认提前结束「${t.displayName}」并保留当前已产出的 ${t.done || t.n} 帧归档入库？`)) return;
  openMenuJob.value = "";
  try {
    const d = await store.stopCleanTaskEarly(t.job);
    ui.toast(`已截停归档 ${d.frame_count} 帧有效数据`, "success");
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  }
}

async function toggleArchive(t: TaskRow) {
  openMenuJob.value = "";
  try {
    await store.updateTaskMeta(t.job, { archived: !t.archived });
    ui.toast(t.archived ? "已移出归档" : "任务已归档", "info");
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  }
}

async function stopBatchTask(t: TaskRow) {
  if (t.module !== "TSR" || t.state !== "running") return;
  if (!window.confirm(`停止任务 ${t.job}？这会终止当前运行的 TSR 批量渲染进程。`)) return;
  try {
    await fetch("/api/kill", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pattern: "batch_walk" }),
    });
    ui.toast("已发送停止批量渲染指令", "info");
    openMenuJob.value = "";
    await store.fetchAll(true);
  } catch (e) {
    ui.toast("停止失败：" + String((e as Error).message || e), "error");
  }
}

const menuPos = ref({ top: 0, left: 0 });
function toggleMenu(ev: MouseEvent, job: string) {
  if (openMenuJob.value === job) {
    openMenuJob.value = "";
    return;
  }
  const r = (ev.currentTarget as HTMLElement).getBoundingClientRect();
  const menuW = 190;
  const menuH = 330;
  const top = r.bottom + 4 + menuH > window.innerHeight ? Math.max(8, r.top - menuH - 4) : r.bottom + 4;
  menuPos.value = { top, left: Math.max(8, r.right - menuW) };
  openMenuJob.value = job;
}

function closeDropdowns() {
  openMenuJob.value = "";
}
const productionBatches=ref<any[]>([]);
const activeBatchDetail=ref<any>(null);
async function fetchProductionBatches(){
  try{
    const d=await fetch("/api/taskclip/batch-list").then(r=>r.json());
    if(d.ok)productionBatches.value=(d.batches||[]).filter((b:any)=>b.sensor_pool_id);
    if(activeBatchDetail.value)activeBatchDetail.value=productionBatches.value.find(b=>b.job===activeBatchDetail.value?.job)||null;
  }catch{}
}

function refreshVisibleTasks(){
  if(document.hidden)return;
  void refreshScenes();
  void store.fetchAll(true).then(refreshTiming);
  void fetchProductionBatches();
  if(selectedJob.value)void store.fetchDetail(selectedJob.value,true);
}

onMounted(() => {
  void refreshScenes();
  applyRoute();
  void store.fetchAll().then(refreshTiming);
  fetchProductionBatches();
  window.addEventListener("click", closeDropdowns);
  window.addEventListener("scroll", closeDropdowns, true);
  document.addEventListener("visibilitychange",refreshVisibleTasks);
  pollTimer = window.setInterval(refreshVisibleTasks,12000) as unknown as number;
});

onUnmounted(() => {
  window.removeEventListener("click", closeDropdowns);
  window.removeEventListener("scroll", closeDropdowns, true);
  document.removeEventListener("visibilitychange",refreshVisibleTasks);
  if (pollTimer) window.clearInterval(pollTimer);
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <h1>任务中心</h1>
      <span v-if="sceneError" role="alert">{{sceneError}}</span>
      <router-link v-for="j in store.intakeJobs.filter(j=>j.state!=='done')" :key="j.id" class="btn secondary"
        :title="j.error" :to="{path:'/warehouse',query:{tab:'clips',intake:'1'}}">
        {{j.project}} · 入库{{j.state==='running'?'处理中':j.state==='failed'?'失败':'排队中'}}
      </router-link>
      <div class="head-actions">
        <button v-if="pickedOutputs.length" class="btn secondary" @click="openDelivery(pickedOutputs)">交付选中 ({{pickedOutputs.length}})</button>
        <button
          v-if="pickedDeleteIds.length"
          type="button"
          class="btn danger"
          :disabled="deletingBatch"
          @click="deleteSelectedTasks()"
        >
          <SvgIcon name="trash" :size="14" />
          <span>删除选中 ({{ pickedDeleteIds.length }})</span>
        </button>
        <button type="button" class="btn secondary" @click="openDelivery()">
          交付记录 · {{store.deliveryJobs.length}}
        </button>
        <router-link class="btn" :to="createRoute">
          <SvgIcon name="plus" :size="15" />
          <span>新建任务</span>
        </router-link>
      </div>
    </div>

    <section class="panel mining-queue" v-if="queueRows.length">
      <strong>挖掘 GPU 队列</strong> · 指定物体与 Clip 依次执行 · {{queueRows.filter(r=>r.position).length}} 个等待
      <div class="mining-slots">
        <div v-for="r in queueRows" :key="r.job" class="mining-slot">
          <b>{{r.position?'排队第 '+r.position+' 位':'执行中'}}</b>
          <span>{{r.kind}} · {{r.name}} <small v-if="r.monitor_alert" class="gpu-alert" role="alert">显存监测已连续失败 {{r.monitor_seconds}} 秒，任务暂缓。请检查 GPU 驱动和 nvidia-smi，恢复后自动继续。</small><small v-else-if="r.reason">{{r.reason}}</small></span>
          <progress v-if="r.total" :max="r.total" :value="r.done" :aria-label="r.name+'进度'"/>
          <span v-else class="muted">{{r.position?'等待启动':'统计中'}}</span>
          <span>{{r.done.toLocaleString()}} / {{r.total?r.total.toLocaleString():'…'}} {{r.unit}}</span>
        </div>
      </div>
    </section>
    <div v-if="productionBatches.length" class="panel" style="padding:12px 16px">
      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <b>批量生产</b>
        <button v-for="b in productionBatches.slice(0,5)" :key="b.job" class="btn sm secondary" @click="activeBatchDetail=activeBatchDetail?.job===b.job?null:b">
          {{b.module.toUpperCase()}} · {{b.clips.filter((c:any)=>c.state==='done').length}}/{{b.clips.length}} 段 · {{b.phase==='done'?'已结束':b.phase==='failed'?'中断':'处理中'}}
        </button>
      </div>
      <div v-if="activeBatchDetail" style="max-height:240px;overflow:auto;margin-top:10px">
        <div v-for="(c,i) in activeBatchDetail.clips" :key="i" style="display:flex;gap:12px;padding:6px;border-bottom:1px solid var(--border-subtle)">
          <span>{{i+1}} · {{c.state}}</span><span class="mono">{{c.job||c.path}}</span><span v-if="c.error">{{c.error}}</span>
        </div>
      </div>
    </div>

    <div v-if="store.error" class="alert-box danger">
      <SvgIcon name="alert" :size="15" />
      <span>任务同步异常：{{ store.error }}</span>
    </div>

    <!-- 实时 GPU 任务队列提示条 (§6.5) -->
    <div
      v-if="store.activeCount > 0"
      class="alert-box info"
      style="justify-content: space-between; flex-wrap: wrap"
    >
      <div style="display: flex; align-items: center; gap: 10px; flex-wrap: wrap">
        <SvgIcon name="gpu" :size="16" />
        <strong>GPU 渲染队列运行中 ({{ store.activeCount }})：</strong>
        <span v-for="(qt, idx) in store.activeQueue.slice(0, 2)" :key="qt.job" class="mono">
          [{{ idx + 1 }}] {{ qt.module }} · {{ qt.displayName }} ({{ qt.done }}/{{ qt.frames || "—" }})
        </span>
      </div>
      <button type="button" class="link-btn" @click="ui.queueDrawerOpen = true">查看完整队列 →</button>
    </div>

    <!-- Clip 自动判定任务：与生产任务统一的列表样式 -->
    <section v-if="false" class="panel" style="margin-bottom: 14px">
      <div class="panel-head-row">
        <h2 style="margin: 0">Clip 判定任务</h2>
        <span class="muted" style="font-size: 12px">
          {{ store.clipJobs.length }} 个项目队列 · 共 {{ store.clipJobs.reduce((s, j) => s + Number(j.n || 0), 0) }} 段
        </span>
      </div>
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th>项目</th><th>任务类型</th><th>阶段</th><th>状态</th><th>数量</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="j in store.clipJobs" :key="j.project + j.state">
              <td><strong class="mono">{{ j.project }}</strong></td>
              <td>Clip 标签重判</td>
              <td>Detect / Context</td>
              <td>
                <span class="status-pill" :class="j.state === 'running' ? 'running' : j.state === 'failed' ? 'failed' : 'queued'">
                  <i class="status-dot" />{{ j.state === 'running' ? '判定中' : j.state === 'failed' ? '判定失败' : '待判定' }}
                </span>
              </td>
              <td class="mono">{{ Number(j.n || 0).toLocaleString() }} 段</td>
              <td>
                <router-link class="btn sm secondary" :to="{ path: '/warehouse', query: { tab: 'clips', project: j.project, job: j.state } }">
                  查看队列
                </router-link>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 生产概览指标卡（点击快捷筛选） -->
    <div class="stat-row">
      <div class="stat-card clickable" :class="{ 'active-card': activeTab === 'ALL' }" @click="activeTab = 'ALL'">
        <span>生产任务总数</span>
        <b>{{ tabCounts.ALL }}</b>
      </div>
      <div class="stat-card blue clickable" :class="{ 'active-card': activeTab === 'running' }" @click="activeTab = 'running'">
        <span>运行 / 排队中</span>
        <b>{{ tabCounts.running + tabCounts.queued }}</b>
      </div>
      <div class="stat-card green clickable" :class="{ 'active-card': activeTab === 'done' }" @click="activeTab = 'done'">
        <span>已完成生产</span>
        <b>{{ tabCounts.done }}</b>
      </div>
      <div class="stat-card warn clickable" :class="{ 'active-card': activeTab === 'pending_review' }" @click="activeTab = 'pending_review'">
        <span>待复核 / 存在缺额</span>
        <b>{{ tabCounts.pending_review + tabCounts.shortfall }}</b>
      </div>
    </div>

    <!-- 状态与多维筛选栏 (§6.1) -->
    <div class="filters">
      <div class="tabs" style="flex-wrap: wrap">
        <button type="button" :class="{ active: activeTab === 'ALL' }" @click="activeTab = 'ALL'">
          全部 <small>{{ tabCounts.ALL }}</small>
        </button>
        <button type="button" :class="{ active: activeTab === 'running' }" @click="activeTab = 'running'">
          运行中 <small>{{ tabCounts.running }}</small>
        </button>
        <button
          v-if="tabCounts.paused > 0 || activeTab === 'paused'"
          type="button"
          :class="{ active: activeTab === 'paused' }"
          @click="activeTab = 'paused'"
        >
          已暂停 <small>{{ tabCounts.paused }}</small>
        </button>
        <button type="button" :class="{ active: activeTab === 'queued' }" @click="activeTab = 'queued'">
          排队中 <small>{{ tabCounts.queued }}</small>
        </button>
        <button type="button" :class="{ active: activeTab === 'done' }" @click="activeTab = 'done'">
          已完成 <small>{{ tabCounts.done }}</small>
        </button>
        <button
          v-if="tabCounts.shortfall > 0"
          type="button"
          :class="{ active: activeTab === 'shortfall' }"
          @click="activeTab = 'shortfall'"
        >
          存在缺额 <small>{{ tabCounts.shortfall }}</small>
        </button>
        <button type="button" :class="{ active: activeTab === 'pending_review' }" @click="activeTab = 'pending_review'">
          待复核 <small>{{ tabCounts.pending_review }}</small>
        </button>
        <button type="button" :class="{ active: activeTab === 'failed' }" @click="activeTab = 'failed'">
          异常 <small>{{ tabCounts.failed }}</small>
        </button>
        <button
          v-if="tabCounts.archived > 0 || activeTab === 'archived'"
          type="button"
          :class="{ active: activeTab === 'archived' }"
          @click="activeTab = 'archived'"
        >
          已归档 <small>{{ tabCounts.archived }}</small>
        </button>
      </div>

      <div class="filter-right">
        <label style="display:flex;gap:5px;align-items:center"><input type="checkbox" v-model="outputOnly" />仅仿真产出</label>
        <button v-if="outputClass" class="btn sm secondary" @click="outputClass=''">{{outputClass}} ×</button>
        <select v-model="activeModule" title="按感知模块筛选">
          <option value="ALL">模块：全部</option>
          <option value="SCENE">Clip 场景挖掘</option>
          <option value="OBJECT_FRAME">指定物体清洗</option>
          <option value="IMAGE_FRAME">以图搜图</option>
          <option value="CLIP">Clip 标签重判</option>
          <option value="CLEAN">全部清洗</option>
          <option value="TSR">TSR</option>
          <option value="OBJ">OBJ</option>
          <option value="GND">GND</option>
        </select>

        <select v-model="activeCountry" title="按国家地区筛选">
          <option value="ALL">国家：全部</option>
          <option v-for="cc in availableCountries" :key="cc" :value="cc">{{ countryLabel(cc) }}</option>
        </select>

        <select v-model="dateRange" title="按创建时间筛选">
          <option value="all">时间：全部</option>
          <option value="7d">最近 7 天</option>
          <option value="today">最近 24 小时</option>
        </select>

        <div class="search-box">
          <SvgIcon name="search" :size="14" />
          <input v-model="query" placeholder="搜索任务名称 / ID / 路径…" />
        </div>
      </div>
    </div>

    <!-- 固定列宽无溢出数据表 (§6.2 ~ §6.4) -->
    <div class="table-wrap">
      <table class="data-table">
        <colgroup>
          <col style="width: 36px" />
          <col style="width: 16%" />
          <col style="width: 7.3%" />
          <col style="width: 12.4%" />
          <col style="width: 7.6%" />
          <col style="width: 9.1%" />
          <col style="width: 18.7%" />
          <col style="width: 8.2%" />
          <col style="width: 9.4%" />
          <col style="width: 172px" />
        </colgroup>
        <thead>
          <tr>
            <th></th>
            <th>任务名称 / ID</th>
            <th>模块</th>
            <th>策略与特征</th>
            <th>国家</th>
            <th>状态</th>
            <th>进度</th>
            <th>产出</th>
            <th>时间</th>
            <th class="col-sticky-right">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="t in paged"
            :key="t.job"
            :class="{ selected: selectedJob === t.job }"
            style="cursor: pointer"
            @click="openTaskDetail(t)"
          >
            <td @click.stop>
              <input
                type="checkbox"
                :checked="Boolean(pickedDelete[t.job])"
                :disabled="deletingBatch || t.state === 'running' || (!t.sceneTask && ['paused','queued'].includes(t.state))"
                @change="pickedDelete[t.job] = !pickedDelete[t.job]"
              />
            </td>
            <td>
              <div class="task-title-cell">
                <strong :title="t.displayName">{{ t.displayName }}</strong>
                <div class="task-id-sub mono">
                  <span :title="t.job">{{ t.job }}</span>
                  <button
                    type="button"
                    class="icon-btn"
                    style="width: 20px; height: 20px"
                    title="复制原始任务 ID"
                    @click.stop="ui.copyText(t.job, '任务 ID')"
                  >
                    <SvgIcon name="copy" :size="11" />
                  </button>
                </div>
              </div>
            </td>

            <td>
              <span class="badge" :class="t.module.toLowerCase()">{{ t.sceneTask?'Clip 挖掘':t.screen?.mode==='object'?'物体清洗':t.screen?.mode==='image'?'以图搜图':t.module }}</span>
            </td>

            <td v-if="t.screen" :title="t.source+(t.screen.per_second?' · 每秒 1 帧，无时间信息按 10 抽 1':' · 每 '+t.screen.stride+' 帧取 1 帧')">
              <span>{{t.screen.target}} · <span class="mono">{{t.screen.per_second?"1 帧/秒":t.screen.stride===1?"逐帧检测":"1/"+t.screen.stride}}</span></span>
              <small v-if="t.screen.groupName!==t.screen.target" class="muted" style="display:block">{{t.screen.groupName}}</small>
            </td>
            <td v-else-if="t.sceneTask" :title="t.source" style="overflow-wrap:anywhere">
              <details v-if="t.sceneTask.paths?.length>1" @click.stop>
                <summary style="cursor:pointer">查看 {{t.sceneTask.paths.length}} 条路径</summary>
                <div v-for="p in t.sceneTask.paths" :key="p">{{p}}</div>
              </details>
              <span v-else>{{t.source}}</span>
              <small class="muted" style="display:block">{{t.sceneTask.error||"自然语言 · 仅供复核"}}</small>
              <small v-if="t.sceneTask.skipped_images">未成段图片 {{t.sceneTask.skipped_images}} 张</small>
              <small v-if="t.sceneTask.sampling" style="display:block">{{t.sceneTask.sampling.unit==='seconds'?'每 '+t.sceneTask.sampling.value+' 秒 1 帧':t.sceneTask.sampling.value===1?'逐帧':'每 '+t.sceneTask.sampling.value+' 帧取 1 帧'}}</small>
            </td>
            <td v-else :title="moduleFeatureSummary(t)">
              <span class="muted" style="color: var(--text)">{{ moduleFeatureSummary(t) }}</span>
            </td>

            <td>{{ countryLabel(t.country) }}</td>

            <td>
              <span class="badge" :class="rowBadgeClass(t)">
                <i class="status-lamp" :class="rowBadgeClass(t)" />
                {{ rowBadgeText(t) }}
              </span>
            </td>

            <td>
              <div class="progress-cell">
                <div class="progress-meta-row mono">
                  <div v-if="t.screen" class="progress-tags" :title="t.screen.policy">
                    已扫 {{t.done.toLocaleString()}}{{t.frames?' / '+t.frames.toLocaleString():''}}
                    <small v-if="t.screen.reason">{{({goal:"目标达成",exhausted:"遍历完成",stopped:"手动停止",limit:"达到上限"} as Record<string,string>)[t.screen.reason]}}</small>
                    <small v-else-if="t.screen.goals && Object.keys(t.screen.goals).length">{{Object.entries(t.screen.goals).map(([k,n])=>k+' '+(t.screen?.counts?.[k]||0)+'/'+n).join(' · ')}}</small>
                    <small v-if="t.screen.unreadable">不可读 {{t.screen.unreadable}}</small>
                    <small v-if="t.screen.unreadable_videos||savedScans[t.job]?.skipped">已跳过 {{t.screen.unreadable_videos||savedScans[t.job]?.skipped}} 个不可读文件</small>
                    <small v-if="['running','failed'].includes(t.state)&&savedScans[t.job]?.frames!=null">断点 {{savedScans[t.job].frames}} 帧</small>
                    <small v-if="t.screen.fps" style="flex-basis:100%;white-space:normal" :title="t.screen.router || t.screen.policy">{{timingText(t.state==='running' && liveTiming[t.job]?.elapsed_seconds!=null ? liveTiming[t.job] : t.screen,t.done,t.state==='running')}}</small>
                  </div>
                  <div v-else-if="t.sceneTask" class="progress-tags">{{t.sceneTask.indexing?'索引':'已查'}} {{t.done}} / {{t.frames||'…'}} {{t.sceneTask.indexing?'个文件':'段'}}</div>
                  <div v-else class="progress-tags">
                    <span v-if="t.frames > 0" class="pm-valid">
                      有效 <b>{{ t.state === "done" ? (t.n || t.frames) : t.done }}/{{ t.frames }}</b>
                    </span>
                    <template v-if="t.scanned && t.scanned > 0">
                      <span class="pm-sep">·</span>
                      <span class="pm-scan">已扫 <b>{{ formatCompactNum(t.scanned) }}</b></span>
                    </template>
                  </div>
                  <span
                    class="pm-pct"
                    :class="t.state === 'running' ? 'running' : isFailed(t) ? 'failed' : isShortfall(t) ? 'warn' : 'done'"
                  >
                    {{ rowProgressLabel(t) }}
                  </span>
                </div>
                <progress v-if="t.sceneTask" aria-label="场景挖掘进度" :value="t.done" :max="t.frames" style="display:block;width:100%;height:12px;accent-color:#249bdc"/>
                <div v-else
                  class="progress-track"
                  :class="t.state === 'running' ? 'running' : isFailed(t) ? 'failed' : isShortfall(t) ? 'warn' : t.state === 'done' ? 'done' : ''"
                >
                  <span class="progress-fill" :style="{ width: rowProgressPct(t) + '%' }"></span>
                </div>
              </div>
            </td>

            <td>
              <div class="num" style="font-weight: 600">{{ t.sceneTask ? t.n+' 段候选' : t.screen ? t.n.toLocaleString()+' 张候选' : formatOutput(t) }}</div>
              <small v-if="t.sceneTask?.goal">{{t.sceneTask.basis==='confirmed'?'确认':'有效'}} {{t.sceneTask.counted}} / {{t.sceneTask.goal}} · 缺 {{t.sceneTask.remaining}}</small>
              <small v-if="t.outputJob" class="muted">{{t.module==='GND' ? (t.outputSyntheticFrames||0).toLocaleString()+' 标线帧' : (t.outputTargets||0).toLocaleString()+' 合成实例'}}</small>
              <div v-if="t.auto_qc_rate != null" class="muted mono" style="font-size: 11px">
                QC {{ pct(t.auto_qc_rate) }}
              </div>
            </td>

            <td class="mono muted">{{ formatTime(t.created) }}</td>

            <td class="col-sticky-right allow-overflow" @click.stop>
              <div v-if="t.sceneTask" class="row-actions">
                <button v-if="!t.sceneTask.indexing" class="btn sm" @click="openTaskDetail(t)">查看 Clip ({{t.n}})</button>
                <button v-if="['running','queued'].includes(t.state)" class="btn sm secondary" :disabled="t.sceneTask.stopping" @click="controlScene(t,'pause')">{{t.sceneTask.stopping?'暂停中':'暂停'}}</button>
                <button v-if="['paused','failed'].includes(t.state)" class="btn sm secondary" @click="controlScene(t,'resume')">继续</button>
                <button v-if="['queued','done','paused','failed'].includes(t.state)" class="btn sm secondary" style="color:var(--danger)" :disabled="deletingBatch" @click="deleteSelectedTasks([t.job])">删除</button>
              </div>
              <div v-else-if="t.screen" class="row-actions">
                <button class="btn sm secondary" @click="openTaskDetail(t)">{{t.screen.phase==='待复核'?'复核':'查看'}}</button>
                <span v-if="t.screen.stopping" class="muted">保存中</span>
                <template v-else>
                  <button v-if="!t.screen.phase&&t.state==='running'" class="btn sm secondary" @click="controlScreen(t,'pause')">暂停</button>
                  <button v-if="t.screen.resumable||(t.state==='failed'&&savedScans[t.job]?.frames!=null)" class="btn sm" @click="controlScreen(t,'resume')">{{t.state==='failed'?'从断点继续':'继续扫描'}}</button>
                  <button v-else-if="t.screen.legacy_resume" class="btn sm" @click="controlScreen(t,'continue_remaining')">续扫剩余</button>
                  <button v-if="!t.screen.phase&&['running','queued','paused'].includes(t.state)" class="btn sm secondary" @click="controlScreen(t,'stop')">{{t.state==='queued'?'取消排队':t.state==='paused'?'结束并复核':'停止'}}</button>
                </template>
                <button v-if="['done','failed','stopped'].includes(t.state)" class="btn sm secondary" style="color:var(--danger)" :disabled="deletingBatch" @click="deleteSelectedTasks([t.job])">删除</button>
              </div>
              <div v-else class="row-actions">
                <button
                  v-if="t.state === 'running' || t.state === 'queued'"
                  type="button"
                  class="btn sm secondary"
                  style="color: #F5B84B; border-color: rgba(245, 184, 75, 0.45)"
                  :disabled="pausingJob === t.job"
                  title="暂停当前任务（保留全部进度，可随时继续）"
                  @click.stop="onTogglePause(t)"
                >
                  暂停
                </button>
                <button
                  v-else-if="t.state === 'paused'"
                  type="button"
                  class="btn sm"
                  :disabled="pausingJob === t.job"
                  title="从暂停断点继续执行"
                  @click.stop="onTogglePause(t)"
                >
                  继续
                </button>

                <router-link
                  v-if="t.module === 'CLEAN'"
                  class="btn sm secondary"
                  :to="{path:'/cleaning',query:{pool_id:t.job}}"
                >
                  查看
                </router-link>
                <router-link
                  v-else-if="isShortfall(t)"
                  class="btn sm secondary"
                  :to="`/workbench?parent=${encodeURIComponent(t.job)}`"
                >
                  补齐
                </router-link>
                <button
                  v-else
                  type="button"
                  class="btn sm secondary"
                  @click.stop="openResult(t)"
                >查看</button>

                <button
                  type="button"
                  class="icon-btn"
                  title="更多操作"
                  @click.stop="toggleMenu($event, t.job)"
                >
                  <SvgIcon name="more" :size="15" />
                </button>

                <Teleport to="body">
                  <div
                    v-if="openMenuJob === t.job"
                    class="dropdown-menu"
                    :style="{ position: 'fixed', top: menuPos.top + 'px', left: menuPos.left + 'px', right: 'auto', zIndex: 2000 }"
                    @click.stop
                  >
                  <router-link :to="`/results/${encodeURIComponent(t.job)}`">查看结果与诊断</router-link>
                  <router-link :to="`/quality/${encodeURIComponent(t.job)}`">查看数据质量报告</router-link>
                  <button type="button" @click="openTaskDetail(t)">五维状态与路径详情</button>
                  <div class="menu-sep" />
                  <router-link
                    :to="`/workbench?copy_job=${encodeURIComponent(t.job)}&module=${t.module.toLowerCase()}`"
                  >
                    复制配置新建任务
                  </router-link>
                  <router-link
                    v-if="t.module === 'TSR'"
                    :to="`/workbench?parent=${encodeURIComponent(t.job)}`"
                  >
                    按父任务补齐缺额
                  </router-link>
                  <button v-if="t.outputJob" type="button" @click="openDelivery([t.outputJob])">数据交付与导出</button>
                  <button v-if="t.source" type="button" @click="ui.copyText(t.source, '源数据路径'); openMenuJob = ''">
                    复制源数据路径
                  </button>
                  <button
                    v-if="t.state === 'running' || t.state === 'queued' || t.state === 'paused'"
                    type="button"
                    @click="onTogglePause(t)"
                  >
                    {{ t.state === "paused" ? "继续运行任务" : "暂停任务" }}
                  </button>
                  <button
                    v-if="t.module === 'CLEAN' && (t.state === 'running' || t.state === 'paused')"
                    type="button"
                    @click="onStopCleanEarly(t)"
                  >
                    截停并归档已产出帧
                  </button>
                  <button v-if="t.module === 'TSR' && t.state === 'running'" type="button" @click="stopBatchTask(t)">
                    停止批量渲染
                  </button>
                  <div class="menu-sep" />
                    <button type="button" @click="toggleArchive(t)">
                      {{ t.archived ? "取消归档" : "归档" }}
                    </button>
                    <button
                      v-if="t.state !== 'running' && t.state !== 'queued' && (t.module !== 'CLIP' || t.state === 'paused' || t.state === 'done' || t.state === 'failed')"
                      type="button"
                      style="color: var(--danger)"
                      @click="deleteSelectedTasks([t.job])"
                    >
                      删除任务
                    </button>
                  </div>
                </Teleport>
              </div>
            </td>
          </tr>

          <tr v-if="!filtered.length">
            <td colspan="9" class="empty">
              {{ store.loading ? "加载中…" : "暂无任务" }}
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="pager">
      <span>
        共 <b>{{ filtered.length }}</b> 条任务 · 当前第 {{ page }} / {{ pageCount }} 页（每页 {{ pageSize }} 条）
      </span>
      <div class="pager-btns">
        <button type="button" class="btn sm ghost" :disabled="page <= 1" @click="page = Math.max(1, page - 1)">
          上一页
        </button>
        <button
          type="button"
          class="btn sm ghost"
          :disabled="page >= pageCount"
          @click="page = Math.min(pageCount, page + 1)"
        >
          下一页
        </button>
      </div>
    </div>

    <!-- 右侧滑出任务详情抽屉 (§8.1 五维独立状态 + 可读重命名 + 缺额补齐) -->
    <SlideDrawer :open="deliveryOpen" title="数据交付" :subtitle="deliverySelection.length ? '选中 '+deliverySelection.length+' 项仿真产出' : '交付任务记录'" @close="deliveryOpen=false">
      <div v-if="deliverySelection.length" class="panel" style="padding:14px">
        <label>目标目录</label><input v-model="deliveryPath" style="width:100%;margin:8px 0" placeholder="/mnt/Data_Platform/delivery 或网盘路径" />
        <label>交付模式</label><select v-model="deliveryMode" style="width:100%;margin:8px 0"><option value="preview">预览包</option><option value="formal">正式训练包（后端预检）</option><option value="camera">正式交付 · 单相机专项</option></select>
        <p v-if="deliveryMode==='camera'">仅用于标牌检测、单相机三维目标或车道线分割。逐帧校验原始标注和仿真结果，不含合成雷达回波。</p>
        <div class="muted" style="max-height:120px;overflow:auto">{{deliverySelection.join('、')}}</div>
        <button class="btn" :disabled="deliveryBusy" style="margin-top:12px" @click="submitDelivery">{{deliveryBusy?'提交中…':'提交交付任务'}}</button>
      </div>
      <section v-for="j in store.deliveryJobs" :key="j.id" class="panel" style="padding:12px;margin-top:10px">
        <strong>{{j.state==='done'?'已完成':j.state==='failed'?'失败':j.state==='running'?'处理中':'排队中'}} · {{j.results.length}} / {{j.items.length}}</strong>
        <div class="muted" style="overflow-wrap:anywhere">{{j.target}}/delivery_{{j.id}}</div>
        <small v-if="j.error" style="color:var(--danger)">{{j.error}}</small>
      </section>
      <p v-if="!deliverySelection.length&&!store.deliveryJobs.length" class="muted">请在任务列表勾选仿真产出后提交交付。</p>
    </SlideDrawer>

    <SlideDrawer
      :open="Boolean(selectedJob)"
      :title="selectedTaskRow?.displayName || selectedJob"
      :subtitle="selectedJob"
      width="560px"
      @close="selectedJob = ''"
    >

      <!-- 可读任务名称编辑 (§6.2) -->
      <section class="panel">
        <label class="field-label">可读任务名称（原始 ID 永久保留用于溯源）</label>
        <div class="path-row">
          <input v-model="editingName" placeholder="输入便于团队识别的任务名称…" />
          <button type="button" class="btn secondary" :disabled="savingName" @click="saveCustomName">
            保存名称
          </button>
        </div>
      </section>

      <!-- 五维独立状态卡 (§8.1) -->
      <section class="panel">
        <h2>五个独立生产与交付状态</h2>
        <div v-if="store.detailLoading && !selectedDetail" class="muted">正在读取任务详情…</div>
        <div v-else class="kv-grid">
          <div class="kv-item">
            <span>1. 运行状态</span>
            <div>
              <span class="badge" :class="selectedDetail?.statuses?.run || selectedTaskRow?.state || 'neutral'">
                {{ stateCn(selectedDetail?.statuses?.run || selectedTaskRow?.state) }}
              </span>
            </div>
          </div>
          <div class="kv-item">
            <span>2. 配额状态</span>
            <div>
              <span class="badge" :class="selectedDetail?.statuses?.quota || 'neutral'">
                {{ stateCn(selectedDetail?.statuses?.quota) }}
              </span>
            </div>
          </div>
          <div class="kv-item">
            <span>3. 质量状态</span>
            <div>
              <span class="badge" :class="selectedDetail?.statuses?.quality || 'neutral'">
                {{ stateCn(selectedDetail?.statuses?.quality) }}
              </span>
            </div>
          </div>
          <div class="kv-item">
            <span>4. 标注状态</span>
            <div>
              <span class="badge" :class="selectedDetail?.statuses?.annotation || 'neutral'">
                {{ stateCn(selectedDetail?.statuses?.annotation) }}
              </span>
            </div>
          </div>
          <div class="kv-item">
            <span>5. 交付状态</span>
            <div>
              <span class="badge neutral">
                {{ stateCn(selectedDetail?.statuses?.delivery || "not_exported") }}
              </span>
            </div>
          </div>
          <div class="kv-item">
            <span>正式训练资格</span>
            <div>
              <span class="badge" :class="selectedDetail?.training_eligible ? 'success' : 'warn'">
                {{ selectedDetail?.training_eligible ? "符合训练准入" : "受限 / 需人工复核" }}
              </span>
            </div>
          </div>
        </div>
      </section>

      <!-- 产出、版本与路径元数据 -->
      <section class="panel">
        <h2>版本快照与数据追溯</h2>
        <div class="kv-grid">
          <div class="kv-item">
            <span>算法 / 渲染器版本</span>
            <b class="mono">{{ selectedDetail?.version || selectedDetail?.renderer || "平台默认版本" }}</b>
          </div>
          <div class="kv-item">
            <span>国家 / 数据集模板</span>
            <b>{{ countryLabel(selectedDetail?.country || selectedTaskRow?.country) }} · {{ selectedDetail?.dataset || "常规任务" }}</b>
          </div>
          <div class="kv-item">
            <span>有效图片 / 帧数</span>
            <b class="mono">{{ selectedDetail?.n ?? selectedTaskRow?.frames ?? "—" }}</b>
          </div>
          <div class="kv-item">
            <span>自动质检通过率</span>
            <b class="mono">{{ pct(selectedDetail?.auto_qc_rate) }}</b>
          </div>
          <div v-if="selectedDetail?.targets_planned != null" class="kv-item">
            <span>目标配额 (实际 / 计划)</span>
            <b class="mono">{{ selectedDetail.targets_actual ?? 0 }} / {{ selectedDetail.targets_planned }}</b>
          </div>
          <div v-if="selectedDetail?.quota_gap != null" class="kv-item">
            <span>配额缺口</span>
            <b class="mono" :style="{ color: selectedDetail.quota_gap > 0 ? 'var(--warn)' : 'var(--success)' }">
              {{ selectedDetail.quota_gap }}
            </b>
          </div>
          <div v-if="selectedDetail?.parent_job_id || selectedTaskRow?.parent_job" class="kv-item wide">
            <span>关联父任务</span>
            <b class="mono">{{ selectedDetail?.parent_job_id || selectedTaskRow?.parent_job }}</b>
          </div>
          <div class="kv-item wide">
            <span>源数据路径</span>
            <div style="display: flex; align-items: center; gap: 6px">
              <b class="mono break" style="font-size: 11.5px">
                {{ selectedDetail?.source_root || selectedDetail?.source_path || selectedTaskRow?.source || "—" }}
              </b>
              <button
                v-if="selectedDetail?.source_root || selectedTaskRow?.source"
                type="button"
                class="icon-btn"
                title="复制路径"
                @click="ui.copyText(String(selectedDetail?.source_root || selectedTaskRow?.source), '数据路径')"
              >
                <SvgIcon name="copy" :size="13" />
              </button>
            </div>
          </div>
        </div>

        <div v-if="selectedTaskRow?.error" class="alert-box danger" style="margin-top: 12px; margin-bottom: 0">
          <SvgIcon name="alert" :size="15" />
          <span class="break">{{ selectedTaskRow.error }}</span>
          <button type="button" class="link-btn" @click="ui.copyText(selectedTaskRow.error || '', '错误信息')">复制</button>
        </div>

        <!-- 缺额明细与一键补齐 -->
        <div
          v-if="selectedDetail?.quota_shortfall && Object.keys(selectedDetail.quota_shortfall).length"
          style="margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--border-subtle)"
        >
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px">
            <span class="muted">缺额类别明细：</span>
            <router-link
              class="btn sm secondary"
              :to="`/workbench?parent=${encodeURIComponent(selectedJob)}`"
            >
              前往工作台补齐缺额
            </router-link>
          </div>
          <div class="asset-tags">
            <span
              v-for="(gap, cls) in selectedDetail.quota_shortfall"
              :key="cls"
              class="badge warn mono"
            >
              {{ cls }}: -{{ gap }}
            </span>
          </div>
        </div>
      </section>

      <template #footer>
        <router-link
          class="btn ghost"
          :to="`/workbench?copy_job=${encodeURIComponent(selectedJob)}&module=${(selectedTaskRow?.module || 'tsr').toLowerCase()}`"
        >
          复制配置重跑
        </router-link>
        <router-link class="btn secondary" :to="`/quality/${encodeURIComponent(selectedJob)}`">
          数据质量报告
        </router-link>
        <router-link class="btn" :to="`/results/${encodeURIComponent(selectedJob)}`">
          打开结果与诊断查看器
        </router-link>
      </template>
    </SlideDrawer>
  </div>
</template>

<style scoped>
.mining-queue{padding:14px 16px;margin:12px 0;font-size:13px}
.mining-slots{max-height:230px;overflow:auto;margin-top:8px}
.mining-slot{display:grid;grid-template-columns:88px minmax(120px,1fr) 18% minmax(150px,auto);align-items:center;gap:10px;padding:8px 0;border-top:1px solid var(--border);overflow-wrap:anywhere}
.mining-slot progress{width:100%;accent-color:#249bdc}
.mining-slot small{display:block;color:var(--text-muted)}
.mining-slot .gpu-alert{background:#fff2c7;color:#704700;border-left:3px solid #d99000;padding:6px 9px;margin-top:4px;border-radius:3px}
@media(max-width:740px){.mining-slot{grid-template-columns:90px 1fr}}
</style>
