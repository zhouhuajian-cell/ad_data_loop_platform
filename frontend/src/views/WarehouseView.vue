<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import ClipFlow from "./ClipFlow.vue";

const router = useRouter();
const tab = ref("dashboard");
const loading = ref(false);
const error = ref("");

// Simulation datasets, tar records, assets, clips
const datasets = ref<any[]>([]);
const records = ref<any[]>([]);
const assets = ref<any>(null);
const clips = ref<any>(null);
const clipProjects = ref<any[]>([]);
const clipProject = ref("");
const clipDim = ref("time");
const clipData = ref<any>(null);

// Mining raw data warehouse (projects, cache, cursor, analytics, samples)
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

// Dataset table filters & export
const query = ref("");
const country = ref("");
const quality = ref("");
const moduleFilter = ref("");
const selectedJobs = ref<Record<string, boolean>>({});
const exportPath = ref("/mnt/Data_Platform/delivery");
const exporting = ref(false);
const exportMsg = ref("");
const exportIsErr = ref(false);

const selectedJobList = computed(() =>
  datasetsFiltered.value.filter((d: any) => selectedJobs.value[d.job]).map((d: any) => d),
);
const allFilteredSelected = computed(
  () =>
    datasetsFiltered.value.length > 0 &&
    datasetsFiltered.value.every((d: any) => selectedJobs.value[d.job]),
);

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
    exportIsErr.value = true;
    exportMsg.value = "请先勾选或选择要导出的数据集";
    return;
  }
  const target = exportPath.value.trim();
  if (!target) {
    exportIsErr.value = true;
    exportMsg.value = "请填写导出目标目录";
    return;
  }
  exporting.value = true;
  exportMsg.value = "";
  exportIsErr.value = false;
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
    exportIsErr.value = false;
    exportMsg.value = `导出完成：成功 ${d.succeeded ?? jobs.length}/${d.total ?? jobs.length} → ${d.win || d.path || target}`;
    const er = await fetch("/api/delivery/export_records");
    if (er.ok) records.value = (await er.json()).records || [];
  } catch (e: any) {
    exportIsErr.value = true;
    exportMsg.value = String(e?.message || e || "导出失败");
  } finally {
    exporting.value = false;
  }
}

const tabs = [
  ["dashboard", "总览仪表盘"],
  ["datasets", "数据集管理"],
  ["clips", "Clip 分布与判定"],
  ["datasetDist", "数据集分布"],
  ["tarDist", "Tar 分布"],
];

const clipProjectName = computed(() => clipProject.value || clipData.value?.project || "");
const datasetsFiltered = computed(() =>
  datasets.value.filter(
    (d: any) =>
      (!query.value ||
        `${d.job} ${d.dataset} ${d.country}`.toLowerCase().includes(query.value.toLowerCase())) &&
      (!country.value || d.country === country.value) &&
      (!quality.value || d.quality_status === quality.value) &&
      (!moduleFilter.value || (d.module || "TSR") === moduleFilter.value),
  ),
);
const countries = computed(() => [
  ...new Set(datasets.value.map((d: any) => d.country).filter(Boolean)),
]);
const distCountry = computed(() => countBy(datasets.value, (d: any) => d.country || "未知"));
const distModule = computed(() => countBy(datasets.value, (d: any) => d.module || "TSR"));
const distQuality = computed(() =>
  countBy(datasets.value, (d: any) => d.quality_status || "unchecked"),
);
const distAnn = computed(() =>
  countBy(datasets.value, (d: any) => d.annotation_status || "unknown"),
);
const distTarType = computed(() =>
  countBy(records.value, (r: any) => r.mode || r.type || r.module || "其他"),
);
const distTarCountry = computed(() =>
  countBy(records.value, (r: any) => r.country || countryOf(r.job) || "未知"),
);
const distTarState = computed(() => countBy(records.value, (r: any) => r.status || "done"));
const totalAssets = computed(
  () =>
    Number(assets.value?.tsr?.total || 0) +
    Number(assets.value?.obj?.total || 0) +
    Number(assets.value?.gnd?.total || 0),
);
const clipFacetBars = computed(() =>
  (clipData.value?.facets || []).map((f: any) => ({ name: f.val, count: f.n })),
);
const datasetCountryMax = computed(() => Math.max(1, ...distCountry.value.map((x) => x.count)));
const moduleMax = computed(() => Math.max(1, ...distModule.value.map((x) => x.count)));
const qualityMax = computed(() => Math.max(1, ...distQuality.value.map((x) => x.count)));
const clipMax = computed(() => Math.max(1, ...clipFacetBars.value.map((x) => x.count)));

const palette = ["#3b82f6", "#22c55e", "#f59e0b", "#a855f7", "#ec4899"];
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

// Mining warehouse computed analytics
const sortedMiningProjects = computed(() =>
  [...miningProjects.value].sort((a: any, b: any) => (b.frames || 0) - (a.frames || 0)),
);

const dayNightDonut = computed(() => {
  const t = analytics.value?.time_of_day || {};
  const day = Number(t["白天"] || t["day"] || 0);
  const night =
    Number(t["夜晚"] || t["night"] || 0) + Number(t["黄昏"] || t["dusk"] || 0);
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

const resolutionList = computed(() => {
  const res = analytics.value?.resolutions || {};
  const entries = Object.entries(res)
    .map(([name, count]) => ({ name, count: Number(count || 0) }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 6);
  const max = Math.max(1, ...entries.map((e) => e.count));
  return entries.map((e) => ({ ...e, pct: Math.round((e.count / max) * 100) }));
});

const topLabelsList = computed(() => {
  const raw = analytics.value?.top_labels || analytics.value?.labels || [];
  let entries: { name: string; count: number }[] = [];
  if (Array.isArray(raw)) {
    entries = raw.map((x: any) =>
      Array.isArray(x)
        ? { name: String(x[0]), count: Number(x[1] || 0) }
        : { name: String(x.label || x.name || ""), count: Number(x.count || x.n || 0) },
    );
  } else if (raw && typeof raw === "object") {
    entries = Object.entries(raw).map(([name, count]) => ({ name, count: Number(count || 0) }));
  }
  entries = entries.filter((e) => e.name).sort((a, b) => b.count - a.count).slice(0, 8);
  const max = Math.max(1, ...entries.map((e) => e.count));
  return entries.map((e) => ({ ...e, pct: Math.round((e.count / max) * 100) }));
});

function projectSharePct(frames: number) {
  const total = Math.max(1, miningTotalFrames.value);
  return Math.max(1, Math.round((frames / total) * 100));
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
  if (!v) return "-";
  const n = Number(v);
  if (Number.isFinite(n) && n > 1e9)
    return new Date(n < 1e11 ? n * 1000 : n).toLocaleString();
  return String(v);
}

function fmtSize(n: any) {
  const v = Number(n || 0);
  if (!v) return "-";
  if (v < 1024) return `${v} B`;
  if (v < 1048576) return `${(v / 1024).toFixed(1)} KB`;
  return `${(v / 1048576).toFixed(1)} MB`;
}

function quickCleanProject(proj: string) {
  router.push({ path: "/cleaning", query: { project: proj, create: "1" } });
}

async function selectMiningProject(proj: string) {
  selectedMiningProject.value = proj;
  sampleLabel.value = "";
  await Promise.all([loadMiningAnalytics(), loadMiningSamples()]);
}

async function toggleSampleLabel(lbl: string) {
  sampleLabel.value = sampleLabel.value === lbl ? "" : lbl;
  await loadMiningSamples();
}

async function loadMiningAnalytics() {
  if (!selectedMiningProject.value) return;
  analyticsLoading.value = true;
  try {
    const r = await fetch(
      `/api/mining/analytics?project=${encodeURIComponent(selectedMiningProject.value)}`,
    );
    if (r.ok) analytics.value = await r.json();
  } finally {
    analyticsLoading.value = false;
  }
}

async function loadMiningSamples() {
  if (!selectedMiningProject.value) return;
  samplesLoading.value = true;
  try {
    const q = new URLSearchParams({
      project: selectedMiningProject.value,
      limit: "12",
    });
    if (sampleLabel.value) q.set("label", sampleLabel.value);
    const r = await fetch(`/api/mining/samples?${q.toString()}`);
    if (r.ok) {
      const d = await r.json();
      samples.value = d.samples || d.items || [];
    }
  } finally {
    samplesLoading.value = false;
  }
}

async function loadClips() {
  if (!clipProject.value) return;
  const r = await fetch(
    `/api/clip-flow?project=${encodeURIComponent(clipProject.value)}&dim=${encodeURIComponent(clipDim.value)}&page=1`,
  );
  if (r.ok) clipData.value = await r.json();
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
      fetch("/api/mining/clean_pools"),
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
    clips.value = cd;
    clipProjects.value = cd.projects || [];
    if (!clipProject.value)
      clipProject.value = cd.project || clipProjects.value[0]?.project || "";

    miningProjects.value = md.projects || [];
    miningTotalFrames.value =
      Number(md.total_frames || 0) ||
      miningProjects.value.reduce((s: number, p: any) => s + Number(p.frames || 0), 0);
    cacheFrames.value = Number(md.cache_frames || 0);
    cursorCount.value = Number(md.cursor_count || 0);
    const pools = pd.pools || [];
    cleanPoolsCount.value = pools.length;
    cleanPoolsFrames.value = pools.reduce(
      (s: number, p: any) => s + Number(p.selected_frames || p.frames || 0),
      0,
    );
    if (!selectedMiningProject.value && sortedMiningProjects.value.length) {
      selectedMiningProject.value = sortedMiningProjects.value[0].project || sortedMiningProjects.value[0].name;
    }

    await Promise.all([loadClips(), loadMiningAnalytics(), loadMiningSamples()]);
  } catch (e: any) {
    error.value = e?.message || String(e);
  } finally {
    loading.value = false;
  }
}

onMounted(load);
</script>

<template>
  <div class="wh wh-dashboard">
    <div class="page-head" style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap">
      <div>
        <h1>数据仓库</h1>
        <p class="muted" style="margin:4px 0 0;font-size:12px">
          原始采集索引库 · 仿真数据集 · Clip 9 维分布 · 昼夜/分辨率/标签遥测与 Tar 交付包统一管理
        </p>
      </div>
      <div style="display:flex;gap:8px;align-items:center">
        <span v-if="assets?.ok" class="tag-pill">
          素材 TSR {{ assets.tsr?.total }} · OBJ {{ assets.obj?.total }} · GND {{ assets.gnd?.total }}
        </span>
        <button class="btn secondary" :disabled="loading" @click="load">
          {{ loading ? "加载中…" : "刷新" }}
        </button>
      </div>
    </div>

    <div class="tabs" style="margin:16px 0">
      <button v-for="[k, label] in tabs" :key="k" :class="{ active: tab === k }" @click="tab = k">
        {{ label }}
      </button>
    </div>

    <div v-if="error" class="alert-box danger">{{ error }}</div>

    <!-- ==================== TAB 1: 总览仪表盘 ==================== -->
    <template v-if="tab === 'dashboard'">
      <!-- 6-KPI Executive Telemetry Strip -->
      <div class="wh-kpi-grid" style="grid-template-columns:repeat(6,minmax(0,1fr));margin-bottom:16px">
        <div class="wh-kpi blue">
          <span class="wh-kpi-lbl">原始索引总量</span>
          <strong class="wh-kpi-val">{{ fmtCompact(miningTotalFrames) }}</strong>
          <span class="wh-kpi-sub">{{ miningProjects.length }} 个区域项目</span>
        </div>
        <div class="wh-kpi emerald">
          <span class="wh-kpi-lbl">TSR 缓存库</span>
          <strong class="wh-kpi-val">{{ cacheFrames.toLocaleString() }}</strong>
          <span class="wh-kpi-sub">增量游标 {{ cursorCount }} 个断点</span>
        </div>
        <div class="wh-kpi amber">
          <span class="wh-kpi-lbl">清洗池交付</span>
          <strong class="wh-kpi-val">{{ cleanPoolsFrames.toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ cleanPoolsCount }} 个清洗池</span>
        </div>
        <div class="wh-kpi purple">
          <span class="wh-kpi-lbl">仿真数据集</span>
          <strong class="wh-kpi-val">{{ datasets.length }}</strong>
          <span class="wh-kpi-sub">覆盖 {{ countries.length }} 个国家</span>
        </div>
        <div class="wh-kpi cyan">
          <span class="wh-kpi-lbl">Clip 数据</span>
          <strong class="wh-kpi-val">{{ (clipData?.total || 0).toLocaleString() }}</strong>
          <span class="wh-kpi-sub">{{ clipProjectName || "当前项目" }}</span>
        </div>
        <div class="wh-kpi rose">
          <span class="wh-kpi-lbl">素材 / Tar 包</span>
          <strong class="wh-kpi-val">{{ totalAssets.toLocaleString() }}</strong>
          <span class="wh-kpi-sub">导出 Tar {{ records.length }} 个</span>
        </div>
      </div>

      <!-- Regional Raw Project Matrix -->
      <section class="panel" style="margin-bottom:16px;padding:16px 18px">
        <div class="panel-head-row" style="margin-bottom:12px">
          <div>
            <h2 style="margin:0;font-size:14px">原始数据仓 · 区域项目矩阵</h2>
            <span class="muted" style="font-size:12px">点击任意项目切换下方昼夜 / 分辨率 / 标签分布与实时抽样</span>
          </div>
          <button
            v-if="selectedMiningProject"
            class="btn primary"
            style="height:30px;font-size:12px"
            @click="quickCleanProject(selectedMiningProject)"
          >
            基于 {{ selectedMiningProject }} 新建清洗 →
          </button>
        </div>
        <div class="wh-proj-grid">
          <button
            v-for="p in sortedMiningProjects"
            :key="p.project || p.name"
            type="button"
            class="wh-proj-card"
            :class="{ active: selectedMiningProject === (p.project || p.name) }"
            @click="selectMiningProject(p.project || p.name)"
          >
            <div class="wh-proj-top">
              <strong class="wh-proj-name">{{ p.project || p.name }}</strong>
              <span class="wh-proj-pct">{{ projectSharePct(p.frames || 0) }}%</span>
            </div>
            <div class="wh-proj-num">{{ fmtCompact(p.frames || 0) }} <small>帧</small></div>
            <div class="wh-proj-bar">
              <span :style="{ width: projectSharePct(p.frames || 0) + '%' }"></span>
            </div>
          </button>
        </div>
      </section>

      <!-- 3-Column Visual Analytics Grid (Day/Night Donut, Resolution, YOLO Top-8) -->
      <div class="wh-charts-grid" style="margin-bottom:16px">
        <!-- Day / Night SVG Donut -->
        <section class="panel wh-chart">
          <div class="panel-head-row">
            <h2>昼夜分布 · {{ selectedMiningProject || "-" }}</h2>
            <span class="muted">{{ analyticsLoading ? "加载中…" : `${dayNightDonut.total.toLocaleString()} 抽样帧` }}</span>
          </div>
          <div class="wh-donut-wrap">
            <svg class="wh-donut-svg" viewBox="0 0 100 100">
              <circle cx="50" cy="50" r="40" fill="none" stroke="rgba(255,255,255,0.06)" stroke-width="14" />
              <circle
                cx="50"
                cy="50"
                r="40"
                fill="none"
                stroke="#f59e0b"
                stroke-width="14"
                stroke-linecap="butt"
                :stroke-dasharray="dayNightDonut.dayDash"
                transform="rotate(-90 50 50)"
              />
              <circle
                cx="50"
                cy="50"
                r="40"
                fill="none"
                stroke="#3b82f6"
                stroke-width="14"
                stroke-linecap="butt"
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

        <!-- Resolution Breakdown -->
        <section class="panel wh-chart">
          <div class="panel-head-row">
            <h2>图像分辨率分布</h2>
            <span class="muted">Top 6</span>
          </div>
          <div v-for="r in resolutionList" :key="r.name" class="hbar">
            <label :title="r.name">{{ r.name }}</label>
            <div class="track"><i :style="{ width: r.pct + '%' }" /></div>
            <b>{{ r.count.toLocaleString() }}</b>
          </div>
          <div v-if="!resolutionList.length" class="muted" style="padding:30px;text-align:center">
            暂无分辨率统计
          </div>
        </section>

        <!-- Top-8 YOLO / Scene Labels -->
        <section class="panel wh-chart">
          <div class="panel-head-row">
            <h2>YOLO / 场景标签 Top-8</h2>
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
          <div v-if="!topLabelsList.length" class="muted" style="padding:30px;text-align:center">
            暂无标签统计
          </div>
        </section>
      </div>

      <!-- Simulation Datasets & Clip 9-Dim Row -->
      <div class="dash-grid" style="margin-bottom:16px">
        <section class="panel wh-chart">
          <div class="panel-head-row">
            <h2>仿真数据集模块 & 国家分布</h2>
            <span class="muted">{{ datasets.length }} 个数据集</span>
          </div>
          <div class="donut-wrap" v-if="distModule.length" style="margin-top:0;padding-top:0;border-top:none;margin-bottom:14px">
            <div class="donut" :style="{ background: donutBg }"></div>
            <div>
              <div v-for="(x, i) in distModule" :key="x.name" class="legend-row">
                <i :style="{ background: palette[i % palette.length] }" />{{ x.name }} <b>{{ x.count }}</b>
              </div>
            </div>
          </div>
          <div v-for="x in distCountry.slice(0, 6)" :key="x.name" class="hbar">
            <label>{{ x.name }}</label>
            <div class="track"><i :style="{ width: (x.count / datasetCountryMax) * 100 + '%' }" /></div>
            <b>{{ x.count }}</b>
          </div>
          <div v-if="!distCountry.length" class="muted" style="padding:24px;text-align:center">暂无数据集</div>
        </section>

        <section class="panel wh-chart">
          <div class="panel-head-row">
            <h2>项目 Clip 9 维分布</h2>
            <div style="display:flex;gap:8px">
              <select v-model="clipProject" style="height:30px" @change="loadClips">
                <option v-for="p in clipProjects" :key="p.project" :value="p.project">{{ p.project }}</option>
              </select>
              <select v-model="clipDim" style="height:30px" @change="loadClips">
                <option value="time">时段</option>
                <option value="weather">天气</option>
                <option value="scene">场景</option>
                <option value="objects">交通参与者</option>
                <option value="events">事件</option>
                <option value="traffic_sign">交通标志</option>
                <option value="road_shape">道路形态</option>
                <option value="road_surface">路面</option>
                <option value="junction">路口</option>
              </select>
            </div>
          </div>
          <div class="muted" style="margin-bottom:8px;font-size:12px">
            当前项目共 <b style="color:var(--text)">{{ clipData?.total || 0 }}</b> 段 Clip
          </div>
          <div v-for="x in clipFacetBars.slice(0, 8)" :key="x.name" class="hbar">
            <label :title="x.name">{{ x.name }}</label>
            <div class="track"><i :style="{ width: (x.count / clipMax) * 100 + '%' }" /></div>
            <b>{{ x.count }}</b>
          </div>
          <div v-if="!clipFacetBars.length" class="muted" style="padding:24px;text-align:center">
            当前项目暂无该维度标签
          </div>
        </section>
      </div>

      <!-- 12-Card Sample Gallery -->
      <section class="panel" style="padding:16px 18px">
        <div class="panel-head-row" style="margin-bottom:12px">
          <div>
            <h2 style="margin:0;font-size:14px">
              原始库实时抽样画廊 · {{ selectedMiningProject || "-" }}
              <span v-if="sampleLabel" class="tag-pill" style="margin-left:8px">{{ sampleLabel }}</span>
            </h2>
          </div>
          <div style="display:flex;gap:8px">
            <button v-if="sampleLabel" class="btn secondary" style="height:28px;font-size:12px" @click="toggleSampleLabel(sampleLabel)">
              清除标签筛选
            </button>
            <button class="btn secondary" style="height:28px;font-size:12px" :disabled="samplesLoading" @click="loadMiningSamples">
              {{ samplesLoading ? "抽样中…" : "换一批" }}
            </button>
          </div>
        </div>
        <div class="wh-thumb-grid">
          <div v-for="(s, idx) in samples" :key="s.frame_id || idx" class="wh-thumb-card">
            <img :src="s.thumb_url || s.url || s.img_url" loading="lazy" alt="sample" />
            <div class="wh-thumb-meta">
              <span>{{ s.time_of_day || s.tod || "-" }}</span>
              <span>{{ s.resolution || (s.w && s.h ? `${s.w}×${s.h}` : "") }}</span>
            </div>
          </div>
          <div v-if="!samples.length && !samplesLoading" class="muted" style="grid-column:1/-1;text-align:center;padding:28px">
            暂无抽样图片
          </div>
        </div>
      </section>
    </template>

    <!-- ==================== TAB 2: 数据集管理 ==================== -->
    <template v-else-if="tab === 'datasets'">
      <section class="panel">
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px;align-items:center;justify-content:space-between">
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <input v-model="query" placeholder="搜索任务 / 数据集 / 国家…" style="height:32px;width:220px" />
            <select v-model="country" style="height:32px">
              <option value="">全部国家</option>
              <option v-for="c in countries" :key="c">{{ c }}</option>
            </select>
            <select v-model="moduleFilter" style="height:32px">
              <option value="">全部模块</option>
              <option>TSR</option>
              <option>OBJ</option>
              <option>GND</option>
            </select>
            <select v-model="quality" style="height:32px">
              <option value="">全部质量状态</option>
              <option>passed</option>
              <option>pending_review</option>
              <option>failed</option>
              <option>unchecked</option>
            </select>
            <span class="muted" style="font-size:12px">{{ datasetsFiltered.length }} 个数据集</span>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
            <input
              v-model="exportPath"
              placeholder="导出目标目录（如 /mnt/Data_Platform/delivery）"
              style="height:32px;width:250px;font-size:12px"
            />
            <button
              class="btn primary"
              style="height:32px;font-size:12px"
              :disabled="exporting || !selectedJobList.length"
              @click="exportDatasets(selectedJobList)"
            >
              {{ exporting ? "导出中…" : `批量导出 (${selectedJobList.length})` }}
            </button>
          </div>
        </div>
        <div
          v-if="exportMsg"
          class="alert-box"
          :class="exportIsErr ? 'danger' : ''"
          style="margin-bottom:12px;font-size:12px"
        >
          {{ exportMsg }}
        </div>
        <div style="overflow:auto">
          <table class="table">
            <thead>
              <tr>
                <th style="width:32px">
                  <input
                    type="checkbox"
                    :checked="allFilteredSelected"
                    @change="toggleAllFiltered(($event.target as HTMLInputElement).checked)"
                  />
                </th>
                <th>任务 / 数据集</th>
                <th>模块</th>
                <th>国家</th>
                <th>版本</th>
                <th>帧数</th>
                <th>标注状态</th>
                <th>质量状态</th>
                <th>训练资格</th>
                <th>创建时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="d in datasetsFiltered" :key="d.job">
                <td>
                  <input type="checkbox" v-model="selectedJobs[d.job]" />
                </td>
                <td>
                  <div class="mono">{{ d.job }}</div>
                  <div class="muted" style="font-size:11px">{{ d.dataset || "-" }}</div>
                </td>
                <td>{{ d.module || "TSR" }}</td>
                <td>{{ d.country || "-" }}</td>
                <td>{{ d.version || "-" }}</td>
                <td>{{ d.frames }}</td>
                <td>{{ d.annotation_status }}</td>
                <td>{{ d.quality_status }}</td>
                <td>{{ d.training_eligible === true ? "可训练" : d.training_eligible === false ? "受限" : "-" }}</td>
                <td>{{ fmtTime(d.created) }}</td>
                <td style="white-space:nowrap;display:flex;gap:10px;align-items:center">
                  <button class="link-btn" @click="router.push(`/results/${encodeURIComponent(d.job)}`)">
                    查看结果
                  </button>
                  <button class="link-btn" :disabled="exporting" @click="exportDatasets([d])">
                    导出
                  </button>
                </td>
              </tr>
              <tr v-if="!datasetsFiltered.length">
                <td colspan="11" class="muted" style="text-align:center;padding:30px">暂无已登记数据集</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>

    <!-- ==================== TAB 3: Clip 分布与判定 ==================== -->
    <template v-else-if="tab === 'clips'">
      <ClipFlow />
    </template>

    <!-- ==================== TAB 4: 数据集分布 ==================== -->
    <template v-else-if="tab === 'datasetDist'">
      <div class="grid3">
        <section class="panel">
          <h2>按国家</h2>
          <div v-for="x in distCountry" :key="x.name" class="barline">
            <span>{{ x.name }}</span>
            <i :style="{ width: (x.count / Math.max(1, datasets.length)) * 100 + '%' }" />
            <b>{{ x.count }}</b>
          </div>
        </section>
        <section class="panel">
          <h2>按模块</h2>
          <div v-for="x in distModule" :key="x.name" class="barline">
            <span>{{ x.name }}</span>
            <i :style="{ width: (x.count / Math.max(1, datasets.length)) * 100 + '%' }" />
            <b>{{ x.count }}</b>
          </div>
        </section>
        <section class="panel">
          <h2>按质量状态</h2>
          <div v-for="x in distQuality" :key="x.name" class="barline">
            <span>{{ x.name }}</span>
            <i :style="{ width: (x.count / Math.max(1, datasets.length)) * 100 + '%' }" />
            <b>{{ x.count }}</b>
          </div>
        </section>
        <section class="panel">
          <h2>按标注状态</h2>
          <div v-for="x in distAnn" :key="x.name" class="barline">
            <span>{{ x.name }}</span>
            <i :style="{ width: (x.count / Math.max(1, datasets.length)) * 100 + '%' }" />
            <b>{{ x.count }}</b>
          </div>
        </section>
      </div>
    </template>

    <!-- ==================== TAB 5: Tar 分布 ==================== -->
    <template v-else>
      <div class="grid3">
        <section class="panel">
          <h2>按 Tar 类型</h2>
          <div v-for="x in distTarType" :key="x.name" class="barline">
            <span>{{ x.name }}</span>
            <i :style="{ width: (x.count / Math.max(1, records.length)) * 100 + '%' }" />
            <b>{{ x.count }}</b>
          </div>
        </section>
        <section class="panel">
          <h2>按国家</h2>
          <div v-for="x in distTarCountry" :key="x.name" class="barline">
            <span>{{ x.name }}</span>
            <i :style="{ width: (x.count / Math.max(1, records.length)) * 100 + '%' }" />
            <b>{{ x.count }}</b>
          </div>
        </section>
        <section class="panel">
          <h2>按状态</h2>
          <div v-for="x in distTarState" :key="x.name" class="barline">
            <span>{{ x.name }}</span>
            <i :style="{ width: (x.count / Math.max(1, records.length)) * 100 + '%' }" />
            <b>{{ x.count }}</b>
          </div>
        </section>
      </div>
      <section class="panel" style="margin-top:12px">
        <h2>Tar 包列表（{{ records.length }}）</h2>
        <table class="table">
          <thead>
            <tr>
              <th>任务</th>
              <th>类型</th>
              <th>模式</th>
              <th>文件 / 包</th>
              <th>大小</th>
              <th>时间</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(r, i) in records" :key="i">
              <td class="mono">{{ r.job || "-" }}</td>
              <td>{{ r.module || r.type || "-" }}</td>
              <td>{{ r.mode || "-" }}</td>
              <td class="mono" style="font-size:11px">{{ r.tar || r.path || r.out || "-" }}</td>
              <td>{{ fmtSize(r.size || r.bytes) }}</td>
              <td>{{ fmtTime(r.created || r.at) }}</td>
            </tr>
            <tr v-if="!records.length">
              <td colspan="6" class="muted" style="text-align:center;padding:30px">暂无导出记录</td>
            </tr>
          </tbody>
        </table>
      </section>
    </template>
  </div>
</template>

<style scoped>
.wh .grid3{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}
.wh .barline{display:grid;grid-template-columns:120px 1fr 42px;gap:8px;align-items:center;margin:8px 0;font-size:12px}
.wh .barline i{height:8px;border-radius:4px;background:linear-gradient(90deg,#3b82f6,#60a5fa);display:block;min-width:2px}
.wh .barline b{text-align:right}
.wh .dash-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.wh .wh-chart{padding:18px 20px;min-height:260px}
.wh .wh-chart h2{font-size:14px;margin:0}
.wh .panel-head-row{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:14px}
.wh .hbar{display:grid;grid-template-columns:110px minmax(0,1fr) 52px;gap:10px;align-items:center;margin:9px 0;font-size:12px}
.wh .hbar label{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--text-muted)}
.wh .hbar .track{height:9px;border-radius:6px;background:rgba(255,255,255,.06);overflow:hidden}
.wh .hbar .track i{display:block;height:100%;border-radius:6px;background:linear-gradient(90deg,#2563eb,#60a5fa)}
.wh .hbar b{text-align:right;font-variant-numeric:tabular-nums}
.wh .donut-wrap{display:flex;align-items:center;gap:22px;margin-top:16px;padding-top:14px;border-top:1px solid rgba(255,255,255,.07)}
.wh .donut{width:90px;height:90px;border-radius:50%;position:relative;flex:none}
.wh .donut::after{content:"";position:absolute;inset:20px;border-radius:50%;background:#111b2b}
.wh .legend-row{display:flex;align-items:center;gap:8px;margin:5px 0;font-size:12px}
.wh .legend-row i{width:9px;height:9px;border-radius:3px;display:inline-block}
.wh .legend-row b{margin-left:6px}
.wh .wh-thumb-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:10px}
.wh table.table td,.wh table.table th{padding:11px 10px;vertical-align:middle}
@media(max-width:1280px){.wh .wh-kpi-grid{grid-template-columns:repeat(3,minmax(0,1fr))!important}.wh .dash-grid{grid-template-columns:1fr}}
@media(max-width:768px){.wh .wh-kpi-grid{grid-template-columns:repeat(2,minmax(0,1fr))!important}}
</style>
