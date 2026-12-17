<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { useUiStore } from "../stores/ui";
import SvgIcon from "../components/SvgIcon.vue";

interface MiningProject {
  id: number;
  name: string;
  display_name: string;
  description: string;
  asset_count: number;
  updated_at: string;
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
  zero_copy: boolean;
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
const ui = useUiStore();

const sourceMode = ref<"raw_dir" | "mining_project">("raw_dir");
const loading = ref(false);
const statsLoading = ref(false);
const cleaning = ref(false);
const totalAssets = ref(0);
const projects = ref<MiningProject[]>([]);
const pools = ref<CleanPool[]>([]);
const stats = ref<ProjectStats | null>(null);
const previewFrame = ref<SampleFrame | null>(null);
const inspectPool = ref<CleanPool | null>(null);
const inspectSamples = ref<SampleFrame[]>([]);
const inspectPage = ref(1);
const inspectPageSize = 48;
const inspectTotalPages = ref(1);
const inspectFilteredTotal = ref(0);
const inspectTimeFilter = ref<"" | "day" | "night">("");
const inspectLoading = ref(false);
const showBoxes = ref(true);
const tsrOnlyBoxes = ref(true);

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

// Raw directory form
const rawDir = ref("");
const dedupThreshold = ref(6);

// Shared form
const selectedProject = ref("");
const targetModule = ref<"TSR" | "OBJ" | "GND">("TSR");
const country = ref("FI");
const poolName = ref("");
const keyword = ref("");
const minWidth = ref(1280);
const minHeight = ref(720);
const stride = ref(2);
const maxFrames = ref(500);
const dedup = ref(true);
const dayQuota = ref(500);
const nightQuota = ref(500);
const requireTsr = ref(true);

const totalPoolFrames = computed(() =>
  pools.value.reduce((acc, p) => acc + (p.frame_count || 0), 0)
);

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

function thumbUrl(path: string, max = 480): string {
  return `/api/mining/thumb?path=${encodeURIComponent(path)}&max=${max}`;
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
  if (val !== undefined) fetchStats(val);
});

async function runAnalyzeRawDir(autoSend = false) {
  if (!rawDir.value.trim()) {
    ui.toast("请先输入原始数据目录路径（支持 Linux 路径或 W:\\ 网盘路径）", "warn");
    return;
  }
  cleaning.value = true;
  try {
    const r = await fetch("/api/mining/analyze_dir", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        source_dir: rawDir.value.trim(),
        module: targetModule.value,
        country: country.value,
        name: poolName.value.trim(),
        stride: stride.value,
        dedup_threshold: dedupThreshold.value,
        max_frames: maxFrames.value,
      }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "分析失败");
    const pool = d.pool as CleanPool;
    ui.toast(`已提交后台清洗任务 ${d.pool_id || pool.pool_id}，可在任务中心实时查看进度`, "success");
    poolName.value = "";
    await fetchAll(false);
    setTimeout(() => fetchAll(false), 2500);
    setTimeout(() => fetchAll(false), 6000);
    if (autoSend) sendToWorkbench(pool);
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  } finally {
    cleaning.value = false;
  }
}

async function runCleanProject(autoSend = false) {
  if (cleaning.value) return;
  cleaning.value = true;
  try {
    const r = await fetch("/api/mining/clean", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        project: selectedProject.value,
        module: targetModule.value,
        country: country.value,
        name: poolName.value.trim(),
        keyword: keyword.value.trim(),
        min_width: minWidth.value,
        min_height: minHeight.value,
        stride: stride.value,
        max_frames: maxFrames.value,
        dedup: dedup.value,
        day_quota: dayQuota.value,
        night_quota: nightQuota.value,
        require_tsr: requireTsr.value,
      }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "清洗失败");
    const pool = d.pool as CleanPool;
    ui.toast(`已提交后台清洗任务 ${d.pool_id || pool.pool_id}，可在任务中心实时查看进度`, "success");
    poolName.value = "";
    await fetchAll(false);
    setTimeout(() => fetchAll(false), 2500);
    setTimeout(() => fetchAll(false), 6000);
    if (autoSend) sendToWorkbench(pool);
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  } finally {
    cleaning.value = false;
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
  } catch {
    // ignore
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

async function runTsrDetectOnPool(pool: CleanPool, filterEmpty = false) {
  try {
    const r = await fetch("/api/mining/pool/detect_tsr", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pool_id: pool.pool_id, conf: 0.25, filter_empty: filterEmpty }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "启动 TSR 检测失败");
    ui.toast(`已启动 tsr_sign.pt 专用标牌检测（${pool.pool_id}），可在任务中心查看实时进度`, "success");
    setTimeout(() => fetchAll(false), 3000);
    setTimeout(() => {
      if (inspectPool.value?.pool_id === pool.pool_id) {
        fetchPoolPage(pool.pool_id, inspectPage.value);
      }
    }, 8000);
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  }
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

async function deletePool(pool: CleanPool) {
  if (!window.confirm(`删除清洗池「${pool.name}」？（仅删除索引清单，不删除原始数据）`)) return;
  try {
    const r = await fetch("/api/mining/pool/delete", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pool_id: pool.pool_id }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "删除失败");
    if (inspectPool.value?.pool_id === pool.pool_id) inspectPool.value = null;
    ui.toast("已删除清洗池索引", "info");
    await fetchAll(false);
  } catch (e) {
    ui.toast(String((e as Error).message || e), "error");
  }
}

onMounted(() => {
  fetchAll(false);
});
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div style="display: flex; align-items: center; gap: 10px">
        <h1>数据清洗中心</h1>
        <span class="badge done">
          <i class="status-lamp done" />
          零拷贝索引 · 像素亮度判定 · 感知去重
        </span>
      </div>
      <div class="head-actions">
        <button type="button" class="btn secondary" :disabled="loading" @click="fetchAll(true)">
          <SvgIcon name="refresh" :size="14" />
          <span>{{ loading ? "同步中…" : "刷新索引" }}</span>
        </button>
      </div>
    </div>

    <!-- 清晰的 3 步闭环操作指引 -->
    <div class="panel" style="padding: 12px 16px; display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px">
      <div style="display: flex; align-items: center; gap: 10px">
        <span class="badge running">步骤 1</span>
        <div>
          <strong style="font-size: 13px">指定原始目录 / 选 Mining 项目</strong>
          <div class="muted" style="font-size: 11.5px">输入服务器路径或复用已有 350w 帧索引库</div>
        </div>
      </div>
      <div style="display: flex; align-items: center; gap: 10px">
        <span class="badge done">步骤 2</span>
        <div>
          <strong style="font-size: 13px">抽帧去重与质量/分布核验</strong>
          <div class="muted" style="font-size: 11.5px">自动计算去重比例、像素昼夜分布与目标框</div>
        </div>
      </div>
      <div style="display: flex; align-items: center; gap: 10px">
        <span class="badge warn">步骤 3</span>
        <div>
          <strong style="font-size: 13px">确认质量后一键送入仿真</strong>
          <div class="muted" style="font-size: 11.5px">零拷贝直通 TSR / OBJ / GND 仿真工作台</div>
        </div>
      </div>
    </div>

    <!-- 主工作区：左侧操作配置，右侧清洗池与下游质量确认 -->
    <div style="display: grid; grid-template-columns: 340px minmax(0, 1fr); gap: 16px; align-items: start">
      <!-- 左侧：新建清洗分析任务 -->
      <div class="panel" style="padding: 16px; display: flex; flex-direction: column; gap: 12px">
        <div class="tabs" style="width: 100%">
          <button type="button" style="flex: 1" :class="{ active: sourceMode === 'raw_dir' }" @click="sourceMode = 'raw_dir'">
            ① 指定原始目录分析
          </button>
          <button type="button" style="flex: 1" :class="{ active: sourceMode === 'mining_project' }" @click="sourceMode = 'mining_project'">
            ② 已有 Mining 项目
          </button>
        </div>

        <!-- 模式 A：指定原始目录 -->
        <template v-if="sourceMode === 'raw_dir'">
          <label class="field">
            <span>原始数据目录路径（支持 Linux / W:\ 网盘路径）</span>
            <input
              v-model="rawDir"
              placeholder="例如：/mnt/Data_Platform/zhj_datamining/... 或 W:\..."
            />
          </label>
          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px">
            <label class="field">
              <span>抽帧步长 (每 N 帧取 1 帧)</span>
              <input v-model.number="stride" type="number" min="1" max="100" />
            </label>
            <label class="field">
              <span>感知去重阈值 (dHash 0-20)</span>
              <input v-model.number="dedupThreshold" type="number" min="0" max="20" />
            </label>
          </div>
          <div class="muted" style="font-size: 11px; margin-top: -4px">
            去重阈值说明：0=不去重，6=推荐（过滤连续相似帧），10+=严格去重
          </div>
        </template>

        <!-- 模式 B：已有 Mining 项目 -->
        <template v-else>
          <label class="field">
            <span>选择 Mining 数据项目（共 {{ formatNum(totalAssets) }} 帧）</span>
            <select v-model="selectedProject">
              <option value="">全部项目（跨库筛选）</option>
              <option v-for="p in projects" :key="p.id" :value="p.name">
                {{ p.display_name }} ({{ formatNum(p.asset_count) }} 帧)
              </option>
            </select>
          </label>
          <label class="field">
            <span>YOLO 标签 / 路径关键词（可选）</span>
            <input v-model="keyword" placeholder="如：car / truck / traffic_sign…" />
          </label>
          <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px">
            <label class="field">
              <span>白天配额 (帧)</span>
              <input v-model.number="dayQuota" type="number" min="0" max="10000" step="100" />
            </label>
            <label class="field">
              <span>黑夜/暗光配额 (帧)</span>
              <input v-model.number="nightQuota" type="number" min="0" max="10000" step="100" />
            </label>
          </div>
          <div style="display: flex; align-items: center; gap: 14px; font-size: 12px">
            <label style="display: flex; align-items: center; gap: 5px; cursor: pointer">
              <input v-model="requireTsr" type="checkbox" />
              <span>必含 TSR 标牌</span>
            </label>
            <label style="display: flex; align-items: center; gap: 5px; cursor: pointer">
              <input v-model="dedup" type="checkbox" />
              <span>启用去重</span>
            </label>
          </div>
        </template>

        <div style="display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 8px">
          <label class="field">
            <span>下游模块</span>
            <select v-model="targetModule">
              <option value="TSR">TSR 标牌</option>
              <option value="OBJ">OBJ 目标</option>
              <option value="GND">GND 标线</option>
            </select>
          </label>
          <label class="field">
            <span>国家/区域</span>
            <select v-model="country">
              <option value="FI">芬兰 FI</option>
              <option value="DE">德国 DE</option>
              <option value="EU">欧洲 EU</option>
              <option value="CN">中国 CN</option>
              <option value="BR">巴西 BR</option>
              <option value="TH">泰国 TH</option>
            </select>
          </label>
          <label class="field">
            <span>最大帧数</span>
            <input v-model.number="maxFrames" type="number" min="10" max="5000" step="100" />
          </label>
        </div>

        <label class="field">
          <span>清洗池名称（留空自动生成）</span>
          <input v-model="poolName" placeholder="例如：下周 TSR 芬兰仿真底图池" />
        </label>

        <div style="display: flex; gap: 8px; margin-top: 4px">
          <button
            type="button"
            class="btn secondary"
            style="flex: 1"
            :disabled="cleaning"
            @click="sourceMode === 'raw_dir' ? runAnalyzeRawDir(false) : runCleanProject(false)"
          >
            <span>{{ cleaning ? "分析中…" : "分析并生成清洗池" }}</span>
          </button>
          <button
            type="button"
            class="btn"
            style="flex: 1"
            :disabled="cleaning"
            @click="sourceMode === 'raw_dir' ? runAnalyzeRawDir(true) : runCleanProject(true)"
          >
            <span>{{ cleaning ? "处理中…" : "清洗并送入仿真 →" }}</span>
          </button>
        </div>
      </div>

      <!-- 右侧：已建清洗池列表（含去重比例与质量确认入口） -->
      <div style="display: flex; flex-direction: column; gap: 14px">
        <div class="table-wrap">
          <table class="data-table">
            <colgroup>
              <col style="width: 28%" />
              <col style="width: 58px" />
              <col style="width: 112px" />
              <col style="width: 118px" />
              <col style="width: 92px" />
              <col style="width: 186px" />
            </colgroup>
            <thead>
              <tr>
                <th>清洗池名称 / 索引 ID</th>
                <th>模块</th>
                <th>有效 / 扫描帧</th>
                <th>去重比例 / 质检</th>
                <th>创建时间</th>
                <th class="col-sticky-right">确认与交付下游</th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="!pools.length">
                <td colspan="6" class="muted" style="text-align: center; height: 90px">
                  暂无清洗池。在左侧指定原始目录或选择 Mining 项目即可生成零拷贝清洗池
                </td>
              </tr>
              <tr v-for="p in pools" :key="p.pool_id">
                <td>
                  <div class="task-title-cell">
                    <strong :title="p.name">{{ p.name }}</strong>
                    <div class="task-id-sub mono">
                      <span :title="p.common_dir">{{ p.pool_id }}</span>
                    </div>
                  </div>
                </td>
                <td>
                  <span class="badge" :class="p.module.toLowerCase()">{{ p.module }}</span>
                </td>
                <td>
                  <div class="num" style="font-weight: 600">{{ p.frame_count }} 帧</div>
                  <div class="muted mono" style="font-size: 11px">扫描 {{ p.scanned_count || p.frame_count }}</div>
                </td>
                <td>
                  <div class="mono" style="font-size: 12px; color: #F5B84B; font-weight: 600">
                    去重 {{ p.dedup_ratio || 0 }}% (-{{ p.dedup_dropped || 0 }})
                  </div>
                  <div v-if="p.quality_dropped > 0" class="muted mono" style="font-size: 11px">
                    质检过滤 -{{ p.quality_dropped }}
                  </div>
                </td>
                <td class="mono muted">{{ formatTime(p.created_at) }}</td>
                <td class="col-sticky-right">
                  <div class="row-actions">
                    <button type="button" class="btn sm secondary" @click="openPoolConfirm(p)">
                      质量确认
                    </button>
                    <button type="button" class="btn sm" @click="sendToWorkbench(p)">
                      送入仿真
                    </button>
                    <button type="button" class="icon-btn" title="删除" @click="deletePool(p)">
                      <SvgIcon name="trash" :size="13" />
                    </button>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- 下游交付质量与分布确认单 -->
        <div v-if="inspectPool" class="panel" style="padding: 14px 16px; display: flex; flex-direction: column; gap: 10px">
          <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px">
            <div style="display: flex; align-items: center; gap: 8px">
              <strong style="font-size: 13.5px">下游交付质量与分布确认：{{ inspectPool.name }}</strong>
              <span class="badge done">去重率 {{ inspectPool.dedup_ratio || 0 }}%</span>
              <span class="badge running">可交付 {{ inspectPool.frame_count }} 帧</span>
            </div>
            <div style="display: flex; gap: 8px; flex-wrap: wrap">
              <button type="button" class="btn sm secondary" @click="runTsrDetectOnPool(inspectPool, false)">运行 tsr_sign.pt 标牌检测</button>
              <button type="button" class="btn sm secondary" @click="runTsrDetectOnPool(inspectPool, true)">检测并剔除无标牌帧</button>
              <button type="button" class="btn sm" @click="sendToWorkbench(inspectPool)">确认合格 · 送入仿真 →</button>
              <button type="button" class="btn sm secondary" @click="inspectPool = null">收起</button>
            </div>
          </div>

          <div v-if="inspectPool.quality_summary?.time_dist?.length" style="display: flex; gap: 10px; flex-wrap: wrap">
            <span v-for="t in inspectPool.quality_summary.time_dist" :key="t.name" class="badge neutral">
              {{ t.name }}：<b class="mono">{{ t.count }}</b> 帧
            </span>
            <span v-for="r in (inspectPool.quality_summary.res_dist || [])" :key="r.name" class="badge neutral">
              分辨率 {{ r.name }}：<b class="mono">{{ r.count }}</b>
            </span>
          </div>

          <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px">
            <div class="tabs">
              <button type="button" :class="{ active: inspectTimeFilter === '' }" @click="setInspectTimeFilter('')">全部</button>
              <button type="button" :class="{ active: inspectTimeFilter === 'day' }" @click="setInspectTimeFilter('day')">仅看白天</button>
              <button type="button" :class="{ active: inspectTimeFilter === 'night' }" @click="setInspectTimeFilter('night')">仅看黑夜/暗光</button>
            </div>
            <div style="display: flex; align-items: center; gap: 8px; font-size: 12px">
              <span class="muted mono">共 {{ inspectFilteredTotal }} 帧 · 第 {{ inspectPage }} / {{ inspectTotalPages }} 页</span>
              <button type="button" class="btn sm secondary" :disabled="inspectPage <= 1 || inspectLoading" @click="fetchPoolPage(inspectPool.pool_id, inspectPage - 1)">上一页</button>
              <button type="button" class="btn sm secondary" :disabled="inspectPage >= inspectTotalPages || inspectLoading" @click="fetchPoolPage(inspectPool.pool_id, inspectPage + 1)">下一页</button>
            </div>
          </div>

          <div v-if="inspectLoading" class="muted" style="padding: 16px 0; font-size: 12px">正在加载本页原图与标签…</div>
          <div v-else-if="inspectSamples.length" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(136px, 1fr)); gap: 8px">
            <div
              v-for="sf in inspectSamples"
              :key="sf.asset_id"
              style="background: #0D141D; border: 1px solid var(--border); border-radius: 6px; overflow: hidden; cursor: pointer"
              @click="previewFrame = sf"
            >
              <img :src="thumbUrl(sf.path, 320)" :alt="sf.name" loading="lazy" style="width: 100%; height: 78px; object-fit: cover; display: block" />
              <div style="padding: 4px 6px; font-size: 11px; display: flex; justify-content: space-between; align-items: center">
                <span class="muted">{{ sf.time_tag }}</span>
                <span
                  v-if="tsrBoxCount(sf) > 0"
                  class="mono"
                  style="color: #FBBF24; font-weight: 700"
                >
                  TSR {{ tsrBoxCount(sf) }} 框
                </span>
                <span v-else class="mono muted">无 TSR</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 已有 Mining 项目实时分布与样本预览（基于像素亮度 + YOLO 检测） -->
    <div class="panel" style="padding: 14px 16px; display: flex; flex-direction: column; gap: 12px">
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap">
        <div style="display: flex; align-items: center; gap: 10px">
          <strong style="font-size: 14px">Mining 历史项目分布看板（像素亮度昼夜判定 + YOLO 标签）</strong>
          <select v-model="selectedProject" style="min-width: 220px">
            <option value="">全部项目</option>
            <option v-for="p in projects" :key="p.id" :value="p.name">
              {{ p.display_name }} ({{ formatNum(p.asset_count) }} 帧)
            </option>
          </select>
        </div>
        <span v-if="stats" class="muted mono" style="font-size: 11.5px">
          总帧 {{ formatNum(stats.total_assets) }} · 抽样 {{ stats.sampled }} 帧
        </span>
      </div>

      <div v-if="statsLoading" class="muted" style="padding: 12px 0; font-size: 12.5px">正在读取像素亮度与 YOLO 分布…</div>
      <div v-else-if="stats" style="display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px">
        <div style="background: rgba(13, 20, 29, 0.7); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px">
          <div class="muted" style="font-size: 11.5px; margin-bottom: 8px">昼夜光照分布（基于图像真实像素亮度）</div>
          <div v-for="item in stats.time_dist" :key="item.name" style="display: flex; align-items: center; gap: 8px; margin-bottom: 6px; font-size: 12px">
            <span style="width: 72px; flex-shrink: 0">{{ item.name }}</span>
            <div class="progress-track" style="flex: 1"><i :style="{ width: barPct(item.count, stats.time_dist) }" /></div>
            <span class="mono muted" style="width: 40px; text-align: right">{{ item.count }}</span>
          </div>
        </div>

        <div style="background: rgba(13, 20, 29, 0.7); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px">
          <div class="muted" style="font-size: 11.5px; margin-bottom: 8px">天气标签分布</div>
          <div v-for="item in stats.weather_dist" :key="item.name" style="display: flex; align-items: center; gap: 8px; margin-bottom: 6px; font-size: 12px">
            <span style="width: 96px; flex-shrink: 0">{{ item.name }}</span>
            <div class="progress-track done" style="flex: 1"><i :style="{ width: barPct(item.count, stats.weather_dist) }" /></div>
            <span class="mono muted" style="width: 40px; text-align: right">{{ item.count }}</span>
          </div>
        </div>

        <div style="background: rgba(13, 20, 29, 0.7); border: 1px solid var(--border); border-radius: 8px; padding: 10px 12px">
          <div class="muted" style="font-size: 11.5px; margin-bottom: 8px">YOLO 检测标签（点击填入筛选词）</div>
          <div style="display: flex; flex-wrap: wrap; gap: 6px">
            <button
              v-for="item in stats.label_dist.slice(0, 10)"
              :key="item.name"
              type="button"
              class="badge neutral"
              style="cursor: pointer; border: 1px solid var(--border)"
              @click="sourceMode = 'mining_project'; keyword = item.name"
            >
              <span>{{ item.name }}</span>
              <b class="mono" style="margin-left: 4px; color: #6EA8FE">{{ item.count }}</b>
            </button>
          </div>
        </div>
      </div>

      <div v-if="stats && stats.samples.length" style="display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px">
        <div
          v-for="sf in stats.samples.slice(0, 8)"
          :key="sf.asset_id"
          style="background: #0D141D; border: 1px solid var(--border); border-radius: 6px; overflow: hidden; cursor: pointer"
          @click="previewFrame = sf"
        >
          <img :src="thumbUrl(sf.path, 360)" :alt="sf.name" loading="lazy" style="width: 100%; height: 88px; object-fit: cover; display: block" />
          <div style="padding: 5px 7px; display: flex; align-items: center; justify-content: space-between; font-size: 11px">
            <span class="muted">{{ sf.time_tag }}</span>
            <span
              v-if="tsrBoxCount(sf) > 0"
              class="mono"
              style="color: #FBBF24; font-weight: 700"
            >
              TSR {{ tsrBoxCount(sf) }} 框
            </span>
            <span v-else class="mono muted">无 TSR</span>
          </div>
        </div>
      </div>
    </div>

    <!-- 图片与 Label 叠框大图查看弹窗 -->
    <div
      v-if="previewFrame"
      style="position: fixed; inset: 0; background: rgba(0,0,0,0.78); z-index: 1200; display: flex; align-items: center; justify-content: center; padding: 24px"
      @click.self="previewFrame = null"
    >
      <div class="panel" style="width: min(1080px, 95vw); max-height: 92vh; overflow: auto; padding: 16px; display: flex; flex-direction: column; gap: 12px">
        <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px">
          <div style="display: flex; align-items: center; gap: 8px">
            <strong>{{ previewFrame.name }}</strong>
            <span class="badge neutral">{{ previewFrame.time_tag }}</span>
            <span class="badge warn">TSR {{ tsrBoxCount(previewFrame) }} 框</span>
            <span v-if="!tsrOnlyBoxes" class="badge running">全部 {{ previewFrame.boxes.length }} 框</span>
          </div>
          <div style="display: flex; align-items: center; gap: 10px">
            <button type="button" class="btn sm secondary" @click="stepPreviewFrame(-1)">← 上一帧</button>
            <button type="button" class="btn sm secondary" @click="stepPreviewFrame(1)">下一帧 →</button>
            <label style="display: flex; align-items: center; gap: 5px; font-size: 12px; cursor: pointer">
              <input v-model="tsrOnlyBoxes" type="checkbox" />
              <span>仅看 TSR 标牌框</span>
            </label>
            <label style="display: flex; align-items: center; gap: 5px; font-size: 12px; cursor: pointer">
              <input v-model="showBoxes" type="checkbox" />
              <span>显示框</span>
            </label>
            <button type="button" class="btn sm secondary" @click="previewFrame = null">关闭</button>
          </div>
        </div>

        <div style="position: relative; width: 100%; background: #000; border-radius: 6px; overflow: hidden">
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
                {{ isTsrBox(b) ? 'TSR · ' : '' }}{{ b.label }} {{ (b.confidence * 100).toFixed(0) }}%
              </text>
            </g>
          </svg>
        </div>

        <div class="mono muted" style="font-size: 11.5px; word-break: break-all">
          原图路径：{{ previewFrame.path }}
        </div>
      </div>
    </div>
  </div>
</template>
