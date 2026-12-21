<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useUiStore } from "../stores/ui";
import SlideDrawer from "../components/SlideDrawer.vue";
import SvgIcon from "../components/SvgIcon.vue";

interface MiningProject {
  id: number;
  name: string;
  display_name: string;
  asset_count: number;
}

interface DistItem {
  name: string;
  count: number;
}

interface CleanPool {
  pool_id: string;
  name: string;
  project: string;
  module: "TSR" | "OBJ" | "GND";
  country: string;
  state?: string;
  target_frames?: number;
  target_clips?: number;
  clip_count?: number;
  reference_clip_uid?: string;
  error?: string;
  frame_count: number;
  scanned_count: number;
  dedup_dropped: number;
  dedup_ratio: number;
  quality_dropped: number;
  quality_summary?: {
    scanned_count: number;
    dedup_dropped: number;
    dedup_ratio: number;
    quality_dropped: number;
    valid_count: number;
    day_missing?: number;
    night_missing?: number;
    deep_night?: number;
    detection_stats?: { cache_hits?: number; inferred?: number };
    time_dist?: DistItem[];
    res_dist?: DistItem[];
  } | null;
  common_dir: string;
  manifest_path: string;
  created_at: number;
}

interface BoxItem {
  engine: string;
  label: string;
  confidence: number;
  box: [number, number, number, number];
}

interface SampleFrame {
  asset_id: string;
  clip_uid?: string;
  clip_frame?: number;
  source_video?: string;
  path: string;
  name: string;
  width: number;
  height: number;
  time_tag: string;
  weather_tag: string;
  boxes: BoxItem[];
}

interface ProjectStats {
  project: string;
  total_assets: number;
  sampled: number;
  sign_frames: number;
  time_dist: DistItem[];
  weather_dist: DistItem[];
  label_dist: DistItem[];
  res_dist: DistItem[];
  samples: SampleFrame[];
}

const router = useRouter();
const route = useRoute();
const ui = useUiStore();

const createDrawerOpen = ref(false);
function openRawImport() {
  createDrawerOpen.value = true;
}
const poolQuery = ref("");
const sourceMode = ref<"clip" | "mining_project" | "raw_dir">("clip");
const clipProjects = ref<{project:string}[]>([]);
const clipProject = ref("");
const dimensions = ref<Record<string,{val:string;n:number}[]>>({});
const tagFilters = ref<[string,string][]>([]);
const dimensionNames: Record<string,string> = {time:"时段",weather:"天气",scene:"道路场景",objects:"交通参与者",events:"事件",traffic_sign:"交通标志",road_shape:"道路形态",road_surface:"路面",junction:"路口",static_obstacles:"静态障碍物"};
const filterDim = ref("time");
const candidateCount = ref<number|null>(null);
const filterError = ref("");
let filterRequest = 0;
watch(clipProject, async project => {
  tagFilters.value=[];
  dimensions.value={};
  if(!project)return;
  const region=project.split(/[_-]/)[0].toUpperCase();
  if(availableCountries.value.includes(region))country.value=region;
  try {
    const d=await fetch("/api/clip-flow?"+new URLSearchParams({project,all_dims:"1",scope:"accepted"})).then(r=>r.json());
    if(project===clipProject.value&&d.ok)dimensions.value=d.dimensions||{};
  } catch { /* count request reports availability separately */ }
});
watch([clipProject,tagFilters],async ([project])=>{
  const request=++filterRequest;
  candidateCount.value=null;filterError.value="";
  if(!project)return;
  try {
    const d=await fetch("/api/clip-flow/production-count?"+new URLSearchParams({project,tag_filters:JSON.stringify(tagFilters.value)})).then(r=>r.json());
    if(request!==filterRequest)return;
    if(!d.ok)throw new Error(d.error);
    candidateCount.value=d.count;
  } catch(e) { if(request===filterRequest)filterError.value=String((e as Error).message||e); }
},{deep:true});
function toggleTag(dim:string,val:string) {
  const found=tagFilters.value.findIndex(x=>x[0]===dim&&x[1]===val);
  if(found>=0)tagFilters.value=tagFilters.value.filter((_,i)=>i!==found);
  else if(tagFilters.value.length<30)tagFilters.value=[...tagFilters.value,[dim,val]];
}
const maxClips=ref(10);
const clipDayQuota=ref(0), clipNightQuota=ref(0);
const advancedOpen = ref(false);
const loading = ref(false);
const submitting = ref(false);

const totalAssets = ref(0);
const projects = ref<MiningProject[]>([]);
const pools = ref<CleanPool[]>([]);

// Drawer & modal state
const inspectPool = ref<CleanPool | null>(null);
const inspectSamples = ref<SampleFrame[]>([]);
const inspectPage = ref(1);
const inspectPageSize = 48;
const inspectTotalPages = ref(1);
const inspectFilteredTotal = ref(0);
const inspectTimeFilter = ref<"" | "day" | "night">("");
const inspectLoading = ref(false);

const previewFrame = ref<SampleFrame | null>(null);
const showBoxes = ref(true);
const tsrOnlyBoxes = ref(true);

// Form state
const selectedProject = ref("");
const rawDir = ref("");
const targetModule = ref<"TSR" | "OBJ" | "GND">("TSR");
const moduleName = computed(()=>({TSR:"交通标牌",OBJ:"三维目标",GND:"道路标线"}[targetModule.value]));
function chooseModule(module:"TSR"|"OBJ"|"GND") {
  if(targetModule.value===module)return;
  targetModule.value=module;
  ui.setActiveModule(module==="OBJ"?"obj":module==="GND"?"gnd":"tsr");
  if(module!=="TSR"){
    sourceMode.value="clip";
    clipSelection.value=null;
  }
}
function chooseSource(mode:"clip"|"mining_project"|"raw_dir") {
  if(sourceMode.value===mode)return;
  sourceMode.value=mode;
  clipSelection.value=null;
  if(mode==="clip") { stride.value=1;incremental.value=false;dayQuota.value=0;nightQuota.value=0; }
  else { stride.value=2;incremental.value=true;dayQuota.value=500;nightQuota.value=500; }
}
function chooseClips(){
  router.push({path:"/cleaning",query:{tab:"clips",project:clipProject.value,production:targetModule.value}});
}
function openSensorPath(){
  if(!rawDir.value.trim())return;
  router.push({path:"/workbench",query:{module:targetModule.value.toLowerCase(),source:rawDir.value.trim(),country:country.value}});
}
const country = ref("FI");
const poolName = ref("");
const keyword = ref("");
const stride = ref(1);
const dedupThreshold = ref(3);
const qualityPreset = ref<"balanced" | "high_yield" | "strict">("balanced");
watch(qualityPreset, preset => {
  dedupThreshold.value = { balanced: 3, high_yield: 2, strict: 5 }[preset];
});
const availableCountries = ref<string[]>([]);
const regionNames = new Intl.DisplayNames(["zh-CN"], { type: "region" });
async function loadCountries() {
  const res = await fetch("/api/tsr/library");
  if (!res.ok) throw new Error("素材库不可用");
  const body = await res.json();
  availableCountries.value = body.countries
    .filter((entry: { country: string; count: number }) =>
      /^[A-Z]{2}$/.test(entry.country) && entry.count > 0)
    .map((entry: { country: string }) => entry.country);
}

async function validCountry(code: string) {
  if (!availableCountries.value.includes(code)) {
    try { await loadCountries(); }
    catch { ui.toast("读取素材库失败，请重试", "warn"); return false; }
  }
  if (availableCountries.value.includes(code)) return true;
  ui.toast("目标国家没有可用素材，请选择已有素材的国家重新建池", "warn");
  return false;
}

const maxFrames = ref(500);
const dayQuota = ref(0);
const nightQuota = ref(0);
const requireTsr = ref(true);
const dedup = ref(true);
const incremental = ref(false);

let pollTimer: number | null = null;

const hasRunningPool = computed(() => pools.value.some((p) => p.state === "running" || p.state === "paused"));
const runningPoolCount = computed(() => pools.value.filter((p) => p.state === "running").length);
const totalDeliveredFrames = computed(() =>
  pools.value.reduce((acc, p) => acc + (p.state === "done" ? p.frame_count || 0 : 0), 0)
);
const filteredPools = computed(() => {
  const q = poolQuery.value.trim().toLowerCase();
  if (!q) return pools.value;
  return pools.value.filter((p) =>
    `${p.name} ${p.pool_id} ${p.project} ${p.module} ${p.country}`.toLowerCase().includes(q)
  );
});

function isTsrBox(b: BoxItem): boolean {
  const s = `${b.label || ""} ${b.engine || ""}`.toLowerCase();
  return (
    s.includes("sign") ||
    s.includes("tsr") ||
    s.includes("stop") ||
    s.includes("limit") ||
    s.includes("标牌") ||
    s.includes("标志")
  );
}

function tsrBoxCount(sf: SampleFrame): number {
  return (sf.boxes || []).filter(isTsrBox).length;
}

const visiblePreviewBoxes = computed(() => {
  if (!previewFrame.value) return [];
  const all = previewFrame.value.boxes || [];
  return tsrOnlyBoxes.value ? all.filter(isTsrBox) : all;
});

function formatNum(n: number): string {
  if (n >= 10000) return `${(n / 10000).toFixed(1)}w`;
  return String(n);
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

function barPct(count: number, list: DistItem[]): string {
  const max = Math.max(1, ...list.map((x) => x.count));
  return `${Math.max(6, Math.round((count / max) * 100))}%`;
}

function thumbUrl(path: string, max = 400): string {
  return `/api/mining/thumb?path=${encodeURIComponent(path)}&max=${max}`;
}

function poolProgressPct(p: CleanPool): number {
  if (p.state === "done") return 100;
  if (p.state === "failed") return 100;
  const t = Math.max(1, p.target_clips || p.target_frames || 1);
  return Math.max(2, Math.min(99.99, Number((((p.target_clips?p.clip_count||0:p.frame_count) / t) * 100).toFixed(2))));
}
function quotaGap(p: CleanPool): number {
  return p.state==="done" ? Math.max(0,(p.target_clips||p.target_frames||0)-(p.target_clips?p.clip_count||0:p.frame_count)) : 0;
}

function poolProgressLabel(p: CleanPool): string {
  if (p.state === "done") return "100.00%";
  const t = Math.max(1, p.target_clips || p.target_frames || 1);
  const pct = Math.min(99.99, Math.max(0, ((p.target_clips?p.clip_count||0:p.frame_count) / t) * 100));
  return `${pct.toFixed(2)}%`;
}

async function fetchPoolsOnly() {
  try {
    const pl = await fetch("/api/mining/pools").then((r) => r.json());
    pools.value = Array.isArray(pl.pools) ? pl.pools : [];
  } catch {
    // ignore
  }
}

async function fetchAll(force = false) {
  loading.value = true;
  try {
    const [pr, pl, cp] = await Promise.all([
      fetch(`/api/mining/projects${force ? "?force=1" : ""}`).then((r) => r.json()),
      fetch("/api/mining/pools").then((r) => r.json()),
      fetch("/api/clip-flow?page=1").then(r=>r.json()).catch(()=>({projects:[]})),
    ]);
    totalAssets.value = Number(pr.total_assets || 0);
    projects.value = Array.isArray(pr.projects) ? pr.projects.filter((p:MiningProject)=>p.asset_count>0&&!/^E2E_SI_/i.test(p.name)) : [];
    clipProjects.value = Array.isArray(cp.projects) ? cp.projects : [];
    if(!clipProject.value)clipProject.value=clipProjects.value.find(p=>p.project===cp.project)?.project||clipProjects.value[0]?.project||"";
    if (!selectedProject.value && projects.value.length > 0) {
      const eu = projects.value.find((p) => p.name.includes("欧洲")) || projects.value[0];
      selectedProject.value = eu.name;
    }
    pools.value = Array.isArray(pl.pools) ? pl.pools : [];
  } catch (e) {
    ui.toast(`加载索引失败：${String((e as Error).message || e)}`, "error");
  } finally {
    loading.value = false;
  }
}

const clipSelection = ref<{project:string;ids:string[]}|null>(null);
function useClips(project:string,ids:string[]) {
  sourceMode.value="clip";
  clipProject.value=project;
  const region=project.split(/[_-]/)[0].toUpperCase();
  if(/^[A-Z]{2}$/.test(region)&&availableCountries.value.includes(region))country.value=region;
  clipSelection.value={project,ids};
  targetModule.value="TSR";
  dayQuota.value=0;
  nightQuota.value=0;
  requireTsr.value=true;
  stride.value=1;
  incremental.value=false;
  createDrawerOpen.value=true;
}
async function submitClean() {
  if(sourceMode.value==="clip"&&!clipProject.value){ui.toast("请选择 Clip 项目", "warn");return;}
  if (targetModule.value === "TSR" && !(await validCountry(country.value))) return;
  if (submitting.value) return;
  const isCustomDir = sourceMode.value === "raw_dir";
  if (isCustomDir && !rawDir.value.trim()) {
    ui.toast("请输入自定义目录路径", "warn");
    return;
  }
  submitting.value = true;
  try {
    const url = isCustomDir ? "/api/mining/analyze_dir" : "/api/mining/clean";
    const body = isCustomDir
      ? {
          source_dir: rawDir.value.trim(),
          module: targetModule.value,
          country: country.value,
          name: poolName.value.trim(),
          stride: stride.value,
          dedup_threshold: dedup.value ? dedupThreshold.value : 0,
          day_quota: dayQuota.value,
          night_quota: nightQuota.value,
          max_frames: maxFrames.value,
          require_tsr: requireTsr.value,
          incremental: incremental.value,
          quality_preset: qualityPreset.value,
        }
      : {
          project: sourceMode.value==="clip" ? clipProject.value : selectedProject.value,
          clip_ids: clipSelection.value?.ids,
          project_selection: sourceMode.value==="clip"&&!clipSelection.value,
          tag_filters: sourceMode.value==="clip"&&!clipSelection.value ? tagFilters.value : undefined,
          module: targetModule.value,
          country: country.value,
          name: poolName.value.trim(),
          keyword: keyword.value.trim(),
          stride: stride.value,
          max_frames: targetModule.value==="TSR"?maxFrames.value:maxClips.value,
          day_quota: targetModule.value==="TSR"?dayQuota.value:clipDayQuota.value,
          night_quota: targetModule.value==="TSR"?nightQuota.value:clipNightQuota.value,
          require_tsr: requireTsr.value,
          dedup: dedup.value,
          dedup_threshold: dedup.value ? dedupThreshold.value : 0,
          incremental: incremental.value,
          quality_preset: qualityPreset.value,
        };
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "提交失败");
    ui.toast(`清洗任务已启动（${d.pool_id}）`, "success");
    poolName.value = "";
    clipSelection.value = null;
    createDrawerOpen.value = false;
    await fetchPoolsOnly();
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  } finally {
    submitting.value = false;
  }
}

async function fetchPoolPage(poolId: string, page = 1, tf: "" | "day" | "night" = inspectTimeFilter.value) {
  inspectLoading.value = true;
  try {
    const qs = new URLSearchParams({
      id: poolId,
      page: String(page),
      page_size: String(inspectPageSize),
      time_filter: tf,
    });
    const r = await fetch(`/api/mining/pool?${qs.toString()}`);
    const d = await r.json();
    if (d.ok && d.pool) {
      inspectPage.value = Number(d.pool.page || 1);
      inspectTotalPages.value = Number(d.pool.total_pages || 1);
      inspectFilteredTotal.value = Number(d.pool.filtered_total ?? d.pool.frame_count ?? 0);
      inspectSamples.value = (d.pool.sample_frames || []).map((f: any) => ({
        asset_id: f.asset_id || f.path,
        path: f.path,
        name: f.name || String(f.path || "").split("/").pop() || "",
        width: f.width || 0,
        height: f.height || 0,
        time_tag: f.time_tag || "已检",
        weather_tag: f.weather_tag || "原图",
        boxes: f.boxes || [],
      }));
    }
  } finally {
    inspectLoading.value = false;
  }
}

async function openPoolConfirm(pool: CleanPool) {
  inspectPool.value = pool;
  inspectTimeFilter.value = "";
  inspectPage.value = 1;
  inspectSamples.value = [];
  await fetchPoolPage(pool.pool_id, 1, "");
}

function setInspectTimeFilter(tf: "" | "day" | "night") {
  inspectTimeFilter.value = tf;
  if (inspectPool.value) fetchPoolPage(inspectPool.value.pool_id, 1, tf);
}

function stepPreviewFrame(delta: number) {
  if (!previewFrame.value) return;
  const list = inspectSamples.value;
  const idx = list.findIndex((x) => x.path === previewFrame.value?.path);
  if (idx < 0) return;
  const next = list[idx + delta];
  if (next) previewFrame.value = next;
}

async function sendToWorkbench(pool: CleanPool) {
  const mod = (pool.module || "TSR").toLowerCase() as "tsr" | "obj" | "gnd";
  if (mod === "tsr" && !(await validCountry(pool.country))) return;
  ui.setActiveModule(mod);
  router.push({
    path: "/workbench",
    query: {
      module: mod,
      source: pool.common_dir || pool.manifest_path,
      country: pool.country || "FI",
      pool_id: pool.pool_id,
      clip_uid: pool.reference_clip_uid,
      sensor_pool_id: pool.target_clips ? pool.pool_id : undefined,
      sensor_clip_count: pool.clip_count,
    },
  });
}

async function deletePool(pool: CleanPool) {
  if (!window.confirm(`删除清洗池「${pool.name}」？（仅删除索引，不删原图）`)) return;
  try {
    const r = await fetch("/api/mining/pool/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pool_id: pool.pool_id }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "删除失败");
    if (inspectPool.value?.pool_id === pool.pool_id) inspectPool.value = null;
    ui.toast("已删除清洗池", "info");
    await fetchPoolsOnly();
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  }
}

function onKeyDown(e: KeyboardEvent) {
  if (!previewFrame.value) return;
  if (e.key === "Escape") previewFrame.value = null;
  else if (e.key === "ArrowLeft") stepPreviewFrame(-1);
  else if (e.key === "ArrowRight") stepPreviewFrame(1);
}

onMounted(async () => {
  const mod=String(route.query.module || ui.activeModule).toUpperCase();
  chooseModule(route.query.selection || route.query.project ? "TSR" : mod==="OBJ"?"OBJ":mod==="GND"?"GND":"TSR");
  createDrawerOpen.value=!route.query.pool_id && !route.query.pools;
  void loadCountries().catch(() => ui.toast("素材库加载失败，提交时将重试", "warn"));
  await fetchAll(false);
  const poolId = String(route.query.pool_id || "");
  if (poolId) {
    const pool = pools.value.find((item) => item.pool_id === poolId);
    if (pool) await openPoolConfirm(pool);
    else ui.toast("未找到该清洗池，可能已被删除", "warn");
  }
  if (route.query.selection === "warehouse") {
    try {
      const selection = JSON.parse(sessionStorage.getItem("warehouse-clip-selection") || "null");
      if (selection?.project && Array.isArray(selection.ids) && selection.ids.length) {
        useClips(selection.project, selection.ids);
        sessionStorage.removeItem("warehouse-clip-selection");
      }
    } catch (e) { ui.toast("选段读取失败，请返回场景清洗重新选择", "warn"); }
  }
  const qProj = String(route.query.project || "");
  if (qProj) {
    selectedProject.value = qProj;
    sourceMode.value="mining_project";
    if (String(route.query.create || "") === "1") {
      createDrawerOpen.value = true;
    }
  }
  window.addEventListener("keydown", onKeyDown);
  pollTimer = window.setInterval(() => {
    if (!document.hidden && hasRunningPool.value) {
      fetchPoolsOnly();
    }
  }, 3000);
});

onUnmounted(() => {
  window.removeEventListener("keydown", onKeyDown);
  if (pollTimer) window.clearInterval(pollTimer);
});
</script>

<template>
  <div class="page">
    <!-- 简洁高级顶栏 -->
    <div class="page-head">
      <div style="display: flex; align-items: center; gap: 14px">
        <h1>仿真工作台</h1>
        <div class="tabs"><button class="active">准备数据</button>
          <button @click="router.push({path:'/workbench',query:{module:targetModule.toLowerCase()}})">新建仿真</button></div>
        <span class="tag-pill">{{ pools.length }} 个清洗池</span>
      </div>
      <div class="head-actions">
        <button type="button" class="btn secondary" :disabled="loading" @click="fetchAll(true)">
          <SvgIcon name="refresh" :size="14" />
          <span>{{ loading ? "同步中…" : "刷新" }}</span>
        </button>
        <button type="button" class="btn" v-if="!createDrawerOpen" @click="openRawImport">
          <SvgIcon name="plus" :size="15" />
          <span>准备生产数据</span>
        </button>
      </div>
    </div>

    <!-- 点击全展开：全宽新建清洗池面板 -->
    <div
      v-if="createDrawerOpen"
      class="panel"
      style="padding: 18px 20px; display: flex; flex-direction: column; gap: 14px; border-color: rgba(50, 125, 245, 0.4)"
    >
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div>
          <strong style="font-size: 15px">准备生产数据</strong>
          <span class="muted" style="font-size: 12px; margin-left: 10px">统一生产感知 · 先选生产用途，再选数据</span>
        </div>
        <button type="button" class="btn sm secondary" @click="createDrawerOpen = false">收起</button>
      </div>
      <div class="clean-module-grid">
        <button v-for="m in (['TSR','OBJ','GND'] as const)" :key="m" type="button" class="clean-module-choice" :class="{active:targetModule===m}" @click="chooseModule(m)">
          <strong>{{m}} · {{ {TSR:'交通标牌',OBJ:'三维目标',GND:'道路标线'}[m] }}</strong>
          <small>{{ {TSR:'筛选可替换标牌帧，建立清洗池',OBJ:'选完整片段，校验相机标定与点云',GND:'选完整片段，校验道路、标定与点云'}[m] }}</small>
        </button>
      </div>
      <div class="clean-source-tabs">
        <button class="btn secondary" :class="{active:sourceMode==='clip'}" @click="chooseSource('clip')">Clip 数据</button>
        <button v-if="targetModule==='TSR'" class="btn secondary" :class="{active:sourceMode==='mining_project'}" @click="chooseSource('mining_project')">原始索引</button>
        <button class="btn secondary" :class="{active:sourceMode==='raw_dir'}" @click="chooseSource('raw_dir')">指定目录</button>
      </div>

      <div style="display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px">
        <div v-if="sourceMode==='clip'" class="clean-source-field" style="grid-column: span 3">
          <span class="muted">Clip 项目</span>
          <div class="clean-source-line"><select v-model="clipProject" :disabled="!!clipSelection" aria-label="Clip 项目"><option v-for="p in clipProjects" :key="p.project" :value="p.project">{{p.project}}</option></select>
            <button v-if="targetModule==='TSR'" class="btn secondary" @click="chooseClips">手动选片（可选）</button>
            <span v-if="clipSelection" class="muted">已选 {{clipSelection.ids.length}} 段</span>
            <button v-if="clipSelection" class="btn sm ghost" @click="clipSelection=null">清除</button>
          </div>
        </div>
        <div v-else-if="sourceMode==='mining_project'" class="clean-source-field" style="grid-column: span 3">
          <span class="muted">原始索引项目</span>
          <select v-model="selectedProject" style="width: 100%; height: 36px">
            <option value="">全部项目（跨库 {{ formatNum(totalAssets) }} 帧）</option>
            <option v-for="p in projects" :key="p.id" :value="p.name">
              {{ p.display_name }} ({{ formatNum(p.asset_count) }} 帧)
            </option>
          </select>
        </div>
        <div v-else class="clean-source-field" style="grid-column:span 3">
          <span class="muted">{{targetModule==='TSR'?'原始图片目录':'完整多传感器片段目录'}}</span>
          <input v-model="rawDir" placeholder="/mnt/... 或网盘路径" />
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">国家 / 区域</span>
          <select v-model="country" style="width: 100%; height: 36px">
            <template v-if="targetModule === 'TSR'">
              <option v-for="cc in availableCountries" :key="cc" :value="cc">{{ regionNames.of(cc) }} {{ cc }}</option>
            </template>
            <template v-else>
            <option value="FI">芬兰 FI</option>
            <option value="DE">德国 DE</option>
            <option value="EU">欧洲 EU</option>
            <option value="CN">中国 CN</option>
            <option value="BR">巴西 BR</option>
            <option value="TH">泰国 TH</option>
            <option value="RU">俄罗斯 RU</option>
            </template>
          </select>
        </div>

        <div v-if="sourceMode==='clip'&&!clipSelection" class="clean-source-field" style="grid-column:1/-1">
          <span class="muted">标签筛选 · 跨维度同时满足，同一维度任选其一</span>
          <div class="clean-source-line" style="flex-wrap:wrap">
            <button v-for="(label,dim) in dimensionNames" :key="dim" class="btn sm secondary" :class="{active:filterDim===dim}" @click="filterDim=dim">{{label}}</button>
          </div>
          <div class="clean-source-line" style="flex-wrap:wrap;max-height:150px;overflow:auto">
            <button v-for="item in dimensions[filterDim]||[]" :key="item.val" class="btn sm secondary" :class="{active:tagFilters.some(x=>x[0]===filterDim&&x[1]===item.val)}" @click="toggleTag(filterDim,item.val)">{{item.val}} · {{item.n}}</button>
            <span v-if="!dimensions[filterDim]?.length" class="muted">此维度暂无已入库标签</span>
          </div>
          <div class="clean-source-line" style="flex-wrap:wrap">
            <button v-for="pair in tagFilters" :key="pair.join(':')" class="btn sm" @click="toggleTag(...pair)">{{dimensionNames[pair[0]]}} · {{pair[1]}} ×</button>
            <button v-if="tagFilters.length" class="btn sm ghost" @click="tagFilters=[]">清空</button>
            <span class="muted">{{filterError|| (candidateCount===null?'正在统计…':`匹配 ${candidateCount} 段已完成判定的 Clip`)}} · {{targetModule==='TSR'?'按实际合格帧建池':'建池时校验完整传感器序列'}}</span>
          </div>
        </div>
        <template v-if="targetModule==='TSR'">
        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">白天配额 (帧)</span>
          <input v-model.number="dayQuota" type="number" min="0" max="10000" step="100" style="width: 100%; height: 36px" />
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">夜晚配额 (帧)</span>
          <input v-model.number="nightQuota" type="number" min="0" max="10000" step="100" style="width: 100%; height: 36px" />
        </div>
        <div v-if="dayQuota+nightQuota===0" class="clean-source-field"><span class="muted">最多合格帧</span><input v-model.number="maxFrames" type="number" min="1" max="10000" /></div>
        <div v-if="advancedOpen" style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">抽帧步长 (Stride)</span>
          <input v-model.number="stride" type="number" min="1" max="100" style="width: 100%; height: 36px" />
        </div>

        <div v-if="advancedOpen" style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">去重阈值 (dHash 0-20)</span>
          <input v-model.number="dedupThreshold" type="number" min="0" max="20" style="width: 100%; height: 36px" />
        </div>
        </template>
        <template v-else-if="sourceMode==='clip'">
          <label class="clean-source-field"><span class="muted">白天配额（段）</span><input v-model.number="clipDayQuota" type="number" min="0" max="1000" /></label>
          <label class="clean-source-field"><span class="muted">夜晚配额（段）</span><input v-model.number="clipNightQuota" type="number" min="0" max="1000" /></label>
          <label v-if="clipDayQuota+clipNightQuota===0" class="clean-source-field"><span class="muted">目标片段数</span><input v-model.number="maxClips" type="number" min="1" max="1000" /></label>
        </template>
      </div>

      <div v-if="targetModule==='TSR'" style="display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; padding-top: 4px; border-top: 1px solid var(--border-subtle)">
        <div style="display: flex; align-items: center; gap: 14px; flex-wrap: wrap">
          <input v-model="poolName" style="width: 220px; height: 34px" placeholder="清洗池名称（可选，留空自动命名）" />
          <select v-model="qualityPreset" style="height: 34px" title="准入质量与产量平衡档位">
            <option value="balanced">生产均衡</option>
            <option value="high_yield">高产召回</option>
            <option value="strict">严苛特写</option>
          </select>
          <button class="btn sm ghost" @click="advancedOpen=!advancedOpen">{{advancedOpen?'收起高级设置':'高级设置'}}</button>
          <label v-if="advancedOpen&&sourceMode!=='clip'" style="display: flex; align-items: center; gap: 6px; font-size: 13px; cursor: pointer" title="开启后自动从上次扫描断点向后遍历，并跳过历史清洗池已入库图片">
            <input v-model="incremental" type="checkbox" />
            <span>增量遍历</span>
          </label>
          <label v-if="advancedOpen" style="display: flex; align-items: center; gap: 6px; font-size: 13px; cursor: pointer">
            <input v-model="dedup" type="checkbox" />
            <span>感知去重</span>
          </label>
        </div>
        <button type="button" class="btn" style="min-width: 180px; height: 36px" :disabled="submitting||(sourceMode==='clip'&&!clipSelection&&(!candidateCount||!!filterError))||(sourceMode==='raw_dir'&&!rawDir.trim())" @click="submitClean">
          <span>{{ submitting ? "提交中…" : "创建清洗池" }}</span>
        </button>
      </div>
      <div v-else class="clean-source-line" style="justify-content:space-between"><span class="muted">{{moduleName}}仿真需完整片段，按原始时间戳校验图像、标定和点云。</span><button v-if="sourceMode==='raw_dir'" class="btn" :disabled="!rawDir.trim()" @click="openSensorPath">进入仿真工作台</button><button v-else class="btn" :disabled="submitting||!candidateCount||!!filterError" @click="submitClean">自动筛选建池</button></div>
    </div>

    <!-- 顶部 4 格 KPI 概览卡（与任务中心视觉统一） -->
    <div class="stat-row">
      <div class="stat-card">
        <span>已建清洗池</span>
        <b>{{ pools.length }}</b>
      </div>
      <div class="stat-card warn">
        <span>运行中清洗任务</span>
        <b>{{ runningPoolCount }}</b>
      </div>
      <div class="stat-card green">
        <span>清洗合格帧</span>
        <b>{{ formatNum(totalDeliveredFrames) }}</b>
      </div>
    </div>

    <!-- TAB 1: 全宽清洗池列表（无左右挤压、无下方留白） -->
    <section class="pool-list">
      <div class="filters">
        <div class="muted" style="font-size: 12.5px">
          选择清洗池，质检后送入仿真
        </div>
        <div class="filter-right">
          <div class="search-box">
            <SvgIcon name="search" :size="14" />
            <input v-model="poolQuery" placeholder="搜索清洗池名称 / ID / 项目…" />
          </div>
        </div>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <colgroup>
            <col style="width: 18%" />
            <col style="width: 8.5%" />
            <col style="width: 11%" />
            <col style="width: 10%" />
            <col style="width: 20.5%" />
            <col style="width: 8%" />
            <col style="width: 10.5%" />
            <col style="width: 13.5%" />
          </colgroup>
          <thead>
            <tr>
              <th>清洗池名称 / ID</th>
              <th>模块</th>
              <th>来源项目</th>
              <th>状态</th>
              <th>进度</th>
              <th>去重率</th>
              <th>创建时间</th>
              <th class="col-sticky-right">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!filteredPools.length">
              <td colspan="8" class="muted" style="text-align: center; height: 110px">
                暂无清洗池，点击右上角「+ 新建清洗任务」即可发起零拷贝清洗与 TSR 标牌检测
              </td>
            </tr>
            <tr v-for="p in filteredPools" :key="p.pool_id" style="cursor: pointer" @click="openPoolConfirm(p)">
              <td>
                <div class="task-title-cell">
                  <strong :title="p.name">{{ p.name }}</strong>
                  <div class="task-id-sub mono">{{ p.pool_id }}</div>
                </div>
              </td>
              <td>
                <span class="badge" :class="p.module.toLowerCase()">{{ p.module }}</span>
              </td>
              <td :title="p.project">{{ p.project }}</td>
              <td>
                <span class="badge" :class="p.state === 'running' ? 'running' : p.state === 'paused' ? 'warn' : p.state === 'failed' ? 'failed' : 'done'">
                  <i class="status-lamp" :class="p.state === 'running' ? 'running' : p.state === 'paused' ? 'warn' : p.state === 'failed' ? 'failed' : 'done'" />
                  {{ p.state === "running" ? "运行中" : p.state === "paused" ? "已暂停" : p.state === "failed" ? "失败" : quotaGap(p)?"配额不足":"已完成" }}
                </span>
              </td>
              <td>
                <div class="progress-cell">
                  <div class="progress-meta-row mono">
                    <div class="progress-tags">
                      <span class="pm-valid">有效 <b v-if="p.target_clips">{{p.clip_count||0}}/{{p.target_clips}} 段</b><b v-else>{{ p.frame_count }}<template v-if="p.target_frames">/{{ p.target_frames }}</template></b></span>
                      <template v-if="p.scanned_count">
                        <span class="pm-sep">·</span>
                        <span class="pm-scan">已扫 <b>{{ formatNum(p.scanned_count) }}</b></span>
                      </template>
                      <span v-if="quotaGap(p)" class="muted">缺 {{quotaGap(p)}} {{p.target_clips?'段':'帧'}}</span>
                    </div>
                    <span class="pm-pct" :class="p.state === 'running' ? 'running' : p.state === 'failed' ? 'failed' : 'done'">
                      {{ poolProgressLabel(p) }}
                    </span>
                  </div>
                  <div class="progress-track" :class="p.state === 'running' ? 'running' : p.state === 'failed' ? 'failed' : 'done'">
                    <span class="progress-fill" :style="{ width: poolProgressPct(p) + '%' }"></span>
                  </div>
                </div>
              </td>
              <td class="mono" style="color: #F5B84B; font-weight: 600">
                {{ p.dedup_ratio || 0 }}%
              </td>
              <td class="mono muted">{{ formatTime(p.created_at) }}</td>
              <td class="col-sticky-right" @click.stop>
                <div class="row-actions">
                  <button type="button" class="btn sm secondary" @click="openPoolConfirm(p)">质检</button>
                  <button type="button" class="btn sm" :disabled="p.state !== 'done'" @click="sendToWorkbench(p)">送入仿真</button>
                  <button type="button" class="icon-btn" title="删除" :disabled="p.state === 'running' || p.state === 'paused'" @click="deletePool(p)">
                    <SvgIcon name="trash" :size="13" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>

    <!-- 右侧滑出：全量分页质量确认抽屉（不挤占主表格） -->
    <SlideDrawer
      :open="Boolean(inspectPool)"
      :title="inspectPool?.name || '清洗池质检'"
      :subtitle="inspectPool ? `${inspectPool.pool_id} · 共 ${inspectPool.frame_count} 帧 · 去重 ${inspectPool.dedup_ratio || 0}%` : ''"
      width="860px"
      @close="inspectPool = null"
    >
      <div v-if="inspectPool" style="display: flex; flex-direction: column; gap: 14px">
        <!-- 分布概览 + 快捷操作 -->
        <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px">
          <div style="display: flex; gap: 6px; flex-wrap: wrap">
            <template v-if="inspectPool.module === 'TSR' && inspectPool.quality_summary?.detection_stats">
              <span>夜间低亮度（&lt;48）{{ inspectPool.quality_summary.deep_night }} 帧</span>
              <span>缓存复筛 {{ inspectPool.quality_summary.detection_stats.cache_hits || 0 }} 帧</span>
              <span v-if="inspectPool.quality_summary.day_missing || inspectPool.quality_summary.night_missing">
                配额缺口 日 {{ inspectPool.quality_summary.day_missing }} / 夜 {{ inspectPool.quality_summary.night_missing }}
              </span>
            </template>
            <span v-for="t in (inspectPool.quality_summary?.time_dist || [])" :key="t.name" class="badge neutral">
              {{ t.name }} <b class="mono" style="margin-left: 4px">{{ t.count }}</b>
            </span>
            <span v-for="r in (inspectPool.quality_summary?.res_dist || [])" :key="r.name" class="badge neutral">
              {{ r.name }}
            </span>
          </div>
          <button type="button" class="btn sm" :disabled="inspectPool.state !== 'done'" @click="sendToWorkbench(inspectPool)">
            确认合格 · 送入仿真 →
          </button>
        </div>

        <!-- 昼夜筛选 + 分页 -->
        <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px">
          <div class="tabs">
            <button type="button" :class="{ active: inspectTimeFilter === '' }" @click="setInspectTimeFilter('')">全部</button>
            <button type="button" :class="{ active: inspectTimeFilter === 'day' }" @click="setInspectTimeFilter('day')">白天</button>
            <button type="button" :class="{ active: inspectTimeFilter === 'night' }" @click="setInspectTimeFilter('night')">夜晚</button>
          </div>
          <div style="display: flex; align-items: center; gap: 8px; font-size: 12px">
            <span class="muted mono">{{ inspectFilteredTotal }} 帧 · {{ inspectPage }}/{{ inspectTotalPages }} 页</span>
            <button type="button" class="btn sm secondary" :disabled="inspectPage <= 1 || inspectLoading" @click="fetchPoolPage(inspectPool.pool_id, inspectPage - 1)">上一页</button>
            <button type="button" class="btn sm secondary" :disabled="inspectPage >= inspectTotalPages || inspectLoading" @click="fetchPoolPage(inspectPool.pool_id, inspectPage + 1)">下一页</button>
          </div>
        </div>

        <div v-if="inspectLoading" class="muted" style="padding: 40px 0; text-align: center">正在加载本页原图与 TSR 标牌框…</div>
        <div v-else style="display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 8px">
          <div
            v-for="sf in inspectSamples"
            :key="sf.asset_id"
            style="background: #0D141D; border: 1px solid var(--border); border-radius: 6px; overflow: hidden; cursor: pointer"
            @click="previewFrame = sf"
          >
            <img :src="thumbUrl(sf.path, 320)" :alt="sf.name" loading="lazy" style="width: 100%; height: 92px; object-fit: cover; display: block" />
            <div style="padding: 5px 7px; font-size: 11px; display: flex; justify-content: space-between; align-items: center">
              <span class="muted">{{ sf.time_tag }}</span>
              <span v-if="tsrBoxCount(sf) > 0" class="mono" style="color: #FBBF24; font-weight: 700">TSR {{ tsrBoxCount(sf) }}</span>
              <span v-else class="mono muted">无 TSR</span>
            </div>
          </div>
        </div>
      </div>
    </SlideDrawer>

    <!-- 高清大图 + TSR 标牌叠框弹窗（支持键盘 ← → / Esc） -->
    <div
      v-if="previewFrame"
      style="position: fixed; inset: 0; background: rgba(0,0,0,0.82); backdrop-filter: blur(4px); z-index: 1400; display: flex; align-items: center; justify-content: center; padding: 24px"
      @click.self="previewFrame = null"
    >
      <div class="panel" style="width: min(1100px, 95vw); max-height: 92vh; overflow: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px">
        <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px">
          <div style="display: flex; align-items: center; gap: 8px">
            <strong>{{ previewFrame.name }}</strong>
            <router-link v-if="previewFrame.clip_uid" class="btn secondary" target="_blank" :title="previewFrame.source_video"
              :to="{path:'/cleaning',query:{tab:'clips',project:inspectPool?.project,id:previewFrame.clip_uid,frame:previewFrame.clip_frame}}">
              来源片段 · 第 {{(previewFrame.clip_frame||0)+1}} 帧
            </router-link>
            <span class="badge neutral">{{ previewFrame.time_tag }}</span>
            <span class="badge warn">TSR {{ tsrBoxCount(previewFrame) }} 框</span>
          </div>
          <div style="display: flex; align-items: center; gap: 10px">
            <button type="button" class="btn sm secondary" @click="stepPreviewFrame(-1)">← 上一帧</button>
            <button type="button" class="btn sm secondary" @click="stepPreviewFrame(1)">下一帧 →</button>
            <label style="display: flex; align-items: center; gap: 5px; font-size: 12px; cursor: pointer">
              <input v-model="tsrOnlyBoxes" type="checkbox" />
              <span>仅 TSR</span>
            </label>
            <label style="display: flex; align-items: center; gap: 5px; font-size: 12px; cursor: pointer">
              <input v-model="showBoxes" type="checkbox" />
              <span>显示框</span>
            </label>
            <button type="button" class="btn sm secondary" @click="previewFrame = null">关闭</button>
          </div>
        </div>

        <div style="position: relative; width: 100%; background: #000; border-radius: 8px; overflow: hidden">
          <img :src="thumbUrl(previewFrame.path, 1280)" :alt="previewFrame.name" style="width: 100%; display: block" />
          <svg
            v-if="showBoxes && previewFrame.width > 0 && previewFrame.height > 0"
            :viewBox="`0 0 ${previewFrame.width} ${previewFrame.height}`"
            style="position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none"
          >
            <g v-for="(b, idx) in visiblePreviewBoxes" :key="idx">
              <rect
                :x="b.box[0]"
                :y="b.box[1]"
                :width="Math.max(2, b.box[2] - b.box[0])"
                :height="Math.max(2, b.box[3] - b.box[1])"
                :fill="isTsrBox(b) ? 'rgba(251, 191, 36, 0.16)' : 'rgba(34, 197, 139, 0.10)'"
                :stroke="isTsrBox(b) ? '#FBBF24' : '#22C58B'"
                :stroke-width="isTsrBox(b) ? 4 : 2"
              />
              <text
                :x="b.box[0]"
                :y="Math.max(22, b.box[1] - 6)"
                :fill="isTsrBox(b) ? '#FBBF24' : '#22C58B'"
                font-size="22"
                font-weight="700"
              >
                {{ isTsrBox(b) ? "TSR · " : "" }}{{ b.label }} {{ (b.confidence * 100).toFixed(0) }}%
              </text>
            </g>
          </svg>
        </div>
      </div>
    </div>
  </div>
</template>

<style>
.clean-module-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.clean-module-choice{display:flex;flex-direction:column;gap:6px;text-align:left;padding:12px 14px;color:var(--text);background:var(--bg);border:1px solid var(--border);border-radius:8px;cursor:pointer;font:inherit}.clean-module-choice small{color:var(--text-muted);font-size:12px}.clean-module-choice.active{border-color:#418fff;background:rgba(59,130,246,.12)}.clean-source-tabs{display:flex;gap:8px}.clean-source-tabs .active{border-color:#418fff;background:rgba(59,130,246,.18)}.clean-source-field{display:flex;flex-direction:column;gap:6px;min-width:0;font-size:12px}.clean-source-field input,.clean-source-field select{height:36px;min-width:0}.clean-source-line{display:flex;align-items:center;gap:8px;flex-wrap:wrap}.clean-source-line select{flex:1}.clean-source-line .muted{font-size:12px}@media(max-width:760px){.clean-module-grid{grid-template-columns:1fr}}
</style>
