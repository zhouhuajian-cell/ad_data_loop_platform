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

const activeTab = ref<"workspace" | "analytics">("workspace");
const createDrawerOpen = ref(false);
const poolQuery = ref("");
const sourceMode = ref<"mining_project" | "raw_dir">("mining_project");
const loading = ref(false);
const statsLoading = ref(false);
const submitting = ref(false);

const totalAssets = ref(0);
const projects = ref<MiningProject[]>([]);
const pools = ref<CleanPool[]>([]);
const stats = ref<ProjectStats | null>(null);

// Drawer & modal state
const inspectPool = ref<CleanPool | null>(null);
const inspectSamples = ref<SampleFrame[]>([]);
const inspectPage = ref(1);
const inspectPageSize = 48;
const inspectTotalPages = ref(1);
const inspectFilteredTotal = ref(0);
const inspectTimeFilter = ref<"" | "day" | "dusk" | "night">("");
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
const dedupThreshold = ref(6);
const maxFrames = ref(500);
const dayQuota = ref(500);
const duskQuota = ref(0);
const nightQuota = ref(500);
const requireTsr = ref(true);
const dedup = ref(true);
const incremental = ref(true);

let pollTimer: number | null = null;

const hasRunningPool = computed(() => pools.value.some((p) => p.state === "running"));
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

async function fetchStats(projectName: string) {
  statsLoading.value = true;
  try {
    const r = await fetch(`/api/mining/project_stats?project=${encodeURIComponent(projectName)}`);
    const d = await r.json();
    if (d.ok) stats.value = d as ProjectStats;
  } catch {
    stats.value = null;
  } finally {
    statsLoading.value = false;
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
  if (tab === "analytics" && !stats.value && selectedProject.value) {
    fetchStats(selectedProject.value);
  }
});

async function submitClean() {
  if (submitting.value) return;
  const isCustomDir = selectedProject.value === "__CUSTOM_DIR__";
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
          dusk_quota: duskQuota.value,
          night_quota: nightQuota.value,
          max_frames: maxFrames.value,
          require_tsr: requireTsr.value,
          incremental: incremental.value,
        }
      : {
          project: selectedProject.value,
          module: targetModule.value,
          country: country.value,
          name: poolName.value.trim(),
          keyword: keyword.value.trim(),
          stride: stride.value,
          max_frames: maxFrames.value,
          day_quota: dayQuota.value,
          dusk_quota: duskQuota.value,
          night_quota: nightQuota.value,
          require_tsr: requireTsr.value,
          dedup: dedup.value,
          incremental: incremental.value,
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
    createDrawerOpen.value = false;
    await fetchPoolsOnly();
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  } finally {
    submitting.value = false;
  }
}

async function fetchPoolPage(poolId: string, page = 1, tf: "" | "day" | "dusk" | "night" = inspectTimeFilter.value) {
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

function setInspectTimeFilter(tf: "" | "day" | "dusk" | "night") {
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

function sendToWorkbench(pool: CleanPool) {
  const mod = (pool.module || "TSR").toLowerCase() as "tsr" | "obj" | "gnd";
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

async function stopPool(pool: CleanPool) {
  if (!window.confirm(`确认截停「${pool.name}」并保留当前已产出的 ${pool.frame_count} 帧作为可用清洗池？`)) return;
  try {
    const r = await fetch("/api/mining/pool/stop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pool_id: pool.pool_id }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "截停失败");
    ui.toast(`已截停并保存 ${d.frame_count} 帧有效清洗数据`, "success");
    await fetchPoolsOnly();
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  }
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
          <button type="button" :class="{ active: activeTab === 'analytics' }" @click="activeTab = 'analytics'">
            项目数据分布 <small>{{ formatNum(totalAssets) }}</small>
          </button>
        </div>
      </div>
      <div class="head-actions">
        <button type="button" class="btn secondary" :disabled="loading" @click="fetchAll(true)">
          <SvgIcon name="refresh" :size="14" />
          <span>{{ loading ? "同步中…" : "刷新" }}</span>
        </button>
        <button type="button" class="btn" @click="createDrawerOpen = !createDrawerOpen">
          <SvgIcon :name="createDrawerOpen ? 'close' : 'plus'" :size="15" />
          <span>{{ createDrawerOpen ? "收起新建面板" : "新建清洗任务" }}</span>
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

      <div style="display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px">
        <div style="display: flex; flex-direction: column; gap: 6px; grid-column: span 2">
          <span class="muted" style="font-size: 12px">数据仓来源（已有项目或自定义目录）</span>
          <select v-model="selectedProject" style="width: 100%; height: 36px">
            <option value="">全部项目（跨库 {{ formatNum(totalAssets) }} 帧）</option>
            <option v-for="p in projects" :key="p.id" :value="p.name">
              {{ p.display_name }} ({{ formatNum(p.asset_count) }} 帧)
            </option>
            <option value="__CUSTOM_DIR__">+ 指定自定义目录路径…</option>
          </select>
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">下游仿真模块</span>
          <select v-model="targetModule" style="width: 100%; height: 36px">
            <option value="TSR">TSR 标牌</option>
            <option value="OBJ">OBJ 目标</option>
            <option value="GND">GND 标线</option>
          </select>
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">国家 / 区域</span>
          <select v-model="country" style="width: 100%; height: 36px">
            <option value="FI">芬兰 FI</option>
            <option value="DE">德国 DE</option>
            <option value="EU">欧洲 EU</option>
            <option value="CN">中国 CN</option>
            <option value="BR">巴西 BR</option>
            <option value="TH">泰国 TH</option>
          </select>
        </div>

        <div v-if="selectedProject === '__CUSTOM_DIR__'" style="display: flex; flex-direction: column; gap: 6px; grid-column: span 4">
          <span class="muted" style="font-size: 12px">自定义原始目录路径（支持 Linux / W:\ 网盘路径）</span>
          <input v-model="rawDir" style="width: 100%; height: 36px" placeholder="/mnt/Data_Platform/... 或 W:\..." />
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">白天配额 (帧)</span>
          <input v-model.number="dayQuota" type="number" min="0" max="10000" step="100" style="width: 100%; height: 36px" />
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">黄昏配额 (帧)</span>
          <input v-model.number="duskQuota" type="number" min="0" max="10000" step="100" style="width: 100%; height: 36px" />
        </div>

        <div style="display: flex; flex-direction: column; gap: 6px">
          <span class="muted" style="font-size: 12px">夜晚配额 (帧)</span>
          <input v-model.number="nightQuota" type="number" min="0" max="10000" step="100" style="width: 100%; height: 36px" />
        </div>

        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px">
          <div style="display: flex; flex-direction: column; gap: 6px">
            <span class="muted" style="font-size: 12px">步长</span>
            <input v-model.number="stride" type="number" min="1" max="100" style="width: 100%; height: 36px" />
          </div>
          <div style="display: flex; flex-direction: column; gap: 6px">
            <span class="muted" style="font-size: 12px">去重阈值</span>
            <input v-model.number="dedupThreshold" type="number" min="0" max="20" style="width: 100%; height: 36px" />
          </div>
        </div>
      </div>

      <div style="display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap; padding-top: 4px; border-top: 1px solid var(--border-subtle)">
        <div style="display: flex; align-items: center; gap: 18px; flex-wrap: wrap">
          <input v-model="poolName" style="width: 260px; height: 34px" placeholder="清洗池名称（可选，留空自动命名）" />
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
    <div class="stat-row">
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
            <col style="width: 25%" />
            <col style="width: 58px" />
            <col style="width: 13%" />
            <col style="width: 92px" />
            <col style="width: 224px" />
            <col style="width: 76px" />
            <col style="width: 92px" />
            <col style="width: 166px" />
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
                <span class="badge" :class="p.state === 'running' ? 'running' : p.state === 'failed' ? 'failed' : 'done'">
                  <i class="status-lamp" :class="p.state === 'running' ? 'running' : p.state === 'failed' ? 'failed' : 'done'" />
                  {{ p.state === "running" ? "运行中" : p.state === "failed" ? "失败" : "已完成" }}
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
                  <button
                    v-if="p.state === 'running'"
                    type="button"
                    class="btn sm secondary"
                    style="color: #F5B84B; border-color: rgba(245, 184, 75, 0.45)"
                    title="提前结束扫描并保留当前已产出的全部有效帧"
                    @click="stopPool(p)"
                  >
                    截停
                  </button>
                  <button v-else type="button" class="btn sm" :disabled="p.state !== 'done'" @click="sendToWorkbench(p)">送入仿真</button>
                  <button type="button" class="icon-btn" title="删除" @click="deletePool(p)">
                    <SvgIcon name="trash" :size="13" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>

    <!-- TAB 2: 项目数据分布（独立清爽看板） -->
    <div v-else style="display: flex; flex-direction: column; gap: 14px">
      <div class="panel" style="padding: 14px 16px; display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap">
        <div style="display: flex; align-items: center; gap: 10px">
          <strong style="font-size: 13.5px">切换项目</strong>
          <select v-model="selectedProject" style="min-width: 240px">
            <option value="">全部项目</option>
            <option v-for="p in projects" :key="p.id" :value="p.name">
              {{ p.display_name }} ({{ formatNum(p.asset_count) }} 帧)
            </option>
          </select>
        </div>
        <span v-if="stats" class="muted mono" style="font-size: 12px">
          总帧 {{ formatNum(stats.total_assets) }} · 抽样 {{ stats.sampled }} 帧
        </span>
      </div>

      <div v-if="statsLoading" class="panel muted" style="padding: 36px; text-align: center">正在分析项目像素亮度与标签分布…</div>
      <template v-else-if="stats">
        <div style="display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px">
          <div class="panel" style="padding: 14px 16px">
            <div class="muted" style="font-size: 12px; margin-bottom: 10px">昼夜光照分布</div>
            <div v-for="item in stats.time_dist" :key="item.name" style="display: flex; align-items: center; gap: 8px; margin-bottom: 8px; font-size: 12.5px">
              <span style="width: 72px; flex-shrink: 0">{{ item.name }}</span>
              <div class="progress-track" style="flex: 1"><i :style="{ width: barPct(item.count, stats.time_dist) }" /></div>
              <span class="mono muted" style="width: 42px; text-align: right">{{ item.count }}</span>
            </div>
          </div>
          <div class="panel" style="padding: 14px 16px">
            <div class="muted" style="font-size: 12px; margin-bottom: 10px">天气场景分布</div>
            <div v-for="item in stats.weather_dist" :key="item.name" style="display: flex; align-items: center; gap: 8px; margin-bottom: 8px; font-size: 12.5px">
              <span style="width: 96px; flex-shrink: 0">{{ item.name }}</span>
              <div class="progress-track done" style="flex: 1"><i :style="{ width: barPct(item.count, stats.weather_dist) }" /></div>
              <span class="mono muted" style="width: 42px; text-align: right">{{ item.count }}</span>
            </div>
          </div>
          <div class="panel" style="padding: 14px 16px">
            <div class="muted" style="font-size: 12px; margin-bottom: 10px">热门检测标签</div>
            <div style="display: flex; flex-wrap: wrap; gap: 6px">
              <button
                v-for="item in stats.label_dist.slice(0, 12)"
                :key="item.name"
                type="button"
                class="badge neutral"
                style="cursor: pointer; border: 1px solid var(--border)"
                @click="keyword = item.name; activeTab = 'workspace'; sourceMode = 'mining_project'"
              >
                <span>{{ item.name }}</span>
                <b class="mono" style="margin-left: 4px; color: #6EA8FE">{{ item.count }}</b>
              </button>
            </div>
          </div>
        </div>

        <div v-if="stats.samples.length" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(170px, 1fr)); gap: 10px">
          <div
            v-for="sf in stats.samples.slice(0, 12)"
            :key="sf.asset_id"
            class="panel"
            style="overflow: hidden; cursor: pointer"
            @click="previewFrame = sf"
          >
            <img :src="thumbUrl(sf.path, 360)" :alt="sf.name" loading="lazy" style="width: 100%; height: 96px; object-fit: cover; display: block" />
            <div style="padding: 6px 8px; display: flex; justify-content: space-between; font-size: 11.5px">
              <span class="muted">{{ sf.time_tag }}</span>
              <span v-if="tsrBoxCount(sf) > 0" class="mono" style="color: #FBBF24; font-weight: 700">TSR {{ tsrBoxCount(sf) }} 框</span>
              <span v-else class="mono muted">无 TSR</span>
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
            <button type="button" :class="{ active: inspectTimeFilter === 'dusk' }" @click="setInspectTimeFilter('dusk')">黄昏</button>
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
