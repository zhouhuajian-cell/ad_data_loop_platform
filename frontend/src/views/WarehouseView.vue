<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useUiStore } from "../stores/ui";
import SvgIcon from "../components/SvgIcon.vue";
import ClipFlow from "./ClipFlow.vue";

const route = useRoute();
const router = useRouter();
const ui = useUiStore();

const tab = ref<"dashboard" | "datasets" | "clips" | "tar">("dashboard");
const loading = ref(false);
const error = ref("");

// Core warehouse data
const datasets = ref<any[]>([]);
const records = ref<any[]>([]);
const assets = ref<any>(null);
const clipData = ref<any>(null);
const clipProjects = ref<any[]>([]);
const clipProject = ref("");

// Mining raw warehouse telemetry
const miningProjects = ref<any[]>([]);
const miningTotalFrames = ref(0);
const cacheFrames = ref(0);
const cursorCount = ref(0);
const cleanPoolsCount = ref(0);
const cleanPoolsFrames = ref(0);
const selectedMiningProject = ref("");
const analytics = ref<any>(null);
const analyticsLoading = ref(false);
const sampleLabel = ref("");
const samples = ref<any[]>([]);
const samplesLoading = ref(false);

// Dataset table filters & export (aligned with TaskCenterView)
const query = ref("");
const country = ref("");
const quality = ref("");
const moduleFilter = ref("ALL");
const selectedJobs = ref<Record<string, boolean>>({});
const exportPath = ref("/mnt/Data_Platform/delivery");
const exporting = ref(false);

const datasetsFiltered = computed(() =>
  datasets.value.filter((d: any) => {
    const mod = String(d.module || "TSR").toUpperCase();
    if (moduleFilter.value !== "ALL" && mod !== moduleFilter.value) return false;
    if (country.value && d.country !== country.value) return false;
    if (quality.value && (d.quality_status || "unchecked") !== quality.value) return false;
    const q = query.value.trim().toLowerCase();
    if (q && !`${d.job} ${d.dataset || ""} ${d.country || ""}`.toLowerCase().includes(q)) return false;
    return true;
  }),
);

const selectedJobList = computed(() =>
  datasetsFiltered.value.filter((d: any) => selectedJobs.value[d.job]),
);

const allFilteredSelected = computed(
  () =>
    datasetsFiltered.value.length > 0 &&
    datasetsFiltered.value.every((d: any) => selectedJobs.value[d.job]),
);

const countries = computed(() => [
  ...new Set(datasets.value.map((d: any) => d.country).filter(Boolean)),
]);
const distCountry = computed(() => countBy(datasets.value, (d: any) => d.country || "未知"));
const distModule = computed(() => countBy(datasets.value, (d: any) => String(d.module || "TSR").toUpperCase()));
const distTarType = computed(() => countBy(records.value, (r: any) => r.mode || r.type || r.module || "其他"));
const distTarCountry = computed(() => countBy(records.value, (r: any) => r.country || countryOf(r.job) || "未知"));
const distTarState = computed(() => countBy(records.value, (r: any) => r.status || "done"));
const totalAssets = computed(
  () =>
    Number(assets.value?.tsr?.total || 0) +
    Number(assets.value?.obj?.total || 0) +
    Number(assets.value?.gnd?.total || 0),
);
const datasetCountryMax = computed(() => Math.max(1, ...distCountry.value.map((x) => x.count)));

const palette = ["#3b82f6", "#10b981", "#f59e0b", "#a855f7", "#ec4899"];
const donutBg = computed(() => {
  const total = distModule.value.reduce((s, x) => s + x.count, 0) || 1;
  let acc = 0;
  const parts = distModule.value.map((x, i) => {
    const from = acc;
    acc += (x.count / total) * 100;
    return `${palette[i % palette.length]} ${from}% ${acc}%`;
  });
  return `conic-gradient(${parts.join(",")})`;
});

const sortedMiningProjects = computed(() =>
  [...miningProjects.value].sort((a: any, b: any) => Number(b.asset_count || 0) - Number(a.asset_count || 0)),
);

const totalDatasetFrames = computed(() =>
  datasets.value.reduce((s: number, d: any) => s + Number(d.frames || 0), 0),
);
const totalDatasetTargets = computed(() =>
  datasets.value.reduce((s: number, d: any) => s + Number(d.targets || 0), 0),
);
const tsrTopCountries = computed(() => {
  const c = assets.value?.tsr?.countries || {};
  const list = Object.entries(c)
    .map(([name, count]) => ({ name, count: Number(count || 0) }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 8);
  const max = Math.max(1, ...list.map((x) => x.count));
  return list.map((x) => ({ ...x, pct: Math.round((x.count / max) * 100) }));
});
const tsrCountryCount = computed(() => Object.keys(assets.value?.tsr?.countries || {}).length);

const dayNightDonut = computed(() => {
  const dist: { name: string; count: number }[] = analytics.value?.time_dist || [];
  let day = 0;
  let night = 0;
  for (const item of dist) {
    const n = String(item.name || "");
    const c = Number(item.count || 0);
    if (n.includes("白") || n.toLowerCase().includes("day")) day += c;
    else night += c;
  }
  const total = Math.max(1, day + night);
  const dayPct = Math.round((day / total) * 100);
  const nightPct = 100 - dayPct;
  const C = 2 * Math.PI * 40;
  const dayLen = (day / total) * C;
  const nightLen = C - dayLen;
  return {
    day,
    night,
    total: day + night,
    dayPct,
    nightPct,
    dayDash: `${dayLen.toFixed(1)} ${(C - dayLen).toFixed(1)}`,
    nightDash: `${nightLen.toFixed(1)} ${(C - nightLen).toFixed(1)}`,
    nightOffset: `-${dayLen.toFixed(1)}`,
  };
});

const topLabelsList = computed(() => {
  const raw: { name: string; count: number }[] = analytics.value?.label_dist || [];
  const entries = raw
    .map((x: any) => ({ name: String(x.name || ""), count: Number(x.count || 0) }))
    .filter((e) => e.name)
    .sort((a, b) => b.count - a.count)
    .slice(0, 8);
  const max = Math.max(1, ...entries.map((e) => e.count));
  return entries.map((e) => ({ ...e, pct: Math.round((e.count / max) * 100) }));
});

const filteredSamples = computed(() => {
  const list = samples.value || [];
  if (!sampleLabel.value) return list.slice(0, 12);
  return list
    .filter((s: any) => (s.boxes || []).some((b: any) => b.label === sampleLabel.value))
    .slice(0, 12);
});

function projectSharePct(frames: number) {
  return Math.max(1, Math.round((frames / Math.max(1, miningTotalFrames.value)) * 100));
}

function fmtCompact(n: number) {
  if (!n) return "0";
  if (n >= 10000) return `${(n / 10000).toFixed(1)}w`;
  return n.toLocaleString();
}

function countBy(list: any[], fn: (x: any) => string) {
  const m: Record<string, number> = {};
  for (const x of list) {
    const k = String(fn(x) || "未知");
    m[k] = (m[k] || 0) + 1;
  }
  return Object.entries(m)
    .sort((a, b) => b[1] - a[1])
    .map(([name, count]) => ({ name, count }));
}

function countryOf(job: string) {
  return datasets.value.find((d: any) => d.job === job)?.country || "";
}

function fmtTime(v: any) {
  if (!v) return "—";
  const n = Number(v);
  if (Number.isFinite(n) && n > 1e9) {
    const d = new Date(n < 1e11 ? n * 1000 : n);
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    const dd = String(d.getDate()).padStart(2, "0");
    const hh = String(d.getHours()).padStart(2, "0");
    const mi = String(d.getMinutes()).padStart(2, "0");
    return `${mm}-${dd} ${hh}:${mi}`;
  }
  return String(v);
}

function fmtSize(n: any) {
  const v = Number(n || 0);
  if (!v) return "—";
  if (v < 1024) return `${v} B`;
  if (v < 1048576) return `${(v / 1024).toFixed(1)} KB`;
  return `${(v / 1048576).toFixed(1)} MB`;
}

function qualityLabel(s?: string) {
  return (
    ({
      passed: "质检通过",
      pending_review: "待复核",
      failed: "未通过",
      unchecked: "未检查",
    } as Record<string, string>)[s || "unchecked"] || s || "未检查"
  );
}

function qualityClass(s?: string) {
  if (s === "passed") return "done";
  if (s === "failed") return "failed";
  if (s === "pending_review") return "running";
  return "queued";
}

function annLabel(s?: string) {
  return (
    ({
      complete: "XML 完整",
      partial: "部分匹配",
      prelabel_only: "仅预标注",
      unknown: "未知",
    } as Record<string, string>)[s || "unknown"] || s || "未知"
  );
}

function toggleAllFiltered(checked: boolean) {
  const next = { ...selectedJobs.value };
  for (const d of datasetsFiltered.value) {
    if (checked) next[d.job] = true;
    else delete next[d.job];
  }
  selectedJobs.value = next;
}

async function exportDatasets(list: any[]) {
  if (!list.length) {
    ui.toast("请先勾选要导出的数据集", "warn");
    return;
  }
  const target = exportPath.value.trim();
  if (!target) {
    ui.toast("请填写导出目标目录", "warn");
    return;
  }
  exporting.value = true;
  try {
    const mods = [...new Set(list.map((d: any) => String(d.module || "TSR").toLowerCase()))];
    const jobs = list.map((d: any) => d.job);
    const r = await fetch("/api/delivery/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ modules: mods, path: target, jobs }),
    });
    const d = await r.json();
    if (!r.ok || !d.ok) throw new Error(d.error || "导出失败");
    ui.toast(`导出完成：${d.succeeded ?? jobs.length}/${d.total ?? jobs.length} → ${d.win || d.path || target}`, "success");
    const er = await fetch("/api/delivery/export_records");
    if (er.ok) records.value = (await er.json()).records || [];
  } catch (e: any) {
    ui.toast(String(e?.message || e || "导出失败"), "error");
  } finally {
    exporting.value = false;
  }
}

function quickCleanProject(proj: string) {
  router.push({ path: "/cleaning", query: { project: proj, create: "1" } });
}

async function selectMiningProject(proj: string) {
  selectedMiningProject.value = proj;
  sampleLabel.value = "";
  await loadMiningAnalytics();
}

function toggleSampleLabel(lbl: string) {
  sampleLabel.value = sampleLabel.value === lbl ? "" : lbl;
}

async function loadMiningAnalytics() {
  if (!selectedMiningProject.value) return;
  analyticsLoading.value = true;
  samplesLoading.value = true;
  try {
    const r = await fetch(
      `/api/mining/project_stats?project=${encodeURIComponent(selectedMiningProject.value)}&sample_limit=24`,
    );
    if (r.ok) {
      const d = await r.json();
      analytics.value = d;
      samples.value = d.samples || [];
    }
  } finally {
    analyticsLoading.value = false;
    samplesLoading.value = false;
  }
}

async function load() {
  loading.value = true;
  error.value = "";
  try {
    const [dr, er, ar, cr, mr, pr] = await Promise.all([
      fetch("/api/delivery/datasets"),
      fetch("/api/delivery/export_records"),
      fetch("/api/assets/distribution"),
      fetch("/api/clip-flow"),
      fetch("/api/mining/projects"),
      fetch("/api/mining/pools"),
    ]);
    const [dd, ed, ad, cd, md, pd] = await Promise.all([
      dr.json(),
      er.json(),
      ar.json(),
      cr.json(),
      mr.json(),
      pr.json(),
    ]);
    datasets.value = dd.datasets || [];
    records.value = ed.records || [];
    assets.value = ad;
    clipData.value = cd;
    clipProjects.value = cd.projects || [];
    if (!clipProject.value) clipProject.value = cd.project || clipProjects.value[0]?.project || "";

    miningProjects.value = md.projects || [];
    miningTotalFrames.value =
      Number(md.total_assets || md.total_frames || 0) ||
      miningProjects.value.reduce((s: number, p: any) => s + Number(p.asset_count || 0), 0);
    cacheFrames.value = Number(md.cache_frames || 0);
    cursorCount.value = Number(md.cursor_count || 0);
    const pools = pd.pools || [];
    cleanPoolsCount.value = pools.length;
    cleanPoolsFrames.value = pools.reduce(
      (s: number, p: any) => s + Number(p.frame_count || p.selected_frames || 0),
      0,
    );
    if (!selectedMiningProject.value && sortedMiningProjects.value.length) {
      selectedMiningProject.value = sortedMiningProjects.value[0].name || sortedMiningProjects.value[0].project;
    }

    await loadMiningAnalytics();
  } catch (e: any) {
    error.value = e?.message || String(e);
  } finally {
    loading.value = false;
  }
}

onMounted(() => {
  const qt = String(route.query.tab || "");
  if (qt === "datasets" || qt === "clips" || qt === "tar" || qt === "dashboard") {
    tab.value = qt;
  }
  load();
});
</script>

<template>
  <div class="page">
    <!-- 统一高级顶栏（对齐任务中心与数据清洗） -->
    <div class="page-head">
      <div style="display:flex;align-items:center;gap:14px;flex-wrap:wrap">
        <h1>数据仓库</h1>
        <div class="tabs">
          <button type="button" :class="{ active: tab === 'dashboard' }" @click="tab = 'dashboard'">
            总览仪表盘
          </button>
          <button type="button" :class="{ active: tab === 'datasets' }" @click="tab = 'datasets'">
            数据集管理 <small>{{ datasets.length }}</small>
          </button>
          <button type="button" :class="{ active: tab === 'clips' }" @click="tab = 'clips'">
            Clip 分布与判定
          </button>
          <button type="button" :class="{ active: tab === 'tar' }" @click="tab = 'tar'">
            Tar 交付包 <small>{{ records.length }}</small>
          </button>
        </div>
      </div>
      <div class="head-actions">
        <button type="button" class="btn secondary" :disabled="loading" @click="load">
          <SvgIcon name="refresh" :size="14" />
          <span>{{ loading ? "同步中…" : "刷新" }}</span>
        </button>
        <button
          v-if="selectedMiningProject"
          type="button"
          class="btn"
          @click="quickCleanProject(selectedMiningProject)"
        >
          <SvgIcon name="plus" :size="14" />
          <span>基于 {{ selectedMiningProject }} 清洗</span>
        </button>
      </div>
    </div>

    <div v-if="error" class="alert-box danger">
      <SvgIcon name="alert" :size="15" />
      <span>数据仓库同步异常：{{ error }}</span>
    </div>

    <!-- ==================== TAB 1: 总览仪表盘 ==================== -->
    <template v-if="tab === 'dashboard'">
      <div class="wh-kpi-grid">
        <div class="wh-kpi blue">
          <span class="wh-kpi-lbl">原始采集索引</span>
          <strong class="wh-kpi-val">{{ fmtCompact(miningTotalFrames) }}</strong>
          <span class="wh-kpi-sub">{{ miningProjects.length }} 个项目 · 零拷贝接入</span>
        </div>
        <div class="wh-kpi cyan">
          <span class="wh-kpi-lbl">Clip 片段库</span>
          <strong class="wh-kpi-val">{{ (clipData?.total || 0).toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ clipProjects.length }} 个项目 · {{ clipProject || "当前项目" }}</span>
        </div>
        <div class="wh-kpi emerald">
          <span class="wh-kpi-lbl">TSR 标牌资产</span>
          <strong class="wh-kpi-val">{{ Number(assets?.tsr?.total || 0).toLocaleString() }}</strong>
          <span class="wh-kpi-sub">覆盖 {{ tsrCountryCount }} 国 · OBJ {{ assets?.obj?.total || 0 }} / GND {{ assets?.gnd?.total || 0 }}</span>
        </div>
        <div class="wh-kpi purple">
          <span class="wh-kpi-lbl">仿真数据集</span>
          <strong class="wh-kpi-val">{{ datasets.length }}</strong>
          <span class="wh-kpi-sub">{{ totalDatasetFrames.toLocaleString() }} 帧 · {{ totalDatasetTargets.toLocaleString() }} 标牌</span>
        </div>
        <div class="wh-kpi amber">
          <span class="wh-kpi-lbl">清洗池 & 缓存</span>
          <strong class="wh-kpi-val">{{ cleanPoolsFrames.toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ cleanPoolsCount }} 池 · 缓存 {{ cacheFrames.toLocaleString() }} · Tar {{ records.length }}</span>
        </div>
      </div>

      <!-- 区域原始项目矩阵 -->
      <section class="panel" style="padding:16px 18px">
        <div class="wh-sec-head">
          <div>
            <strong>原始数据仓 · 区域项目矩阵</strong>
            <span class="muted">点击项目切换下方昼夜、标签分布与实时抽样</span>
          </div>
          <span class="muted mono" style="font-size:12px">{{ selectedMiningProject || "—" }}</span>
        </div>
        <div class="wh-proj-grid">
          <button
            v-for="p in sortedMiningProjects"
            :key="p.name"
            type="button"
            class="wh-proj-card"
            :class="{ active: selectedMiningProject === p.name }"
            @click="selectMiningProject(p.name)"
          >
            <div class="wh-proj-top">
              <strong class="wh-proj-name">{{ p.display_name || p.name }}</strong>
              <span class="wh-proj-pct">{{ projectSharePct(Number(p.asset_count || 0)) }}%</span>
            </div>
            <div class="wh-proj-num">{{ fmtCompact(Number(p.asset_count || 0)) }} <small>帧</small></div>
            <div class="wh-proj-bar">
              <span :style="{ width: projectSharePct(Number(p.asset_count || 0)) + '%' }"></span>
            </div>
          </button>
        </div>
      </section>

      <!-- 三栏核心分布图 -->
      <div class="wh-charts-grid">
        <!-- 1. 昼夜分布 SVG Donut -->
        <section class="panel wh-card">
          <div class="wh-sec-head">
            <strong>昼夜光照分布</strong>
            <span class="muted">{{ analyticsLoading ? "加载中…" : `${dayNightDonut.total.toLocaleString()} 抽样` }}</span>
          </div>
          <div class="wh-donut-wrap">
            <svg class="wh-donut-svg" viewBox="0 0 100 100">
              <circle cx="50" cy="50" r="40" fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="13" />
              <circle
                cx="50"
                cy="50"
                r="40"
                fill="none"
                stroke="#f59e0b"
                stroke-width="13"
                :stroke-dasharray="dayNightDonut.dayDash"
                transform="rotate(-90 50 50)"
              />
              <circle
                cx="50"
                cy="50"
                r="40"
                fill="none"
                stroke="#3b82f6"
                stroke-width="13"
                :stroke-dasharray="dayNightDonut.nightDash"
                :stroke-dashoffset="dayNightDonut.nightOffset"
                transform="rotate(-90 50 50)"
              />
              <text x="50" y="47" text-anchor="middle" fill="#f8fafc" font-size="14" font-weight="700">
                {{ dayNightDonut.dayPct }}%
              </text>
              <text x="50" y="61" text-anchor="middle" fill="#94a3b8" font-size="8">白天占比</text>
            </svg>
            <div class="wh-donut-legend">
              <div class="wh-leg-row">
                <i style="background:#f59e0b"></i>
                <span>白天</span>
                <b>{{ dayNightDonut.day.toLocaleString() }} ({{ dayNightDonut.dayPct }}%)</b>
              </div>
              <div class="wh-leg-row">
                <i style="background:#3b82f6"></i>
                <span>夜晚 / 暗光</span>
                <b>{{ dayNightDonut.night.toLocaleString() }} ({{ dayNightDonut.nightPct }}%)</b>
              </div>
            </div>
          </div>
        </section>

        <!-- 2. TSR 标牌按国家 Top-8 + 仿真数据集模块分布 -->
        <section class="panel wh-card">
          <div class="wh-sec-head">
            <strong>TSR 标牌按国家 Top-8</strong>
            <span class="muted">共 {{ Number(assets?.tsr?.total || 0).toLocaleString() }} 张 · {{ tsrCountryCount }} 国</span>
          </div>
          <div v-for="x in tsrTopCountries" :key="x.name" class="wh-hbar">
            <label>{{ x.name }}</label>
            <div class="wh-hbar-track"><i :style="{ width: x.pct + '%' }" /></div>
            <b>{{ x.count }}</b>
          </div>
          <div v-if="!tsrTopCountries.length" class="muted" style="padding:24px;text-align:center">暂无 TSR 统计</div>
        </section>

        <!-- 3. YOLO / 场景标签 Top-8 -->
        <section class="panel wh-card">
          <div class="wh-sec-head">
            <strong>YOLO / 场景标签 Top-8</strong>
            <span class="muted">{{ sampleLabel ? `已选: ${sampleLabel}` : "点击筛选抽样" }}</span>
          </div>
          <button
            v-for="lb in topLabelsList"
            :key="lb.name"
            type="button"
            class="wh-rank-btn"
            :class="{ active: sampleLabel === lb.name }"
            @click="toggleSampleLabel(lb.name)"
          >
            <span class="wh-rank-name">{{ lb.name }}</span>
            <span class="wh-rank-track"><i :style="{ width: lb.pct + '%' }" /></span>
            <b class="wh-rank-num">{{ lb.count.toLocaleString() }}</b>
          </button>
          <div v-if="!topLabelsList.length" class="muted" style="padding:24px;text-align:center">暂无标签统计</div>
        </section>
      </div>

      <!-- 12 帧实时抽样画廊 -->
      <section class="panel" style="padding:16px 18px">
        <div class="wh-sec-head">
          <div>
            <strong>原始库实时抽样 · {{ selectedMiningProject || "—" }}</strong>
            <span v-if="sampleLabel" class="mod-badge tsr" style="margin-left:8px">{{ sampleLabel }}</span>
          </div>
          <div style="display:flex;gap:8px">
            <button v-if="sampleLabel" type="button" class="btn sm secondary" @click="toggleSampleLabel(sampleLabel)">
              清除筛选
            </button>
            <button type="button" class="btn sm secondary" :disabled="samplesLoading" @click="loadMiningAnalytics">
              {{ samplesLoading ? "抽样中…" : "换一批" }}
            </button>
          </div>
        </div>
        <div class="wh-thumb-grid">
          <div v-for="(s, idx) in filteredSamples" :key="s.asset_id || idx" class="wh-thumb-card">
            <img :src="`/api/mining/thumb?path=${encodeURIComponent(s.path)}`" loading="lazy" alt="sample" />
            <div class="wh-thumb-meta">
              <span>{{ s.time_tag || "—" }}</span>
              <span>{{ s.width && s.height ? `${s.width}×${s.height}` : "" }}</span>
            </div>
          </div>
          <div v-if="!filteredSamples.length && !samplesLoading" class="muted" style="grid-column:1/-1;text-align:center;padding:24px">
            暂无抽样图片
          </div>
        </div>
      </section>
    </template>

    <!-- ==================== TAB 2: 数据集管理（与任务中心 100% 统一） ==================== -->
    <template v-else-if="tab === 'datasets'">
      <div class="filter-bar">
        <div class="seg-tabs">
          <button type="button" :class="{ active: moduleFilter === 'ALL' }" @click="moduleFilter = 'ALL'">
            全部 <small>{{ datasets.length }}</small>
          </button>
          <button type="button" :class="{ active: moduleFilter === 'TSR' }" @click="moduleFilter = 'TSR'">
            TSR
          </button>
          <button type="button" :class="{ active: moduleFilter === 'OBJ' }" @click="moduleFilter = 'OBJ'">
            OBJ
          </button>
          <button type="button" :class="{ active: moduleFilter === 'GND' }" @click="moduleFilter = 'GND'">
            GND
          </button>
        </div>

        <div class="filter-right">
          <select v-model="country">
            <option value="">国家：全部</option>
            <option v-for="c in countries" :key="c" :value="c">{{ c }}</option>
          </select>
          <select v-model="quality">
            <option value="">质量：全部</option>
            <option value="passed">质检通过</option>
            <option value="pending_review">待复核</option>
            <option value="failed">未通过</option>
            <option value="unchecked">未检查</option>
          </select>
          <div class="search-box">
            <SvgIcon name="search" :size="14" />
            <input v-model="query" placeholder="搜索数据集 / 任务 ID / 国家…" />
          </div>
        </div>
      </div>

      <!-- 导出控制条 -->
      <div class="wh-export-bar">
        <span class="muted" style="font-size:12px">
          已筛选 <b style="color:var(--text)">{{ datasetsFiltered.length }}</b> 个数据集
          <template v-if="selectedJobList.length"> · 已勾选 <b style="color:#60a5fa">{{ selectedJobList.length }}</b> 个</template>
        </span>
        <div style="display:flex;gap:8px;align-items:center">
          <input
            v-model="exportPath"
            placeholder="导出目标目录（如 /mnt/Data_Platform/delivery）"
            style="height:30px;width:270px;font-size:12px"
          />
          <button
            type="button"
            class="btn sm"
            :disabled="exporting || !selectedJobList.length"
            @click="exportDatasets(selectedJobList)"
          >
            {{ exporting ? "导出中…" : `批量导出选中 (${selectedJobList.length})` }}
          </button>
        </div>
      </div>

      <!-- 与任务中心完全一致的紧凑数据表 -->
      <div class="table-wrap">
        <table class="data-table">
          <colgroup>
            <col style="width: 36px" />
            <col style="width: 22%" />
            <col style="width: 7%" />
            <col style="width: 8%" />
            <col style="width: 7%" />
            <col style="width: 8%" />
            <col style="width: 10%" />
            <col style="width: 10%" />
            <col style="width: 10%" />
            <col style="width: 132px" />
          </colgroup>
          <thead>
            <tr>
              <th>
                <input
                  type="checkbox"
                  :checked="allFilteredSelected"
                  @change="toggleAllFiltered(($event.target as HTMLInputElement).checked)"
                />
              </th>
              <th>数据集 / 任务 ID</th>
              <th>模块</th>
              <th>国家</th>
              <th>版本</th>
              <th>帧数</th>
              <th>标注状态</th>
              <th>质量状态</th>
              <th>创建时间</th>
              <th class="col-sticky-right">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="d in datasetsFiltered" :key="d.job">
              <td>
                <input type="checkbox" v-model="selectedJobs[d.job]" />
              </td>
              <td>
                <div class="task-title-cell">
                  <strong :title="d.dataset || d.job">{{ d.dataset || d.job }}</strong>
                  <div class="task-id-sub mono">
                    <span :title="d.job">{{ d.job }}</span>
                  </div>
                </div>
              </td>
              <td>
                <span class="mod-badge" :class="String(d.module || 'tsr').toLowerCase()">
                  {{ String(d.module || "TSR").toUpperCase() }}
                </span>
              </td>
              <td>{{ d.country || "—" }}</td>
              <td class="mono muted">{{ d.version || "—" }}</td>
              <td class="mono">{{ Number(d.frames || 0).toLocaleString() }}</td>
              <td><span class="muted" style="font-size:12px">{{ annLabel(d.annotation_status) }}</span></td>
              <td>
                <span class="status-pill" :class="qualityClass(d.quality_status)">
                  <i class="status-dot"></i>
                  {{ qualityLabel(d.quality_status) }}
                </span>
              </td>
              <td class="mono muted" style="font-size:12px">{{ fmtTime(d.created) }}</td>
              <td class="col-sticky-right">
                <div style="display:flex;gap:6px;align-items:center">
                  <button
                    type="button"
                    class="btn sm secondary"
                    @click="router.push(`/results/${encodeURIComponent(d.job)}`)"
                  >
                    查看
                  </button>
                  <button
                    type="button"
                    class="btn sm"
                    :disabled="exporting"
                    @click="exportDatasets([d])"
                  >
                    导出
                  </button>
                </div>
              </td>
            </tr>
            <tr v-if="!datasetsFiltered.length">
              <td colspan="10" class="muted" style="text-align:center;padding:36px">暂无匹配数据集</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>

    <!-- ==================== TAB 3: Clip 分布与判定 ==================== -->
    <template v-else-if="tab === 'clips'">
      <ClipFlow />
    </template>

    <!-- ==================== TAB 4: Tar 交付包 ==================== -->
    <template v-else>
      <div class="wh-charts-grid">
        <section class="panel wh-card">
          <div class="wh-sec-head"><strong>按导出类型</strong><span class="muted">{{ records.length }} 包</span></div>
          <div v-for="x in distTarType" :key="x.name" class="wh-hbar">
            <label>{{ x.name }}</label>
            <div class="wh-hbar-track"><i :style="{ width: (x.count / Math.max(1, records.length)) * 100 + '%' }" /></div>
            <b>{{ x.count }}</b>
          </div>
        </section>
        <section class="panel wh-card">
          <div class="wh-sec-head"><strong>按国家 / 区域</strong></div>
          <div v-for="x in distTarCountry" :key="x.name" class="wh-hbar">
            <label>{{ x.name }}</label>
            <div class="wh-hbar-track"><i :style="{ width: (x.count / Math.max(1, records.length)) * 100 + '%' }" /></div>
            <b>{{ x.count }}</b>
          </div>
        </section>
        <section class="panel wh-card">
          <div class="wh-sec-head"><strong>按交付状态</strong></div>
          <div v-for="x in distTarState" :key="x.name" class="wh-hbar">
            <label>{{ x.name }}</label>
            <div class="wh-hbar-track"><i :style="{ width: (x.count / Math.max(1, records.length)) * 100 + '%' }" /></div>
            <b>{{ x.count }}</b>
          </div>
        </section>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <colgroup>
            <col style="width: 22%" />
            <col style="width: 8%" />
            <col style="width: 10%" />
            <col style="width: 38%" />
            <col style="width: 10%" />
            <col style="width: 12%" />
          </colgroup>
          <thead>
            <tr>
              <th>任务 ID</th>
              <th>模块</th>
              <th>导出模式</th>
              <th>交付文件路径</th>
              <th>大小</th>
              <th>导出时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in records" :key="i">
              <td class="mono">{{ r.job || "—" }}</td>
              <td>
                <span class="mod-badge" :class="String(r.module || r.type || 'tsr').toLowerCase()">
                  {{ String(r.module || r.type || "TSR").toUpperCase() }}
                </span>
              </td>
              <td>{{ r.mode || "—" }}</td>
              <td class="mono muted" style="font-size:11.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" :title="r.tar || r.path || r.out">
                {{ r.tar || r.path || r.out || "—" }}
              </td>
              <td class="mono">{{ fmtSize(r.size || r.bytes) }}</td>
              <td class="mono muted" style="font-size:12px">{{ fmtTime(r.created || r.at) }}</td>
            </tr>
            <tr v-if="!records.length">
              <td colspan="6" class="muted" style="text-align:center;padding:36px">暂无导出记录</td>
            </tr>
          </tbody>
        </table>
      </div>
    </template>
  </div>
</template>

<style scoped>
.wh-sec-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}
.wh-sec-head strong {
  font-size: 13.5px;
  font-weight: 600;
}
.wh-sec-head .muted {
  font-size: 12px;
  margin-left: 8px;
}
.wh-card {
  padding: 16px 18px;
  display: flex;
  flex-direction: column;
}
.wh-mini-donut-row {
  display: flex;
  align-items: center;
  gap: 18px;
  padding-bottom: 12px;
  margin-bottom: 10px;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}
.wh-conic-donut {
  width: 72px;
  height: 72px;
  border-radius: 50%;
  position: relative;
  flex: none;
}
.wh-conic-donut::after {
  content: "";
  position: absolute;
  inset: 16px;
  border-radius: 50%;
  background: var(--bg-panel, #111827);
}
.wh-hbar {
  display: grid;
  grid-template-columns: 92px minmax(0, 1fr) 40px;
  gap: 10px;
  align-items: center;
  margin: 6px 0;
  font-size: 12px;
}
.wh-hbar label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-muted);
}
.wh-hbar-track {
  height: 7px;
  border-radius: 99px;
  background: rgba(255, 255, 255, 0.06);
  overflow: hidden;
}
.wh-hbar-track i {
  display: block;
  height: 100%;
  border-radius: 99px;
  background: linear-gradient(90deg, #2563eb, #60a5fa);
}
.wh-hbar b {
  text-align: right;
  font-variant-numeric: tabular-nums;
}
.wh-thumb-grid {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
}
.wh-export-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  padding: 10px 14px;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.025);
  border: 1px solid rgba(255, 255, 255, 0.06);
}
@media (max-width: 1280px) {
  .wh-thumb-grid {
    grid-template-columns: repeat(4, minmax(0, 1fr));
  }
}
@media (max-width: 768px) {
  .wh-thumb-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
