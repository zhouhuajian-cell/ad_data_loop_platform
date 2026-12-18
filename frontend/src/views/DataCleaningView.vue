<script setup lang="ts">
import ClipFlow from "./ClipFlow.vue";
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

const activeTab = ref<"workspace" | "analytics" | "clips">(route.query.tab==="clips"?"clips":"workspace");
const createDrawerOpen = ref(false);
function openRawImport() {
  activeTab.value = "workspace";
  createDrawerOpen.value = true;
}
const poolQuery = ref("");
const sourceMode = ref<"mining_project" | "raw_dir">("mining_project");
const loading = ref(false);
const statsLoading = ref(false);
const submitting = ref(false);

const totalAssets = ref(0);
const cacheFrames = ref(0);
const cursorCount = ref(0);
const projects = ref<MiningProject[]>([]);
const pools = ref<CleanPool[]>([]);
const stats = ref<ProjectStats | null>(null);

const sortedProjects = computed(() =>
  [...projects.value].sort((a, b) => (b.asset_count || 0) - (a.asset_count || 0))
);

const dayNightDonut = computed(() => {
  const list = stats.value?.time_dist || [];
  let day = 0;
  let night = 0;
  for (const it of list) {
    if (it.name === "白天") day += it.count;
    else night += it.count;
  }
  const total = Math.max(1, day + night);
  const dayPct = Math.round((day / total) * 1000) / 10;
  const nightPct = Math.round((100 - dayPct) * 10) / 10;
  const C = 2 * Math.PI * 46;
  return {
    day,
    night,
    total: day + night,
    dayPct,
    nightPct,
    dayStroke: `${((day / total) * C).toFixed(1)} ${C.toFixed(1)}`,
    nightStroke: `${((night / total) * C).toFixed(1)} ${C.toFixed(1)}`,
    nightOffset: -((day / total) * C),
  };
});

function projectSharePct(cnt: number): string {
  if (!totalAssets.value) return "0.0%";
  return `${Math.min(100, (cnt / totalAssets.value) * 100).toFixed(1)}%`;
}

function quickCleanProject(projName: string) {
  selectedProject.value = projName;
  activeTab.value = "workspace";
  createDrawerOpen.value = true;
}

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
const country = ref("FI");
const poolName = ref("");
const keyword = ref("");
const stride = ref(2);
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
const dayQuota = ref(500);
const nightQuota = ref(500);
const requireTsr = ref(true);
const dedup = ref(true);
const incremental = ref(true);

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
  const t = Math.max(1, p.target_frames || 1);
  return Math.max(2, Math.min(99.99, Number(((p.frame_count / t) * 100).toFixed(2))));
}

function poolProgressLabel(p: CleanPool): string {
  if (p.state === "done") return "100.00%";
  const t = Math.max(1, p.target_frames || 1);
  const pct = Math.min(99.99, Math.max(0, (p.frame_count / t) * 100));
  return `${pct.toFixed(2)}%`;
}

let statsRequest: AbortController | undefined;
async function fetchStats(projectName: string) {
  statsRequest?.abort();
  const request=statsRequest=new AbortController();
  statsLoading.value = true;
  try {
    const r = await fetch(`/api/mining/project_stats?project=${encodeURIComponent(projectName)}`, {signal:request.signal});
    const d = await r.json();
    if (!request.signal.aborted) stats.value = d.ok ? d as ProjectStats : null;
  } catch {
    if (!request.signal.aborted) stats.value = null;
  } finally {
    if (!request.signal.aborted) statsLoading.value = false;
  }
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
    const [pr, pl] = await Promise.all([
      fetch(`/api/mining/projects${force ? "?force=1" : ""}`).then((r) => r.json()),
      fetch("/api/mining/pools").then((r) => r.json()),
    ]);
    totalAssets.value = Number(pr.total_assets || 0);
    cacheFrames.value = Number(pr.cache_frames || 0);
    cursorCount.value = Number(pr.cursor_count || 0);
    projects.value = Array.isArray(pr.projects) ? pr.projects : [];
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

watch(selectedProject, (val) => {
  if (activeTab.value === "analytics" && val !== undefined) fetchStats(val);
});

watch(activeTab, (tab) => {
  if (tab === "analytics" && selectedProject.value) {
    fetchStats(selectedProject.value);
  }
});

const clipSelection = ref<{project:string;ids:string[]}|null>(null);
function useClips(project:string,ids:string[]) {
  clipSelection.value={project,ids};
  targetModule.value="TSR";
  dayQuota.value=0;
  nightQuota.value=0;
  requireTsr.value=true;
  stride.value=1;
  incremental.value=false;
  activeTab.value="workspace";
  createDrawerOpen.value=true;
}
async function submitClean() {
  if (targetModule.value === "TSR" && !(await validCountry(country.value))) return;
  if (submitting.value) return;
  const isCustomDir = !clipSelection.value && selectedProject.value === "__CUSTOM_DIR__";
  if (isCustomDir && !rawDir.value.trim()) {
    ui.toast("请输入自定义目录路径", "warn");
    return;
  }
  submitting.value = true;
  try {
    if (isCustomDir) {
      try {
        const pn = rawDir.value.trim().replace(/[\\/]+$/, "").split(/[\\/]/).pop() || "RAW";
        const rr = await fetch("/api/raw/register_project", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ path: rawDir.value.trim(), project: pn }),
        });
        const rd = await rr.json();
        if (rd.ok) ui.toast(`原始数据正在后台登记并同步到 Clip 分布（${rd.project}），同步完成后刷新查看并手动批量判定`, "success");
      } catch {}
    }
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
          project: clipSelection.value?.project || selectedProject.value,
          clip_ids: clipSelection.value?.ids,
          module: targetModule.value,
          country: country.value,
          name: poolName.value.trim(),
          keyword: keyword.value.trim(),
          stride: stride.value,
          max_frames: maxFrames.value,
          day_quota: dayQuota.value,
          night_quota: nightQuota.value,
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
    ui.toast(`清洗任务已启动（${d.pool_id}），自动执行 TSR 标牌检测`, "success");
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
  const list = inspectSamples.value.length ? inspectSamples.value : (stats.value?.samples || []);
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
  void loadCountries().catch(() => ui.toast("素材库加载失败，提交时将重试", "warn"));
  await fetchAll(false);
  const poolId = String(route.query.pool_id || "");
  if (poolId) {
    const pool = pools.value.find((item) => item.pool_id === poolId);
    if (pool) await openPoolConfirm(pool);
    else ui.toast("未找到该清洗池，可能已被删除", "warn");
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
  statsRequest?.abort();
  if (pollTimer) window.clearInterval(pollTimer);
});
</script>

<template>
  <div class="page">
    <!-- 简洁高级顶栏 -->
    <div class="page-head">
      <div style="display: flex; align-items: center; gap: 14px">
        <h1>数据清洗</h1>
        <div class="tabs">
          <button type="button" :class="{ active: activeTab === 'workspace' }" @click="activeTab = 'workspace'">
            清洗工作台 <small>{{ pools.length }}</small>
          </button>
          <button type="button" :class="{ active: activeTab === 'analytics' }" @click="activeTab = 'analytics'; createDrawerOpen = false">
            数据仓库仪表盘 <small>{{ formatNum(totalAssets) }}</small>
          </button>
          <button type="button" :class="{ active: activeTab === 'clips' }" @click="activeTab = 'clips'; createDrawerOpen = false">
            Clip 分布与判定
          </button>
        </div>
      </div>
      <div class="head-actions">
        <button v-if="activeTab!=='workspace'" class="btn secondary" @click="activeTab=activeTab==='analytics'?'clips':'analytics'">{{activeTab==='clips'?'查看帧抽样':'返回 Clip 分布'}}</button>
        <button type="button" v-if="activeTab==='workspace'" class="btn secondary" :disabled="loading" @click="fetchAll(true)">
          <SvgIcon name="refresh" :size="14" />
          <span>{{ loading ? "同步中…" : "刷新" }}</span>
        </button>
        <button type="button" class="btn" @click="openRawImport">
          <SvgIcon name="plus" :size="15" />
          <span>导入原始数据</span>
        </button>
      </div>
    </div>

    <!-- 点击全展开：全宽新建零拷贝清洗任务面板 -->
    <div
      v-if="createDrawerOpen"
      class="panel"
      style="padding: 18px 20px; display: flex; flex-direction: column; gap: 14px; border-color: rgba(50, 125, 245, 0.4)"
    >
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 12px">
        <div>
          <strong style="font-size: 15px">新建零拷贝清洗任务</strong>
          <span class="muted" style="font-size: 12px; margin-left: 10px">自动执行昼夜亮度判定、感知去重与 tsr_sign.pt 标牌检测</span>
        </div>
        <button type="button" class="btn sm secondary" @click="createDrawerOpen = false">收起</button>
      </div>
      <p class="muted" style="margin:0;font-size:11.5px;line-height:1.5">
        零拷贝入口：选择「+ 指定自定义目录路径」并填写原始图片目录（/mnt/... 或 W:\...）。当前清洗直接读取原始 JPG/JPEG/PNG，不复制抽帧；视频 AVI/MP4/MKV/MOV 需先在 ad_mining 抽帧成图片目录后导入。LiDAR .bin / 标定等随源片段保留，不参与图片清洗复制。
      </p>

      <div style="display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px">
        <div style="display: flex; flex-direction: column; gap: 6px; grid-column: span 2">
          <span class="muted" style="font-size: 12px">数据仓来源（已有项目或自定义目录）</span>
          <div v-if="clipSelection">{{clipSelection.project}} · 已锁定 {{clipSelection.ids.length}} 段
            <button class="btn secondary" @click="clipSelection=null">解除选段</button>
          </div>
          <select v-else v-model="selectedProject" style="width: 100%; height: 36px">
            <option value="">全部项目（跨库 {{ formatNum(totalAssets) }} 帧）</option>
            <option v-for="p in projects" :key="p.id" :value="p.name">
              {{ p.display_name }} ({{ formatNum(p.asset_count) }} 帧)
            </option>
            <option value="__CUSTOM_DIR__">+ 指定自定义目录路径…</option>
          </select>
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">下游仿真模块</span>
          <select v-model="targetModule" :disabled="!!clipSelection" style="width: 100%; height: 36px">
            <option value="TSR">TSR 标牌</option>
            <option value="OBJ">OBJ 目标</option>
            <option value="GND">GND 标线</option>
          </select>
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
            </template>
          </select>
        </div>

        <div v-if="!clipSelection && selectedProject === '__CUSTOM_DIR__'" style="display: flex; flex-direction: column; gap: 6px; grid-column: span 4">
          <span class="muted" style="font-size: 12px">自定义原始目录路径（支持 Linux / W:\ 网盘路径）</span>
          <input v-model="rawDir" style="width: 100%; height: 36px" placeholder="/mnt/Data_Platform/... 或 W:\..." />
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">白天配额 (帧)</span>
          <input v-model.number="dayQuota" type="number" min="0" max="10000" step="100" style="width: 100%; height: 36px" />
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">夜晚配额 (帧)</span>
          <input v-model.number="nightQuota" type="number" min="0" max="10000" step="100" style="width: 100%; height: 36px" />
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">抽帧步长 (Stride)</span>
          <input v-model.number="stride" type="number" min="1" max="100" style="width: 100%; height: 36px" />
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">去重阈值 (dHash 0-20)</span>
          <input v-model.number="dedupThreshold" type="number" min="0" max="20" style="width: 100%; height: 36px" />
        </div>
      </div>

      <div style="display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; padding-top: 4px; border-top: 1px solid var(--border-subtle)">
        <div style="display: flex; align-items: center; gap: 14px; flex-wrap: wrap">
          <input v-model="poolName" style="width: 220px; height: 34px" placeholder="清洗池名称（可选，留空自动命名）" />
          <select v-model="qualityPreset" style="height: 34px" title="准入质量与产量平衡档位">
            <option value="balanced">准入档位：生产均衡 (≥28px · 日/夜 0.45/0.35)</option>
            <option value="high_yield">准入档位：高产召回 (≥20px · 日/夜 0.30/0.25)</option>
            <option value="strict">准入档位：严苛特写 (≥40px · 日/夜 0.60/0.50)</option>
          </select>
          <label style="display: flex; align-items: center; gap: 6px; font-size: 13px; cursor: pointer" title="开启后自动从上次扫描断点向后遍历，并跳过历史清洗池已入库图片">
            <input v-model="incremental" type="checkbox" />
            <span>增量遍历</span>
          </label>
          <label style="display: flex; align-items: center; gap: 6px; font-size: 13px; cursor: pointer">
            <input v-model="requireTsr" type="checkbox" />
            <span>必含 TSR 标牌</span>
          </label>
          <label style="display: flex; align-items: center; gap: 6px; font-size: 13px; cursor: pointer">
            <input v-model="dedup" type="checkbox" />
            <span>感知去重</span>
          </label>
        </div>
        <button type="button" class="btn" style="min-width: 180px; height: 36px" :disabled="submitting" @click="submitClean">
          <span>{{ submitting ? "提交中…" : "启动零拷贝清洗任务" }}</span>
        </button>
      </div>
    </div>

    <!-- 顶部 4 格 KPI 概览卡（与任务中心视觉统一） -->
    <div v-if="activeTab==='workspace'" class="stat-row">
      <div class="stat-card blue">
        <span>Mining 索引总帧数</span>
        <b>{{ formatNum(totalAssets) }}</b>
      </div>
      <div class="stat-card">
        <span>已建清洗池</span>
        <b>{{ pools.length }}</b>
      </div>
      <div class="stat-card warn">
        <span>运行中清洗任务</span>
        <b>{{ runningPoolCount }}</b>
      </div>
      <div class="stat-card green">
        <span>已验证可交付帧</span>
        <b>{{ formatNum(totalDeliveredFrames) }}</b>
      </div>
    </div>

    <!-- TAB 1: 全宽清洗池列表（无左右挤压、无下方留白） -->
    <template v-if="activeTab === 'workspace'">
      <div class="filters">
        <div class="muted" style="font-size: 12.5px">
          点击任意行或「质检」可侧滑分页查看全部帧与 TSR 标牌框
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
                  {{ p.state === "running" ? "运行中" : p.state === "paused" ? "已暂停" : p.state === "failed" ? "失败" : "已完成" }}
                </span>
              </td>
              <td>
                <div class="progress-cell">
                  <div class="progress-meta-row mono">
                    <div class="progress-tags">
                      <span class="pm-valid">有效 <b>{{ p.frame_count }}<template v-if="p.target_frames">/{{ p.target_frames }}</template></b></span>
                      <template v-if="p.scanned_count">
                        <span class="pm-sep">·</span>
                        <span class="pm-scan">已扫 <b>{{ formatNum(p.scanned_count) }}</b></span>
                      </template>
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
    </template>

    <ClipFlow v-else-if="activeTab==='clips'" @pool="useClips" @project="selectedProject=$event" />
    <!-- TAB 2: 数据仓库仪表盘（Executive Data Warehouse Dashboard） -->
    <div v-else class="wh-dashboard">
      <!-- 顶部 5 格数据仓核心指标 -->
      <div class="wh-kpi-grid">
        <div class="wh-kpi accent-blue">
          <span class="wh-kpi-label">数据仓索引总量</span>
          <b class="wh-kpi-val mono">{{ formatNum(totalAssets) }}</b>
          <span class="wh-kpi-sub">覆盖 {{ projects.length }} 个区域项目 · 零拷贝直读</span>
        </div>
        <div class="wh-kpi accent-cyan">
          <span class="wh-kpi-label">本地检测缓存库</span>
          <b class="wh-kpi-val mono">{{ formatNum(cacheFrames) }}</b>
          <span class="wh-kpi-sub">SQLite 预热命中 · 0ms 免重扫</span>
        </div>
        <div class="wh-kpi accent-emerald">
          <span class="wh-kpi-label">已沉淀清洗池</span>
          <b class="wh-kpi-val mono">{{ pools.length }}</b>
          <span class="wh-kpi-sub">累计验证 {{ formatNum(totalDeliveredFrames) }} 可交付帧</span>
        </div>
        <div class="wh-kpi accent-amber">
          <span class="wh-kpi-label">增量游标断点</span>
          <b class="wh-kpi-val mono">{{ cursorCount }}</b>
          <span class="wh-kpi-sub">自动续扫历史进度 · 跨池去重</span>
        </div>
        <div class="wh-kpi accent-purple">
          <span class="wh-kpi-label">高并发清洗引擎</span>
          <b class="wh-kpi-val mono" style="font-size: 17px; display: flex; align-items: center; gap: 6px">
            <i class="status-lamp done" /> 32T · FP16
          </b>
          <span class="wh-kpi-sub">RTX 4070 Ti batch=48 · ~540 Mbps</span>
        </div>
      </div>

      <!-- 区域项目数据仓矩阵卡片 -->
      <div class="panel wh-section">
        <div class="wh-sec-head">
          <div>
            <strong>区域数据仓项目矩阵</strong>
            <span class="muted" style="font-size: 12px; margin-left: 8px">点击任意项目卡片切换下方分布仪表盘</span>
          </div>
          <button
            type="button"
            class="btn sm"
            @click="quickCleanProject(selectedProject)"
          >
            基于当前项目新建清洗 →
          </button>
        </div>
        <div class="wh-proj-grid">
          <div
            v-for="p in sortedProjects"
            :key="p.id"
            class="wh-proj-card"
            :class="{ active: selectedProject === p.name }"
            @click="selectedProject = p.name"
          >
            <div class="wh-proj-top">
              <strong :title="p.display_name">{{ p.display_name }}</strong>
              <span class="mono wh-proj-share">{{ projectSharePct(p.asset_count) }}</span>
            </div>
            <div class="wh-proj-num mono">{{ formatNum(p.asset_count) }} <small class="muted">帧</small></div>
            <div class="progress-track" style="margin-top: 6px">
              <span class="progress-fill" :style="{ width: projectSharePct(p.asset_count) }"></span>
            </div>
          </div>
        </div>
      </div>

      <!-- 3 列专业可视化仪表盘（昼夜环形图 / 分辨率占比 / YOLO 热门目标排行） -->
      <div v-if="statsLoading" class="panel muted" style="padding: 42px; text-align: center">
        正在加载「{{ selectedProject || "全仓" }}」像素亮度与标签分布仪表盘…
      </div>
      <template v-else-if="stats">
        <div class="wh-charts-grid">
          <!-- 卡片 1：昼夜光照 SVG 环形图 -->
          <div class="panel wh-chart-card">
            <div class="wh-chart-head">
              <strong>昼夜光照占比</strong>
              <span class="muted mono" style="font-size: 11px">抽样 {{ stats.sampled }} 帧</span>
            </div>
            <div class="wh-donut-wrap">
              <svg viewBox="0 0 120 120" class="wh-donut-svg">
                <circle cx="60" cy="60" r="46" fill="none" stroke="rgba(255,255,255,0.07)" stroke-width="12" />
                <circle
                  cx="60"
                  cy="60"
                  r="46"
                  fill="none"
                  stroke="#38BDF8"
                  stroke-width="12"
                  stroke-linecap="round"
                  :stroke-dasharray="dayNightDonut.dayStroke"
                  transform="rotate(-90 60 60)"
                />
                <circle
                  v-if="dayNightDonut.night > 0"
                  cx="60"
                  cy="60"
                  r="46"
                  fill="none"
                  stroke="#818CF8"
                  stroke-width="12"
                  stroke-linecap="round"
                  :stroke-dasharray="dayNightDonut.nightStroke"
                  :stroke-dashoffset="dayNightDonut.nightOffset"
                  transform="rotate(-90 60 60)"
                />
                <text x="60" y="57" text-anchor="middle" fill="#E6EDF5" font-size="16" font-weight="700">
                  {{ dayNightDonut.dayPct }}%
                </text>
                <text x="60" y="73" text-anchor="middle" fill="#8BA2BA" font-size="10">
                  白天占比
                </text>
              </svg>
              <div class="wh-donut-legend">
                <div class="wh-leg-row">
                  <span class="wh-dot" style="background: #38BDF8" />
                  <span>白天场景</span>
                  <b class="mono" style="margin-left: auto; color: #38BDF8">{{ dayNightDonut.day }} ({{ dayNightDonut.dayPct }}%)</b>
                </div>
                <div class="wh-leg-row">
                  <span class="wh-dot" style="background: #818CF8" />
                  <span>夜晚 / 暗光</span>
                  <b class="mono" style="margin-left: auto; color: #A5B4FC">{{ dayNightDonut.night }} ({{ dayNightDonut.nightPct }}%)</b>
                </div>
                <div class="wh-leg-row muted" style="font-size: 11px; margin-top: 6px">
                  基于图像真实像素亮度统计
                </div>
              </div>
            </div>
          </div>

          <!-- 卡片 2：图像分辨率分布 -->
          <div class="panel wh-chart-card">
            <div class="wh-chart-head">
              <strong>图像分辨率分布</strong>
              <span class="muted mono" style="font-size: 11px">{{ stats.res_dist.length }} 种规格</span>
            </div>
            <div style="display: flex; flex-direction: column; gap: 10px; margin-top: 6px">
              <div v-for="item in stats.res_dist" :key="item.name" class="wh-bar-item">
                <div class="wh-bar-meta mono">
                  <span>{{ item.name }}</span>
                  <b style="color: #34D399">{{ item.count }} 帧</b>
                </div>
                <div class="progress-track done">
                  <span class="progress-fill" :style="{ width: barPct(item.count, stats.res_dist) }"></span>
                </div>
              </div>
              <div v-if="!stats.res_dist.length" class="muted" style="font-size: 12px">暂无分辨率统计</div>
            </div>
          </div>

          <!-- 卡片 3：YOLO / 目标检测热门标签排行 -->
          <div class="panel wh-chart-card">
            <div class="wh-chart-head">
              <strong>检测目标 Top 排行</strong>
              <span class="muted" style="font-size: 11px">点击标签快捷建池</span>
            </div>
            <div style="display: flex; flex-direction: column; gap: 7px; margin-top: 4px; max-height: 185px; overflow-y: auto">
              <button
                v-for="item in stats.label_dist.slice(0, 8)"
                :key="item.name"
                type="button"
                class="wh-rank-btn"
                @click="keyword = item.name; quickCleanProject(selectedProject)"
              >
                <span class="wh-rank-name">{{ item.name }}</span>
                <div class="progress-track" style="flex: 1">
                  <span class="progress-fill" :style="{ width: barPct(item.count, stats.label_dist) }"></span>
                </div>
                <b class="mono wh-rank-cnt">{{ item.count }}</b>
              </button>
              <div v-if="!stats.label_dist.length" class="muted" style="font-size: 12px">当前抽样暂无检测框标签</div>
            </div>
          </div>
        </div>

        <!-- 抽样原图质检画廊 -->
        <div v-if="stats.samples.length" class="panel wh-section">
          <div class="wh-sec-head">
            <strong>抽样原图与标牌预览（{{ selectedProject || "全仓" }}）</strong>
            <span class="muted mono" style="font-size: 11.5px">点击任意缩略图查看高清大图与叠框</span>
          </div>
          <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(175px, 1fr)); gap: 10px">
            <div
              v-for="sf in stats.samples.slice(0, 12)"
              :key="sf.asset_id"
              class="wh-thumb-card"
              @click="previewFrame = sf"
            >
              <img :src="thumbUrl(sf.path, 360)" :alt="sf.name" loading="lazy" />
              <div class="wh-thumb-foot">
                <span class="badge neutral" style="padding: 1px 6px; font-size: 10.5px">{{ sf.time_tag }}</span>
                <span v-if="tsrBoxCount(sf) > 0" class="mono" style="color: #FBBF24; font-weight: 700">TSR {{ tsrBoxCount(sf) }} 框</span>
                <span v-else class="mono muted">{{ sf.boxes.length }} 框</span>
              </div>
            </div>
          </div>
        </div>
      </template>
    </div>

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
